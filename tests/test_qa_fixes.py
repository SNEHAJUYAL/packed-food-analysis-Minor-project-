"""Regression tests for the QA fixes of 20 Nov 2026 (reports/FINAL_BUG_AND_FAILURE_REGISTER.md).

QA-02 negative values, QA-03 thousands separators, QA-04 impossible values, QA-05 upper bounds,
QA-08 the alternatives view writing rows on every open, QA-10 multipack quantities in the workbook builder.
"""
import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from core.schema import Product
from database.ingest import ingest_records, read_jsonl
from database.models import Base, Recommendation
from normalise.build import _nutrient_value, build_product
from normalise.units import parse_number, parse_quantity
from recommend.alternatives import alternatives

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- QA-03 thousands separators

@pytest.mark.parametrize("text,expected", [
    ("1,200 mg", (1200.0, "mg")), ("1,720 kJ", (1720.0, "kj")), ("1,20,000 mg", (120000.0, "mg")),
    ("12,345.5 mg", (12345.5, "mg")), ("12,5 g", (12.5, "g")), ("0,250 g", (0.25, "g")), ("2,05 g", (2.05, "g")),
])
def test_quantity_reads_thousands_and_decimal_commas(text, expected):
    assert parse_quantity(text) == expected


@pytest.mark.parametrize("text,expected", [("1,200", 1200.0), ("12,5", 12.5), ("abc", None), (None, None)])
def test_parse_number(text, expected):
    assert parse_number(text) == expected


@pytest.mark.parametrize("key,raw,expected", [
    ("energy", "1,200 kcal", 1200.0),        # read correctly; _nutrition_from then rejects it as over 900 kcal
    ("sodium", "1,200 mg", 1200.0),
    ("energy", "1,720 kJ", pytest.approx(411.09, abs=0.01)),
    ("total_sugars", "12,5", 12.5),
])
def test_nutrient_value_thousands(key, raw, expected):
    assert _nutrient_value(key, raw) == expected


# ---------------------------------------------------------------- QA-02 negatives, QA-05 upper bounds

@pytest.mark.parametrize("raw", ["-5", "- 5 g", "−5", "–2.5 g"])
def test_negative_values_are_rejected(raw):
    assert _nutrient_value("total_sugars", raw) is None


def test_upper_bound_keeps_the_bound():
    assert _nutrient_value("total_sugars", "<0.5 g") == 0.5
    assert _nutrient_value("total_sugars", "less than 1") == 1.0


def _product(nutrition: dict, basis: str = "per 100 g") -> Product:
    return build_product([{"source": "manual-entry", "name": "QA product", "nutrition": nutrition,
                           "nutrition_basis_text": basis}])


def test_build_product_notes_negative_and_bounds():
    p = _product({"total_sugars": "-5", "protein": "<0.5 g", "sodium": "1,200 mg"})
    assert p.nutrition["total_sugars"].value is None
    assert p.nutrition["sodium"].value == 1200.0
    assert p.nutrition["protein"].value == 0.5
    text = " ".join(p.warnings)
    assert "is negative" in text and "upper bound" in text


# ---------------------------------------------------------------- QA-04 physically impossible values

@pytest.mark.parametrize("key,raw,basis", [
    ("total_sugars", "150", "per 100 g"), ("total_fat", "101 g", "per 100 g"), ("energy", "1200 kcal", "per 100 g"),
    ("sodium", "45000 mg", "per 100 g"), ("total_sugars", "160 g", "per 100 ml"),
])
def test_impossible_values_are_not_used(key, raw, basis):
    p = _product({key: raw}, basis)
    assert p.nutrition[key].value is None
    assert any("not physically possible" in w for w in p.warnings)


def test_plausible_edge_values_are_kept():
    p = _product({"total_fat": "100 g", "energy": "884 kcal"})
    assert p.nutrition["total_fat"].value == 100.0 and p.nutrition["energy"].value == 884.0
    p = _product({"total_sugars": "120 g"}, "per 100 ml")   # dense syrup: allowed up to 150 g per 100 ml
    assert p.nutrition["total_sugars"].value == 120.0


def test_per_serving_values_are_checked_after_scaling():
    # 30 g sugar in a 20 g serving is 150 g per 100 g: impossible
    p = _product({"total_sugars": "30 g"}, "per serving (20 g)")
    assert p.nutrition["total_sugars"].value is None


# ---------------------------------------------------------------- QA-08 alternatives write once, not per view

@pytest.fixture()
def session():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    S = sessionmaker(bind=eng, expire_on_commit=False)
    with S() as s:
        ingest_records(s, read_jsonl(ROOT / "data" / "sample" / "synthetic_products.jsonl"))
        s.commit()
        yield s


def test_alternatives_do_not_pile_up_rows(session):
    count = lambda: session.scalar(select(func.count(Recommendation.id)))
    first = alternatives(session, 1, "balanced")
    session.commit()
    n = count()
    assert first["alternatives"] and n == len(first["alternatives"])
    for _ in range(5):
        alternatives(session, 1, "balanced")
        session.commit()
    assert count() == n                       # opening the view again writes nothing new
    ids_before = set(session.scalars(select(Recommendation.id)))
    alternatives(session, 1, "balanced")
    session.commit()
    assert set(session.scalars(select(Recommendation.id))) == ids_before   # not even a delete-and-reinsert


def test_changed_alternatives_replace_the_old_set(session):
    alternatives(session, 1, "balanced", limit=3)
    session.commit()
    alternatives(session, 1, "balanced", limit=1)
    session.commit()
    rows = session.scalars(select(Recommendation).where(Recommendation.source_product_id == 1,
                                                        Recommendation.preference == "balanced")).all()
    assert len(rows) == 1 and rows[0].ranking == 1


# ---------------------------------------------------------------- QA-10 multipack quantities in the workbook builder

def _builder():
    spec = importlib.util.spec_from_file_location("build_master_workbook", ROOT / "scripts" / "build_master_workbook.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("text,expected", [
    ("5 x 40 ml", (200.0, "ml", 5)), ("4 x 70 g", (280.0, "g", 4)), ("6×200 ml", (1200.0, "ml", 6)),
    ("80 g", (80.0, "g", None)), ("1.5 kg", (1.5, "kg", None)), ("1 l", (1.0, "l", None)),
    ("family pack", (None, None, None)), ("", (None, None, None)), (None, (None, None, None)),
])
def test_listed_pack_parsing(text, expected):
    assert _builder().parse_listed_pack(text) == expected
