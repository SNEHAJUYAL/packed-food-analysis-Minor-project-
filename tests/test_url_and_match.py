"""URL canonicalisation and product-match classification (link-handling improvement, 21 Nov 2026)."""
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database.ingest import ingest_records, read_jsonl
from database.models import Base
from normalise.build import build_product
from normalise.match_class import MatchParty, classify_match
from services import match_open_food_facts
from extract.url_clean import canonicalize_url, strip_tracking_params

from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- canonicalize_url

@pytest.mark.parametrize("raw,expected", [
    # tracking params stripped
    ("https://shop.example/p/123?utm_source=news&utm_medium=email", "https://shop.example/p/123"),
    ("https://shop.example/p/123?gclid=abc&fbclid=xyz", "https://shop.example/p/123"),
    # real params kept, in order; tracking removed from the middle
    ("https://shop.example/p?pincode=110001&utm_campaign=x&size=500g",
     "https://shop.example/p?pincode=110001&size=500g"),
    # host lowercased, path case kept, fragment and default port removed
    ("https://Shop.Example:443/P/Item#reviews", "https://shop.example/P/Item"),
    ("http://shop.example:80/a", "http://shop.example/a"),
    # non-default port kept
    ("https://shop.example:8443/a", "https://shop.example:8443/a"),
    # userinfo dropped, trailing host dot dropped
    ("https://u:pw@shop.example./a?b=1", "https://shop.example/a?b=1"),
    # whitespace trimmed
    ("  https://shop.example/a  ", "https://shop.example/a"),
])
def test_canonicalize_url(raw, expected):
    assert canonicalize_url(raw) == expected


def test_canonicalize_is_idempotent():
    once = canonicalize_url("https://Shop.Example/p?utm_source=x&a=1#frag")
    assert canonicalize_url(once) == once


def test_canonicalize_leaves_non_urls_untouched():
    assert canonicalize_url("not a url") == "not a url"
    assert canonicalize_url("") == ""


def test_strip_tracking_keeps_blank_real_params():
    assert strip_tracking_params("q=&utm_source=x") == "q="


# ---------------------------------------------------------------- classify_match (pure)

def P(**kw):
    return MatchParty(**kw)


def test_same_barcode_is_exact_ignoring_leading_zeros():
    r = classify_match(P(name="Cola", barcode="08901234567890"), P(name="Something else", barcode="8901234567890"))
    assert r.classification == "exact" and r.confidence == "certain" and r.barcode_match is True


def test_different_barcode_same_category_is_alternative():
    r = classify_match(P(name="Cola", barcode="8901111111111", category="beverages"),
                       P(name="Lemonade", barcode="8902222222222", category="beverages"))
    assert r.classification == "alternative" and r.barcode_match is False


def test_strong_match_equal_pack_is_probable_not_exact():
    r = classify_match(P(name="Masala Noodles", brand="Maggi", pack_size=70, pack_unit="g", category="instant_noodles"),
                       P(name="Maggi Masala Noodles", brand="Maggi", pack_size=70.5, pack_unit="g",
                         category="instant_noodles"))
    assert r.classification == "probable" and r.confidence == "high" and r.pack_match is True


def test_strong_match_different_pack_is_variant():
    r = classify_match(P(name="Masala Noodles", brand="Maggi", pack_size=70, pack_unit="g"),
                       P(name="Maggi Masala Noodles", brand="Maggi", pack_size=280, pack_unit="g"))
    assert r.classification == "different_variant" and r.pack_match is False


def test_strong_match_unknown_pack_is_probable_medium():
    r = classify_match(P(name="Masala Noodles", brand="Maggi"),
                       P(name="Maggi Masala Noodles", brand="Maggi"))
    assert r.classification == "probable" and r.confidence == "medium" and r.pack_match is None


def test_different_product_same_category_is_alternative():
    r = classify_match(P(name="Masala Noodles", brand="Maggi", category="instant_noodles"),
                       P(name="Atta Noodles", brand="Patanjali", category="instant_noodles"))
    assert r.classification == "alternative"


def test_different_category_is_unresolved():
    r = classify_match(P(name="Masala Noodles", brand="Maggi", category="instant_noodles"),
                       P(name="Orange Juice", brand="Real", category="beverages"))
    assert r.classification == "unresolved"


def test_missing_fields_do_not_crash():
    assert classify_match(P(), P()).classification == "unresolved"
    assert classify_match(P(name="x"), P(name="x")).classification in ("probable", "alternative", "unresolved")


# ---------------------------------------------------------------- match_open_food_facts (DB-backed)

@pytest.fixture()
def session():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    S = sessionmaker(bind=eng, expire_on_commit=False)
    with S() as s:
        ingest_records(s, read_jsonl(ROOT / "data" / "sample" / "off_india_subset.jsonl"))
        s.commit()
        yield s


def test_match_returns_a_classification(session):
    # Build a candidate that looks like a real stored product by reusing one stored record's identity.
    from database.models import ProductRow, ProductSource
    from sqlalchemy import select
    row = session.scalars(select(ProductRow).join(ProductSource)
                          .where(ProductSource.source_type == "open_food_facts",
                                 ProductRow.name.isnot(None), ProductRow.brand.isnot(None))).first()
    product = build_product([{"source": "url", "name": row.name, "brand": row.brand,
                              "category_hint": row.category}], category_override=row.category)
    match = match_open_food_facts(session, product)
    assert match is not None
    assert match["classification"] in ("exact", "probable", "different_variant", "alternative")
    assert "reason" in match and 0 <= match["score"] <= 100
    assert "_rank" not in match


def test_unrelated_candidate_has_no_match(session):
    product = build_product([{"source": "url", "name": "Zzqx Nonexistent Widget", "brand": "Nobody"}])
    assert match_open_food_facts(session, product) is None
