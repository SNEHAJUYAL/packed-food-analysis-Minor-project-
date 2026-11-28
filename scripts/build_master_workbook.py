#!/usr/bin/env python3
"""Build data/analytics/MINOR_PROJECT_MASTER_DATA_WAREHOUSE.xlsx (27 sheets) from local files only.

    PYTHONPATH=src .venv/bin/python scripts/build_master_workbook.py \
        --powerbi-dir ~/Downloads/powerbi_dataset --mendeley-csv ~/Downloads/packaged_foods_india.csv

Inputs (read only, never modified):
  * Power BI star-schema CSVs built from the Open Food Facts export of 19 Nov 2026 (26,305 India products,
    101 team price rows, rule-engine analysis of 3,540 products in the 5 app categories).
  * Indian Packaged Foods Nutritional Composition Dataset (Mendeley, 852 rows, per serving).
  * Project files: data/sample/synthetic_products.jsonl, data/reference/*.csv, data/eval/fdi_eval_v1.jsonl,
    reports/fdi_eval_results.json, data/verified/eval/*_gold.csv.
  * The local PostgreSQL database (DATABASE_URL) for the 80 rule-engine claim assessments (SELECT only).

Nothing is fabricated: tables with no legitimate local data are written with headers and no data rows.
Missing values stay blank. Synthetic records are labelled and kept out of ML_TRAINING_DATA.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo
from rapidfuzz import fuzz

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "analytics" / "MINOR_PROJECT_MASTER_DATA_WAREHOUSE.xlsx"
BUILD_DATE = date(2026, 11, 20)
OFF_SNAPSHOT = date(2026, 11, 19)

# ---------------------------------------------------------------------------------------------- helpers


def blank(v):
    """'' / NaN / None -> None; everything else unchanged."""
    if v is None:
        return None
    if isinstance(v, float) and v != v:
        return None
    if isinstance(v, str) and v.strip() == "":
        return None
    return v


def num(v):
    v = blank(v)
    if v is None:
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def to_date(v):
    v = blank(v)
    if v is None:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(str(v)[:10], fmt).date()
        except ValueError:
            pass
    return None


def gtin_valid(code) -> bool | None:
    code = blank(code)
    if code is None:
        return None
    c = str(code)
    if not c.isdigit() or len(c) not in (8, 12, 13, 14):
        return False
    d = [int(x) for x in c]
    s = sum(v * (3 if i % 2 == 0 else 1) for i, v in enumerate(d[:-1][::-1]))
    return (10 - s % 10) % 10 == d[-1]


def norm_text(s) -> str | None:
    s = blank(s)
    if s is None:
        return None
    s = re.sub(r"[®™©]", "", str(s).lower())
    s = re.sub(r"[^a-z0-9%&+ ]", " ", s)
    return re.sub(r"\s+", " ", s).strip() or None


def slug(s) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (norm_text(s) or "unknown")).strip("-")[:60] or "unknown"


def short_hash(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:10]


_PACK_UNITS = {"g": "g", "gm": "g", "gms": "g", "gram": "g", "grams": "g", "kg": "kg", "ml": "ml",
               "l": "l", "ltr": "l", "litre": "l", "liter": "l"}
_MULTIPACK = re.compile(r"(\d+)\s*[x×]\s*(\d+(?:\.\d+)?)\s*([a-z]+)\b", re.IGNORECASE)
_SINGLE_PACK = re.compile(r"(\d+(?:\.\d+)?)\s*([a-z]+)\b", re.IGNORECASE)


def parse_listed_pack(text) -> tuple[float | None, str | None, int | None]:
    """Total pack quantity, its unit and the multipack count, from a listed pack size.

    "5 x 40 ml" -> (200.0, "ml", 5); "80 g" -> (80.0, "g", None); "1.5 kg" -> (1.5, "kg", None).
    Anything else (no recognised unit, a range) -> (None, None, None) rather than a wrong number.
    """
    text = blank(text)
    if text is None:
        return None, None, None
    m = _MULTIPACK.search(str(text))
    if m and m.group(3).lower() in _PACK_UNITS:
        count, each = int(m.group(1)), float(m.group(2))
        return round(count * each, 6), _PACK_UNITS[m.group(3).lower()], count
    m = _SINGLE_PACK.search(str(text))
    if m and m.group(2).lower() in _PACK_UNITS:
        return float(m.group(1)), _PACK_UNITS[m.group(2).lower()], None
    return None, None, None


def read_csv(path: Path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


# ---------------------------------------------------------------------------------------------- sheets

SHEETS: list[tuple[str, list[str], list[list], dict]] = []   # (name, columns, rows, options)
COUNTS: dict[str, int] = {}
NOTES: dict[str, str] = {}     # sheet -> purpose (README + dictionary)


def add_sheet(name: str, columns: list[str], rows: list[list], purpose: str, **opts):
    assert len(set(columns)) == len(columns), f"duplicate headers in {name}"
    for r in rows:
        assert len(r) == len(columns), (name, r)
    SHEETS.append((name, columns, rows, opts))
    COUNTS[name] = len(rows)
    NOTES[name] = purpose


# ------------------------------------------------------------------------------------- build sources


def build(args):
    pbi = Path(args.powerbi_dir).expanduser()
    mnd_path = Path(args.mendeley_csv).expanduser()
    log: list[str] = []   # transformation log -> integration report

    dim_product = read_csv(pbi / "DimProduct.csv")
    dim_brand = read_csv(pbi / "DimBrand.csv")
    dim_category = read_csv(pbi / "DimCategory.csv")
    dim_retailer = read_csv(pbi / "DimRetailer.csv")
    dim_nutrient = read_csv(pbi / "DimNutrient.csv")
    dim_ing = read_csv(pbi / "DimIngredient.csv")
    dim_add = read_csv(pbi / "DimAdditive.csv")
    dim_alg = read_csv(pbi / "DimAllergen.csv")
    dim_label = read_csv(pbi / "DimLabelClaim.csv")
    f_nut = read_csv(pbi / "FactNutrition.csv")
    f_ana = read_csv(pbi / "FactAnalysis.csv")
    f_price = read_csv(pbi / "FactPriceObservation.csv")
    f_dq = read_csv(pbi / "FactDataQuality.csv")
    b_ing = read_csv(pbi / "BridgeProductIngredient.csv")
    b_add = read_csv(pbi / "BridgeProductAdditive.csv")
    b_alg = read_csv(pbi / "BridgeProductAllergen.csv")
    b_lab = read_csv(pbi / "BridgeProductLabel.csv")
    mnd = read_csv(mnd_path)
    synth = [json.loads(l) for l in open(ROOT / "data/sample/synthetic_products.jsonl", encoding="utf-8") if l.strip()]
    ref = lambda n: read_csv(ROOT / "data" / "reference" / n)
    ins_codes, allergens_ref, fssai = ref("ins_codes.csv"), ref("allergens.csv"), ref("fssai_claims.csv")
    log.append(f"Read Power BI dataset at {pbi} (OFF snapshot {OFF_SNAPSHOT}); Mendeley CSV {mnd_path.name} "
               f"({len(mnd)} rows, sha256 {hashlib.sha256(mnd_path.read_bytes()).hexdigest()[:16]})")

    brand_name = dict(zip(dim_brand.BrandKey, dim_brand.BrandName))
    cat_rows = {r.CategoryKey: r for r in dim_category.itertuples()}
    nutrient = {r.NutrientKey: (r.Nutrient, r.Unit) for r in dim_nutrient.itertuples()}

    # ------------------------------------------------------------------ brands
    brands: dict[str, list] = {}

    def brand_id_for(name, source_id):
        n = norm_text(name)
        if not n:
            return None
        bid = "BR-" + slug(n)
        if bid not in brands:
            brands[bid] = [bid, str(name).strip(), n, None, None, None, source_id, "unverified"]
        return bid

    # ------------------------------------------------------------------ categories
    PROJECT_CATS = {
        "breakfast_cereals": "Breakfast cereals", "biscuits_cookies": "Biscuits and cookies",
        "namkeen_chips": "Namkeen and chips", "instant_noodles": "Instant noodles", "beverages": "Beverages"}
    categories: dict[str, list] = {}
    for key, label in PROJECT_CATS.items():
        categories[f"CAT-PRJ-{key}"] = [f"CAT-PRJ-{key}", label, None, None,
                                        f"App category scored by the rule engine ({label}).",
                                        f"methodology 0.1.0 profile '{key}' (weights in data/reference/category_weights.csv; prototype)",
                                        "project reference (data/reference/category_keywords.csv)", "project definition"]
    for r in dim_category.itertuples():
        parent = PROJECT_CATS.get(blank(r.ProjectCategory)) if blank(r.ProjectCategory) else None
        categories[f"CAT-OFF-{r.CategoryKey}"] = [f"CAT-OFF-{r.CategoryKey}", r.CategoryName, parent, None,
                                                  "Open Food Facts category tag (most specific tag of the product).",
                                                  (f"inherits '{r.ProjectCategory}'" if parent else "no scoring profile (not one of the 5 app categories)"),
                                                  "Open Food Facts categories_tags", "crowdsourced, unverified"]

    # ------------------------------------------------------------------ PRODUCT_MASTER
    PM_COLS = ["product_id", "gtin", "barcode", "gtin_valid", "product_name", "normalized_product_name", "brand_id",
               "brand_name", "product_family", "product_variant", "flavour", "formulation", "category_id", "category",
               "subcategory", "product_type", "manufacturer", "pack_quantity", "quantity_unit", "multipack_count",
               "total_quantity", "serving_size", "serving_unit", "country", "product_image_url",
               "product_image_source", "source_id", "source_url", "first_seen_date", "last_updated_date",
               "verification_status", "data_quality_score", "record_type", "is_synthetic", "exclude_from_ml_eval"]
    pm: list[list] = []
    pkey_to_pid: dict[str, str] = {}
    pid_brand: dict[str, str | None] = {}
    seen_ids: Counter = Counter()

    for r in dim_product.itertuples():
        bc = blank(r.Barcode)
        if r.RecordType == "OFF product record":
            pid = f"P-OFF-{bc}"
            src = "SRC-OFF"
        else:  # price-only product created for team price rows
            pid = f"P-PRC-{short_hash((r.ProductName or '') + '|' + (brand_name.get(r.BrandKey) or '') + '|' + (r.QuantityRaw or ''))}"
            src = "SRC-WORKBOOK"
        seen_ids[pid] += 1
        if seen_ids[pid] > 1:
            pid = f"{pid}-{seen_ids[pid]}"
        pkey_to_pid[r.ProductKey] = pid
        bname = brand_name.get(blank(r.BrandKey))
        bid = brand_id_for(bname, src) if bname else None
        pid_brand[pid] = bid
        proj = blank(r.ProjectCategory)
        ckey = blank(r.CategoryKey)
        off_cat = cat_rows[ckey].CategoryName if ckey in cat_rows else None
        if proj:
            cid, cat, sub = f"CAT-PRJ-{proj}", PROJECT_CATS.get(proj, proj), off_cat
        elif ckey:
            cid, cat, sub = f"CAT-OFF-{ckey}", off_cat, None
        else:
            cid, cat, sub = None, None, None   # left blank: not forced into a category
        unit = blank(r.PackUnit)
        pm.append([pid, bc if bc and gtin_valid(bc) else None, bc, gtin_valid(bc), blank(r.ProductName),
                   norm_text(r.ProductName), bid, bname, None, blank(r.Variant), None, None, cid, cat, sub,
                   "packaged food", None, num(r.PackQuantity), unit, None, None, None, None, "India",
                   None, None, src, blank(r.SourceURL), None, to_date(r.LastModifiedDate),
                   blank(r.VerificationStatus) or "unverified", num(r.DataQualityScore), r.RecordType, False,
                   False if r.RecordType == "OFF product record" else True])
    log.append(f"PRODUCT_MASTER: {sum(1 for r in pm if r[32]=='OFF product record')} OFF products and "
               f"{sum(1 for r in pm if r[32]!='OFF product record')} price-only products from DimProduct")

    # Mendeley candidates (per serving; no barcode, no pack size)
    for c in sorted({blank(x) for x in mnd.Category if blank(x)}):
        categories[f"CAT-MND-{slug(c)}"] = [f"CAT-MND-{slug(c)}", c, None, None,
                                            "Category as published in the Mendeley dataset (upper case; 'ICEREAMES' kept as published).",
                                            "no scoring profile", "Mendeley Indian Packaged Foods (852)", "as published, unverified"]
    mnd_pid = {}
    for r in mnd.itertuples():
        sno = int(r[1])
        pid = f"P-MND-{sno:04d}"
        mnd_pid[sno] = pid
        bid = brand_id_for(r.Brand_Name, "SRC-MENDELEY")
        pid_brand[pid] = bid
        dq = round(100 * sum(1 for v in r[2:22] if blank(v) is not None) / 20, 1)
        pm.append([pid, None, None, None, blank(r[2]), norm_text(r[2]), bid, blank(r.Brand_Name), None, None, None,
                   None, f"CAT-MND-{slug(r.Category)}", blank(r.Category), blank(r.Sub_Category), "packaged food",
                   None, None, None, None, None, num(r.Serving_Size_g), "g", "India", None, None, "SRC-MENDELEY",
                   "https://data.mendeley.com/datasets/rhswn9z9xr/1", to_date(r.Collection_Date), None,
                   "unverified (third-party dataset)", dq, "Candidate product (Mendeley, per serving)", False, False])

    # Synthetic demo records (labelled, excluded from ML evaluation)
    for s in synth:
        pid = f"P-SYN-{s['code']}"
        q = re.match(r"([\d.]+)\s*(g|ml|kg|l)\b", str(s.get("quantity") or ""), re.I)
        pm.append([pid, None, s["code"], False, s.get("product_name"), norm_text(s.get("product_name")),
                   brand_id_for(s.get("brands"), "SRC-SYNTHETIC"), s.get("brands"), None, None, None, None,
                   None, None, None, "synthetic demo record", None, float(q.group(1)) if q else None,
                   q.group(2).lower() if q else None, None, None, None, None, "India", None, None, "SRC-SYNTHETIC",
                   None, None, None, "synthetic (not a real product)", None, "Synthetic demo record", True, True])
    log.append(f"PRODUCT_MASTER: {len(mnd)} Mendeley candidates (P-MND-*), {len(synth)} synthetic demo records (P-SYN-*)")
    add_sheet("PRODUCT_MASTER", PM_COLS, pm, "Central product catalogue: one row per product record, with source, record type and verification status.",
              key="product_id", widths={"product_name": 45, "source_url": 40, "category": 28})

    pm_ids = {r[0] for r in pm}
    add_sheet("BRAND_DIMENSION", ["brand_id", "brand_name", "normalized_brand_name", "parent_company", "manufacturer",
                                  "country", "source_id", "verification_status"],
              sorted(brands.values()), "One row per normalised brand name, shared by all sources.", key="brand_id")
    add_sheet("CATEGORY_DIMENSION", ["category_id", "category_name", "parent_category", "subcategory",
                                     "category_description", "category_specific_scoring_profile", "source",
                                     "verification_status"],
              list(categories.values()), "App categories, Open Food Facts category tags and Mendeley categories.", key="category_id")

    # ------------------------------------------------------------------ NUTRITION_FACTS
    NF_COLS = ["nutrition_record_id", "product_id", "nutrient_name", "nutrient_value", "nutrient_unit",
               "original_value_text", "basis_quantity", "basis_unit", "normalized_per_100g", "normalized_per_100ml",
               "serving_size", "serving_unit", "source_id", "source_url", "collection_date", "verification_status",
               "confidence", "missing_reason"]
    nf = []
    url_of = {r[0]: r[27] for r in pm}
    for i, r in enumerate(f_nut.itertuples(), 1):
        pid = pkey_to_pid.get(r.ProductKey)
        name, unit = nutrient.get(r.NutrientKey, (None, None))
        v = num(r.ValuePer100)
        per_ml = "ml" in (r.Basis or "")
        nf.append([f"NF-OFF-{i:06d}", pid, name, v, r.Unit or unit, blank(r.ValuePer100), 100.0, "ml" if per_ml else "g",
                   None if per_ml else v, v if per_ml else None, None, None, "SRC-OFF", url_of.get(pid), OFF_SNAPSHOT,
                   "unverified (crowdsourced)", "plausible" if r.IsPlausible == "1" else "outside plausible range",
                   None])
    MND_NUT = [("Calories_kcal", "energy_kcal", "kcal"), ("Carbohydrates_g", "carbohydrate_g", "g"),
               ("Proteins_g", "protein_g", "g"), ("Total_Fat_g", "total_fat_g", "g"),
               ("Saturated_Fat_g", "saturated_fat_g", "g"), ("Trans_Fat_g", "trans_fat_g", "g"),
               ("Sugar_g", "total_sugars_g", "g"), ("Sodium_mg", "sodium_mg", "mg"),
               ("Dietary_Fiber_g", "fibre_g", "g"), ("Cholesterol_mg", "cholesterol_mg", "mg"),
               ("Calcium_mg", "calcium_mg", "mg"), ("Iron_mg", "iron_mg", "mg")]
    AMBIGUOUS_ZERO = {"trans_fat_g", "fibre_g", "cholesterol_mg", "calcium_mg", "iron_mg"}
    k = 0
    for r in mnd.to_dict("records"):
        pid = mnd_pid[int(r["S.No"])]
        serving = num(r["Serving_Size_g"])
        for col, name, unit in MND_NUT:
            raw = blank(r[col])
            v = num(raw)
            k += 1
            reason = None
            if raw is None:
                reason = "blank in source"
            elif v is None:
                reason = f"non-numeric source value kept as text ('{raw}')"
            conf = "as published, unverified"
            if v == 0 and name in AMBIGUOUS_ZERO:
                conf = "zero in source; may mean not declared"
            per100 = round(v * 100 / serving, 4) if v is not None and serving else None
            nf.append([f"NF-MND-{k:06d}", pid, name, v, unit, raw, serving, "g serving", per100, None, serving, "g",
                       "SRC-MENDELEY", "https://data.mendeley.com/datasets/rhswn9z9xr/1", to_date(r["Collection_Date"]),
                       "unverified (third-party dataset)", conf, reason])
    log.append(f"NUTRITION_FACTS: {len(f_nut)} OFF rows (per 100 g/ml as exported) + {k} Mendeley rows "
               "(original per-serving value kept; per-100 g = value × 100 / serving size; no g↔ml conversion)")
    add_sheet("NUTRITION_FACTS", NF_COLS, nf, "Long-format nutrition: one row per product × nutrient, original and normalised values.",
              key="nutrition_record_id")

    # ------------------------------------------------------------------ INGREDIENTS
    ins_map = {re.sub(r"[^0-9a-z]", "", r["ins"].lower()): r for r in ins_codes.to_dict("records")}
    alg_kw = {r["allergen"]: [k.strip().lower() for k in r["keywords"].split("|") if k.strip()]
              for r in allergens_ref.to_dict("records")}

    def allergen_hit(term):
        t = (term or "").lower()
        return any(re.search(rf"\b{re.escape(k)}\b", t) for ks in alg_kw.values() for k in ks)

    IM_COLS = ["ingredient_id", "ingredient_name", "normalized_name", "ingredient_alias", "ingredient_category",
               "additive_code", "INS_number", "functional_class", "allergen_flag", "source_id", "evidence_source",
               "verification_status", "notes"]
    im = []
    for r in dim_ing.itertuples():
        im.append([f"ING-{r.IngredientKey}", r.IngredientTerm, norm_text(r.IngredientTerm), None,
                   blank(r.FunctionalCategory), None, None, blank(r.Classes), allergen_hit(r.IngredientTerm), "SRC-OFF",
                   "OFF ingredients_text parsed with the app dictionary (data/reference/ingredient_terms.csv)",
                   "dictionary match" if r.MatchStatus == "matched" else (blank(r.MatchStatus) or "unknown"), None])
    for r in dim_add.itertuples():
        code = r.AdditiveCode
        ins = re.sub(r"^E", "", code.upper())
        hit = ins_map.get(ins.lower())
        im.append([f"ING-ADD-{code}", f"Additive {code}", code.lower(), None, "additive", code,
                   f"INS {ins.lower()}" if ins else None, hit["functional_class"] if hit else None, False, "SRC-OFF",
                   "OFF additives_tags; class from data/reference/ins_codes.csv when listed",
                   "seed_verify" if hit else "not in project INS table", None])
    add_sheet("INGREDIENT_MASTER", IM_COLS, im, "Distinct ingredients and additives found in product ingredient lists.", key="ingredient_id")

    PIB_COLS = ["product_ingredient_id", "product_id", "ingredient_id", "original_ingredient_text", "ingredient_order",
                "declared_percentage", "percentage_unit", "ingredient_role", "extraction_method", "OCR_confidence",
                "source_id", "verification_status"]
    pib = []
    for i, r in enumerate(b_ing.itertuples(), 1):
        pct = num(r.DeclaredPercent)
        pib.append([f"PI-{i:06d}", pkey_to_pid.get(r.ProductKey), f"ING-{r.IngredientKey}", None,
                    int(r.Position) if blank(r.Position) else None, pct, "%" if pct is not None else None,
                    "ingredient", f"OFF ingredients_text parsed by app rules ({r.MatchType})", None, "SRC-OFF",
                    "unverified (crowdsourced)"])
    n0 = len(pib)
    add_code = dict(zip(dim_add.AdditiveKey, dim_add.AdditiveCode))
    for j, r in enumerate(b_add.itertuples(), n0 + 1):
        pib.append([f"PI-{j:06d}", pkey_to_pid.get(r.ProductKey), f"ING-ADD-{add_code[r.AdditiveKey]}",
                    None, None, None, None, "additive", "OFF additives_tags", None, "SRC-OFF", "unverified (crowdsourced)"])
    add_sheet("PRODUCT_INGREDIENT_BRIDGE", PIB_COLS, pib, "Product × ingredient links with order and declared percentage (never invented).",
              key="product_ingredient_id")

    # ------------------------------------------------------------------ ALLERGENS
    alias_for = {a.lower(): "|".join(ks) for a, ks in alg_kw.items()}
    AM_COLS = ["allergen_id", "allergen_name", "allergen_category", "known_aliases", "evidence_reference",
               "regulatory_reference", "notes"]
    am = [[f"ALG-{r.AllergenKey}", r.Allergen, None, alias_for.get(r.Allergen.lower()),
           "Open Food Facts allergens_tags", None, None] for r in dim_alg.itertuples()]
    for a, ks in alg_kw.items():
        am.append([f"ALG-REF-{slug(a)}", a, "project allergen list", "|".join(ks),
                   "data/reference/allergens.csv (status seed_verify)", "FSSAI Labelling and Display Regulations 2020 (to verify)",
                   "used by the app's ingredient analysis"])
    add_sheet("ALLERGEN_MASTER", AM_COLS, am, "Allergens from OFF tags plus the app's own allergen keyword list.", key="allergen_id")
    pab = [[f"PA-{i:06d}", pkey_to_pid.get(r.ProductKey), f"ALG-{r.AllergenKey}", "declared (OFF allergens tag)", None,
            "SRC-OFF", "unverified (crowdsourced)"] for i, r in enumerate(b_alg.itertuples(), 1)]
    add_sheet("PRODUCT_ALLERGEN_BRIDGE", ["product_allergen_id", "product_id", "allergen_id", "declaration_type",
                                         "evidence_text", "source_id", "verification_status"], pab,
              "Product × allergen declarations. Products with no row have unknown allergen status, not 'none'.",
              key="product_allergen_id")

    # ------------------------------------------------------------------ PRODUCT_CLAIMS
    STATUS = {"consistent with available evidence": "Supported by available information",
              "requires context": "Requires verification",
              "cannot be verified from available information": "Insufficient information",
              "potential inconsistency for review": "Potentially inconsistent"}
    rule_ref = {r["claim_id"]: f"{r['regulation']}; {r['clause']}" for r in fssai.to_dict("records")}
    rule_nut = {r["claim_id"]: blank(r["nutrient"]) for r in fssai.to_dict("records")}
    PC_COLS = ["claim_id", "product_id", "claim_name", "claim_category", "front_of_pack_text", "claim_type",
               "supporting_evidence", "relevant_nutrient", "regulatory_reference", "claim_status",
               "verification_notes", "source_id", "verification_date"]
    pc = []
    db_claims, unmapped_claims = [], 0
    url = os.environ.get("DATABASE_URL")
    if url:
        from sqlalchemy import create_engine, text
        eng = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
        with eng.connect() as c:
            db_claims = c.execute(text(
                "select p.barcode, pc.original_claim, pc.claim_type, pc.verification_status, pc.explanation, "
                "pc.facts::text from product_claim pc join product p on p.id = pc.product_id "
                "join product_source s on s.product_id = p.id where s.source_type = 'open_food_facts' order by pc.id")).all()
    for i, (bc, text_, ctype, status, expl, facts) in enumerate(db_claims, 1):
        pid = f"P-OFF-{bc}"
        if pid not in pm_ids:
            unmapped_claims += 1
            continue
        pc.append([f"CL-ENG-{i:04d}", pid, ctype, "nutrition/ingredient claim", text_, "front-of-pack claim (OFF labels text)",
                   facts, rule_nut.get(ctype), rule_ref.get(ctype), STATUS.get(status, "Insufficient information"),
                   expl, "SRC-OFF", BUILD_DATE])
    lab = dict(zip(dim_label.LabelKey, dim_label.LabelOrClaim))
    for j, r in enumerate(b_lab.itertuples(), 1):
        pc.append([f"CL-LBL-{j:06d}", pkey_to_pid.get(r.ProductKey), lab.get(r.LabelKey), "label or claim tag",
                   lab.get(r.LabelKey), "OFF labels_tags", None, None, None, "Requires verification",
                   "Recorded by OFF contributors; not assessed by the rule engine.", "SRC-OFF", None])
    log.append(f"PRODUCT_CLAIMS: {len(db_claims) - unmapped_claims} rule-engine claim assessments from the local database "
               f"({unmapped_claims} not in the OFF snapshot, left out) + {len(b_lab)} OFF label tags (not assessed)")
    add_sheet("PRODUCT_CLAIMS", PC_COLS, pc, "Claims: rule-engine assessments (FSSAI rules) and unassessed OFF label tags.", key="claim_id")

    # ------------------------------------------------------------------ PRODUCT_ANALYSIS
    PA_COLS = ["analysis_id", "product_id", "analysis_date", "nutrition_score", "ingredient_intelligence_score",
               "transparency_score", "claim_verification_score", "combined_score", "grade", "data_status",
               "score_coverage", "scoring_method", "category_profile", "explanation", "limitations", "model_version",
               "verification_status"]
    proj_of = {r[0]: r[12] for r in pm}
    pa = []
    for i, r in enumerate(f_ana.itertuples(), 1):
        pid = pkey_to_pid.get(r.ProductKey)
        pa.append([f"AN-{i:05d}", pid, BUILD_DATE, num(r.NutritionScore), num(r.IngredientsScore),
                   num(r.TransparencyScore), num(r.ClaimsScore), num(r.OverallScore), blank(r.Grade), r.DataStatus,
                   num(r.ScoreCoverage), "rule-based prototype (not a trained model)", proj_of.get(pid),
                   f"{r.ClaimsFound} claims found: {r.ClaimsConsistent} consistent, {r.ClaimsPotentialInconsistency} potential inconsistency, "
                   f"{r.ClaimsRequireContext} require context, {r.ClaimsUnverifiable} unverifiable",
                   "Value-for-money not scored (no linked prices); thresholds partly UK FSA placeholders; not validated against packs",
                   f"methodology {r.MethodologyVersion}", "prototype, not validated"])
    add_sheet("PRODUCT_ANALYSIS", PA_COLS, pa, "Rule-engine scores for products in the 5 app categories.", key="analysis_id")

    # ------------------------------------------------------------------ PRICES and RETAILERS
    AUTOMATED = {"Zepto", "Swiggy Instamart", "BigBasket", "Amazon.in", "JioMart Grocery"}
    rt = []
    for r in dim_retailer.itertuples():
        rt.append([f"RET-{r.RetailerKey}", r.RetailerName, None, "India", "no automated access; manual observation only",
                   "invoice or hand-recorded workbook" if r.RetailerName == "Zepto" else "hand-recorded workbook",
                   "single user-submitted page via Analyse (no crawling)" if r.RetailerName in AUTOMATED else "manual entry only",
                   None])
    add_sheet("RETAILER_DIMENSION", ["retailer_id", "retailer_name", "retailer_website", "country",
                                    "source_authorization_status", "acquisition_method", "supported_status", "notes"],
              rt, "Retailers that appear in real price observations.", key="retailer_id")
    PO_COLS = ["price_observation_id", "product_id", "retailer_id", "retailer_name", "retailer_product_id",
               "retailer_listing_url", "original_product_url", "canonical_product_url", "listed_product_name",
               "listed_variant", "listed_pack_quantity", "listed_quantity_unit", "listed_multipack_count",
               "selling_price", "mrp", "currency",
               "price_per_100g", "price_per_100ml", "availability", "location", "postal_code",
               "observation_timestamp", "source_id", "verification_status", "matching_confidence", "evidence_ref"]
    rname = dict(zip(dim_retailer.RetailerKey, dim_retailer.RetailerName))
    pname = {r[0]: r[4] for r in pm}
    po = []
    for r in f_price.itertuples():
        pid = pkey_to_pid.get(r.ProductKey)
        qty, qunit, count = parse_listed_pack(r.ListedPackSize)
        price = num(r.PriceINR)
        per100 = num(r.PricePer100)
        family = {"g": "g", "kg": "g", "ml": "ml", "l": "ml"}.get(qunit or "") or (r.PricePer100Unit or "").lower() or None
        if per100 is None and price and qty and qunit:   # recompute only from a clean total quantity
            base = qty * (1000 if qunit in ("kg", "l") else 1)
            per100 = round(price * 100 / base, 2) if base else None
        po.append([f"PO-{int(r.PriceKey):04d}", pid, f"RET-{r.RetailerKey}", rname.get(r.RetailerKey), None, None, None,
                   None, pname.get(pid), None, qty, qunit, count,
                   price, num(r.MRPINR), r.Currency or "INR",
                   per100 if family == "g" else None, per100 if family == "ml" else None, None,
                   blank(r.Place), None, to_date(r.Date),
                   "SRC-INVOICE" if r.SourceKey == "2" else "SRC-WORKBOOK", r.EvidenceLevel, r.ProductLink,
                   blank(r.EvidenceRef)])
    add_sheet("PRODUCT_PRICE_OBSERVATIONS", PO_COLS, po,
              "Real price rows only: 21 invoice-backed purchases and 80 unverified workbook rows (one day). Not live prices.",
              key="price_observation_id")

    # ------------------------------------------------------------------ PRODUCT_MATCHING (Mendeley vs OFF)
    off = [(r[0], r[6], r[5]) for r in pm if r[32] == "OFF product record"]
    by_brand = defaultdict(list)
    for pid, bid, nn in off:
        if bid:
            by_brand[bid].append((pid, nn or ""))
    MT_COLS = ["matching_id", "source_product_id", "candidate_product_id", "barcode_match", "brand_match",
               "name_similarity", "variant_match", "pack_size_match", "quantity_match", "matching_method",
               "matching_confidence", "match_classification", "review_status", "reviewer_notes"]
    mt = []
    for r in pm:
        if not r[0].startswith("P-MND-"):
            continue
        cands = by_brand.get(r[6], [])
        q = f"{norm_text(r[7]) or ''} {r[5] or ''}".strip()
        best = max(((fuzz.token_sort_ratio(q, f"{norm_text(r[7]) or ''} {nn}".strip()), pid) for pid, nn in cands),
                   default=None)
        if not best or best[0] < 80:
            continue
        cls = "Probable match" if best[0] >= 90 else "Unresolved"
        mt.append([f"MT-{len(mt) + 1:04d}", r[0], best[1], "not available (no barcode in source)", True,
                   round(best[0] / 100, 3), "not checked", "not available (no pack size in source)", "not checked",
                   "same normalised brand + token-sort name similarity (rapidfuzz)",
                   "medium" if best[0] >= 90 else "low", cls, "needs review", None])
    log.append(f"PRODUCT_MATCHING: {len(mt)} Mendeley→OFF candidates (similarity ≥ 0.80); "
               f"{sum(1 for m in mt if m[11]=='Probable match')} probable (≥ 0.90); none classified exact (no barcodes)")
    add_sheet("PRODUCT_MATCHING", MT_COLS, mt, "Candidate identity matches between sources. Similarity alone is never an exact match.",
              key="matching_id")

    add_sheet("PRODUCT_RECOMMENDATIONS", ["recommendation_id", "original_product_id", "recommended_product_id",
                                         "category_match", "nutrition_comparison", "ingredient_comparison",
                                         "price_comparison", "recommendation_score", "ranking", "explanation",
                                         "recommendation_type", "model_version", "verification_status"], [],
              "Empty on purpose: the app computes alternatives on request and none have been evaluated or stored.",
              key="recommendation_id")

    # ------------------------------------------------------------------ IMAGE_OCR_DATA
    ev = [json.loads(l) for l in open(ROOT / "data/eval/fdi_eval_v1.jsonl", encoding="utf-8") if l.strip()]
    res = json.load(open(ROOT / "reports/fdi_eval_results.json", encoding="utf-8"))["label_photo"]["products"]
    res_by = {x["id"]: x for x in res}
    io_rows = []
    for x in (e for e in ev if e["task"] == "label_photo"):
        code = x["id"].split("-", 1)[1]
        pid = f"P-OFF-{code}" if f"P-OFF-{code}" in pm_ids else None
        rr = res_by.get(x["id"], {})
        fields = rr.get("fields", {})
        right = sum(1 for f in fields.values() if f.get("outcome") == "correct")
        for kind in ("nutrition", "ingredients"):
            url_ = x["input"].get(f"{kind}_image_url")
            if not url_:
                continue
            io_rows.append([f"IMG-{code}-{kind[:3]}", pid, f"{kind} panel photo", url_, "Open Food Facts image server",
                            "CC BY-SA (OFF images)", to_date(x.get("retrieved_on")), "Tesseract (evaluation v1)", None,
                            None, f"{right} of {len(fields)} nutrient fields correct" if kind == "nutrition" else None,
                            None, "not corrected", "evaluation only; OCR text not stored"])
    add_sheet("IMAGE_OCR_DATA", ["image_id", "product_id", "image_type", "image_url_or_path", "image_source",
                                 "image_rights_status", "image_collection_date", "OCR_engine", "OCR_text",
                                 "extracted_ingredients", "extracted_nutrition", "extraction_confidence",
                                 "correction_status", "reviewer_notes"], io_rows,
              "Real pack photos used in evaluation v1, with the measured OCR outcome.", key="image_id")
    add_sheet("FOOD_COMPOSITION_REFERENCE", ["reference_id", "food_name", "compound_name", "nutrient_name",
                                            "nutrient_value", "unit", "food_category", "source_id", "source_record_id",
                                            "license", "evidence_reference", "applicability", "limitations"], [],
              "Empty: no FooDB or INDB file is available locally; nothing was downloaded.", key="reference_id")
    add_sheet("FOOD_IMAGE_ML_REFERENCE", ["image_record_id", "dataset_name", "source_record_id", "food_description",
                                         "image_type", "modality", "annotation_type", "energy_kcal", "protein_g",
                                         "carbohydrate_g", "fat_g", "dataset_split", "license", "applicability",
                                         "limitations"], [],
              "Empty: Nutrition5k was not downloaded (181 GB archive; task restriction).", key="image_record_id")

    # ------------------------------------------------------------------ ML_TRAINING_DATA
    ML_COLS = ["sample_id", "product_id", "sample_type", "input_text", "input_image_reference", "category_label",
               "ingredient_label", "claim_label", "target_variable", "annotation_source", "annotation_status",
               "dataset_split", "leakage_group", "source_id"]
    ml = []
    bname_of = {r[0]: r[7] for r in pm}
    name_of = {r[0]: r[4] for r in pm}
    for r in pm:
        if r[12] and r[12].startswith("CAT-PRJ-") and r[32] == "OFF product record":
            ml.append([f"ML-CAT-{len(ml) + 1:05d}", r[0], "category classification", " ".join(x for x in (r[7], r[4]) if x),
                       None, r[12][8:], None, None, "category_label", "OFF categories_tags mapped by data/reference/off_category_map.csv",
                       "weak label, not reviewed", None, r[6] or f"no-brand:{r[0]}", "SRC-OFF"])
    for r in pm:
        if r[0].startswith("P-MND-"):
            ml.append([f"ML-EXT-{len(ml) + 1:05d}", r[0], "category classification (external set)",
                       " ".join(x for x in (r[7], r[4]) if x), None, r[13], None, None, "category_label",
                       "category as published by the Mendeley dataset (different taxonomy)", "label as published, not mapped",
                       None, r[6] or f"no-brand:{r[0]}", "SRC-MENDELEY"])
    gold_i = read_csv(ROOT / "data/verified/eval/ingredient_gold.csv")
    for r in gold_i.itertuples():
        ml.append([f"ML-ING-{len(ml) + 1:05d}", None, "ingredient classification", r.text, None, None, r.expected_class,
                   None, "ingredient_label", "team gold set (data/verified/eval/ingredient_gold.csv)",
                   "gold label (team, in-sample)", None, None, "SRC-PROJECT"])
    gold_c = read_csv(ROOT / "data/verified/eval/claim_gold.csv")
    for r in gold_c.itertuples():
        ml.append([f"ML-CLM-{len(ml) + 1:05d}", None, "claim status", r.claim_text, None, None, None, r.expected_status,
                   "claim_label", "team gold set derived from FSSAI rules (data/verified/eval/claim_gold.csv)",
                   "gold label (team, derived from the rules)", None, None, "SRC-PROJECT"])
    add_sheet("ML_TRAINING_DATA", ML_COLS, ml,
              "Labelled examples that exist today. No split is assigned yet (no legitimate split has been made); synthetic records excluded.",
              key="sample_id")

    MR_COLS = ["model_id", "model_name", "task", "algorithm", "training_dataset", "dataset_version", "training_date",
               "feature_set", "target_label", "precision", "recall", "f1_score", "macro_f1", "accuracy",
               "evaluation_method", "test_population", "unseen_brand_evaluation", "limitations", "model_status"]
    mr = [
        ["M-001", "Nutrition score", "nutrition scoring", "weighted rules (config/scoring.json)", None, "methodology 0.1.0",
         None, "per-100 g/ml nutrients", "score 0–100, grade A–E", None, None, None, None, None,
         "agreement with OFF Nutri-Score: Spearman 0.737 (95% CI 0.712–0.761); same grade 61%; balanced accuracy 43%",
         "1,712 OFF products (evaluation v1, 18 Nov 2026)", "no", "Nutri-Score is a reference, not truth; no held-out split", "rule-based, deployed"],
        ["M-002", "Ingredient classifier", "ingredient class", "dictionary rules (ingredient_terms.csv)", None, "0.1.0", None,
         "ingredient phrase", "ingredient class", 1.0, 1.0, 1.0, None, None, "team gold set", "57 phrases",
         "no", "in-sample: written by the rule authors", "rule-based, deployed"],
        ["M-003", "Claim checker", "claim status", "FSSAI rules (fssai_claims.csv)", None, "0.1.0", None, "claim text + nutrients",
         "claim status", None, None, None, None, 1.0, "hand-worked cases", "22 cases", "no",
         "cases derived from the same rules", "rule-based, deployed"],
        ["M-004", "Pack photo OCR", "nutrient extraction from photos", "Tesseract OCR + regex parser", None, "pre-trained engine",
         None, "photo", "nutrient values", 0.36, None, None, None, 0.01, "field-level vs OFF typed values",
         "57 real OFF photos, 425 fields", "n/a", "coverage 3%", "pre-trained, deployed (experimental)"],
        ["M-005", "Shop page extractor", "nutrient extraction from pages", "JSON-LD + HTML rules", None, "0.1.0", None, "HTML",
         "nutrient values", None, None, None, None, 0.0, "field-level vs hand-copied label values", "12 real shop pages",
         "n/a", "5 of 12 pages refused (HTTP 403)", "rule-based, deployed"],
        ["M-006", "Product similarity", "find comparable products", "TF-IDF + cosine kNN fitted per request", None, None, None,
         "name, brand, category, ingredients", "similar products", None, None, None, None, None, "not evaluated", None,
         "no", "no relevance judgements", "unsupervised, deployed"],
        ["M-007", "Category classifier", "product category", "planned: TF-IDF + logistic regression", "ML_TRAINING_DATA (category rows)",
         None, None, "brand + name (+ ingredients)", "category_label", None, None, None, None, None,
         "planned: brand-grouped split, keyword baseline, macro-F1", None, "planned", "not trained yet", "planned"],
    ]
    add_sheet("ML_MODEL_REGISTER", MR_COLS, mr, "Every analysis component, its true type and only measured metrics.", key="model_id")

    # ------------------------------------------------------------------ DATA_QUALITY_REPORT
    DQ_COLS = ["quality_check_id", "table_name", "field_name", "check_type", "total_records", "valid_records",
               "invalid_records", "missing_records", "duplicate_records", "completeness_percentage", "quality_status",
               "issue_description", "recommended_action", "audit_date"]
    dq = []

    def dq_row(table, field, ctype, total, valid=None, invalid=None, missing=None, dup=None, issue=None, action=None,
               status=None):
        comp = round(100 * (total - (missing or 0)) / total, 1) if total else None
        status = status or ("pass" if not (invalid or missing or dup) else ("warning" if (comp or 0) >= 50 else "fail"))
        dq.append([f"DQ-{len(dq) + 1:03d}", table, field, ctype, total, valid, invalid, missing, dup, comp, status,
                   issue, action, BUILD_DATE])

    g = f_dq.assign(IsIssue=f_dq.IsIssue.astype(int)).groupby(["CheckType", "Field"]).IsIssue.agg(["size", "sum"])
    for (ctype, field), row in g.iterrows():
        tot, iss = int(row["size"]), int(row["sum"])
        if ctype == "completeness":
            dq_row("PRODUCT_MASTER (OFF)", field, "completeness", tot, tot - iss, None, iss, None,
                   f"{iss} OFF products lack {field}", "keep blank; never impute zero")
        else:
            dq_row("PRODUCT_MASTER (OFF)", field, f"validity: {field}", 26305, 26305 - iss, iss if field != "identity" else None,
                   None, iss if field == "identity" else None, f"{iss} products flagged ({field})", "review flagged rows")
    off_rows = [r for r in pm if r[32] == "OFF product record"]
    inv = sum(1 for r in off_rows if r[3] is False)
    dq_row("PRODUCT_MASTER (OFF)", "barcode", "GTIN check digit", len(off_rows), len(off_rows) - inv, inv, 0, None,
           f"{inv} barcodes fail the GS1 check digit (kept, gtin column left blank)", "flag; do not drop")
    m_rows = [r for r in pm if r[0].startswith("P-MND-")]
    dq_row("PRODUCT_MASTER (Mendeley)", "barcode", "completeness", len(m_rows), 0, None, len(m_rows), None,
           "source has no barcode column", "match by brand + name only; never exact")
    dup_nb = mnd.duplicated(["Item name", "Brand_Name"], keep=False).sum()
    dq_row("PRODUCT_MASTER (Mendeley)", "product_name + brand", "duplicates", len(m_rows), None, None, None, int(dup_nb),
           f"{int(dup_nb)} rows share a name + brand (9 pairs, often different prices → probably different pack sizes)",
           "keep both; flag for review")
    for col, name, _ in MND_NUT:
        s = mnd[col].map(blank)
        miss = int(s.isna().sum())
        nonnum = int((s.notna() & s.map(num).isna()).sum())
        zeros = int((s.map(num) == 0).sum())
        dq_row("NUTRITION_FACTS (Mendeley)", name, "completeness and type", len(mnd), len(mnd) - miss - nonnum, nonnum,
               miss, None, (f"{nonnum} non-numeric values (e.g. '<0.5', '7,65'); " if nonnum else "") + f"{zeros} zeros"
               + (" that may mean 'not declared'" if name in AMBIGUOUS_ZERO else ""),
               "keep original text; parse only clean numbers")
    for col in ("Source_of_Data", "Collection_Date", "Collected_By", "Remarks"):
        miss = int(mnd[col].map(blank).isna().sum())
        dq_row("PRODUCT_MASTER (Mendeley)", col, "provenance completeness", len(mnd), len(mnd) - miss, None, miss, None,
               f"{miss} of {len(mnd)} rows have no {col}", "treat all rows as unverified")
    dq_row("PRODUCT_PRICE_OBSERVATIONS", "observation_timestamp", "freshness", len(po), len(po), None, 0, None,
           "workbook rows all dated 2026-11-16; invoices Oct 2026; no time series", "collect dated observations",
           status="warning")
    dq_row("PRODUCT_PRICE_OBSERVATIONS", "verification_status", "evidence", len(po), 21, 80, None, None,
           "80 of 101 rows are unverified workbook observations", "verify against listing or invoice")
    dq_row("PRODUCT_MASTER (all)", "verification_status", "verification coverage", len(pm), 0, None, None, None,
           "0 records verified against a physical pack", "fill data/verified/pack_check", status="fail")
    add_sheet("DATA_QUALITY_REPORT", DQ_COLS, dq, "Aggregated quality checks per table and field.", key="quality_check_id")

    # ------------------------------------------------------------------ PROGRESS TRACKER
    phases = [
        ("Repository stabilisation", "backend", "Critical", "Done", "2026-11-20", "2026-11-20", 2, 100,
         "reports/BUG_AND_ERROR_REGISTER.md; commit pending approval", "commit decision", "review and commit"),
        ("URL acquisition and extraction", "acquisition", "High", "Not started", None, None, 2, 0,
         "reports/PRIORITIZED_IMPLEMENTATION_ROADMAP.md", "BUG-26, BUG-28", "canonicalize_url and DNS pinning"),
        ("Dataset cleaning and consolidation", "data engineering", "Critical", "In progress", "2026-11-20", None, 3, 30,
         "data/analytics/MINOR_PROJECT_MASTER_DATA_WAREHOUSE.xlsx", "pack-check and price sheets empty", "start pack checks"),
        ("Legitimate dataset expansion", "data engineering", "High", "In progress", "2026-11-20", None, 3, 50,
         "~/Downloads/powerbi_dataset (26,305 OFF rows)", "Mendeley licence check", "confirm licences"),
        ("Product identity resolution", "data engineering", "High", "Not started", None, None, 2, 0,
         "PRODUCT_MATCHING sheet", "no barcodes in Mendeley", "match-class function"),
        ("ML dataset and category classifier", "AI/ML", "Critical", "Not started", None, None, 4, 0,
         "ML_TRAINING_DATA sheet", "labels are weak", "brand-grouped split"),
        ("Nutrition and ingredient intelligence", "nutrition intelligence", "High", "Not started", None, None, 3, 0,
         "reports/fdi_eval_results.md", "placeholder thresholds", "held-out validation"),
        ("Recommendation evaluation", "recommendations", "Medium", "Not started", None, None, 2, 0, None,
         "no relevance judgements", "judge 30 products"),
        ("Frontend and backend integration", "frontend", "High", "Not started", None, None, 3, 0, None, None, "accessibility pass"),
        ("PostgreSQL scale-up (migration 0003)", "database", "High", "Not started", None, None, 2, 0, None,
         "5-category CHECK", "design migration"),
        ("Power BI report (5 pages)", "Power BI", "High", "Not started", None, None, 4, 0, "docs/POWER_BI_DATA_MODEL_GUIDE.md",
         "real prices", "build pages 1, 2, 5"),
        ("End-to-end testing", "testing", "High", "Not started", None, None, 2, 0, None, None, "acceptance run"),
        ("Documentation and research report", "documentation", "Medium", "Not started", None, None, 3, 0, None, None, "consolidate"),
        ("Final demonstration", "presentation", "Medium", "Not started", None, None, 1, 0, None, None, "rehearse"),
    ]
    pt = []
    for i, (name, ws, pri, st, a_s, a_e, eff, pct, ref_, issue, nxt) in enumerate(phases, 1):
        pt.append([f"T-{i:02d}", ws, name, f"Roadmap phase {i}", pri, st, f"T-{i - 1:02d}" if i > 1 else None, None, None,
                   to_date(a_s), to_date(a_e), eff, eff if st == "Done" else None, pct, ref_, issue, nxt])
    add_sheet("PROJECT_PROGRESS_TRACKER", ["task_id", "workstream", "task_name", "description", "priority", "status",
                                          "dependency", "planned_start", "planned_end", "actual_start", "actual_end",
                                          "estimated_effort", "actual_effort", "completion_percentage",
                                          "evidence_or_file_reference", "pending_issue", "next_action"], pt,
              "Sole-developer tracker of the 14 roadmap phases (effort in days).", key="task_id")

    # ------------------------------------------------------------------ KPI REFERENCE
    K = [
        ("Total unique products", "How big is the real catalogue?", "Distinct real product records",
         "DISTINCTCOUNT(product_id) where is_synthetic = FALSE", "PRODUCT_MASTER", "product_id", "count", "distinct count", "Counts records, not verified SKUs"),
        ("Verified products", "How much is checked against a pack?", "Products with verification_status = verified",
         "COUNTROWS(FILTER(PRODUCT_MASTER, verification_status = \"verified\"))", "PRODUCT_MASTER", "verification_status", "count", "count", "0 today"),
        ("Brands", "How many brands are covered?", "Distinct brands", "DISTINCTCOUNT(brand_id)", "PRODUCT_MASTER", "brand_id", "count", "distinct count", "Brand spellings normalised only by case and punctuation"),
        ("Categories", "How many categories?", "Distinct categories", "DISTINCTCOUNT(category_id)", "PRODUCT_MASTER", "category_id", "count", "distinct count", "Mixes OFF tags and app categories"),
        ("Ingredient coverage", "How many products list ingredients?", "Products with ≥ 1 ingredient row",
         "DISTINCTCOUNT(PRODUCT_INGREDIENT_BRIDGE[product_id]) / [Total unique products]", "PRODUCT_INGREDIENT_BRIDGE", "product_id", "%", "ratio", "OFF ingredients are crowd-typed"),
        ("Nutrition coverage", "How many products have nutrition?", "Products with an energy_kcal row",
         "CALCULATE(DISTINCTCOUNT(NUTRITION_FACTS[product_id]), NUTRITION_FACTS[nutrient_name] = \"energy_kcal\") / [Total unique products]", "NUTRITION_FACTS", "nutrient_name", "%", "ratio", "Missing ≠ zero"),
        ("Average sugar", "Which categories are sugar-dense?", "Mean total sugars per 100 g",
         "AVERAGE over normalized_per_100g where nutrient_name = total_sugars_g and confidence is not 'outside plausible range'", "NUTRITION_FACTS", "normalized_per_100g", "g/100 g", "mean", "Only products that declare it"),
        ("Average protein", "Protein density", "Mean protein per 100 g", "as above for protein_g", "NUTRITION_FACTS", "normalized_per_100g", "g/100 g", "mean", "Only declared values"),
        ("Average sodium", "Salt load", "Mean sodium per 100 g", "as above for sodium_mg", "NUTRITION_FACTS", "normalized_per_100g", "mg/100 g", "mean", "Only declared values"),
        ("Average fibre", "Fibre density", "Mean fibre per 100 g", "as above for fibre_g", "NUTRITION_FACTS", "normalized_per_100g", "g/100 g", "mean", "Fibre often undeclared"),
        ("Price observations", "How much price evidence exists?", "Rows in the price table", "COUNTROWS(PRODUCT_PRICE_OBSERVATIONS)", "PRODUCT_PRICE_OBSERVATIONS", "price_observation_id", "count", "count", "80 of 101 unverified"),
        ("Median price per 100 g", "Typical unit price", "Median of price_per_100g", "MEDIAN(PRODUCT_PRICE_OBSERVATIONS[price_per_100g])", "PRODUCT_PRICE_OBSERVATIONS", "price_per_100g", "INR/100 g", "median", "Only rows with a parseable pack size; mixed products"),
        ("Data completeness", "How complete are records?", "Mean completeness across checked fields", "AVERAGE(DATA_QUALITY_REPORT[completeness_percentage])", "DATA_QUALITY_REPORT", "completeness_percentage", "%", "mean", "Unweighted across checks"),
        ("Duplicate candidates", "How many possible duplicates?", "Sum of duplicate_records", "SUM(DATA_QUALITY_REPORT[duplicate_records])", "DATA_QUALITY_REPORT", "duplicate_records", "count", "sum", "Candidates, not confirmed"),
        ("Valid GTIN percentage", "Are barcodes trustworthy?", "Share of barcodes passing the check digit", "DIVIDE(COUNTROWS(FILTER(PRODUCT_MASTER, gtin_valid = TRUE)), COUNTROWS(FILTER(PRODUCT_MASTER, NOT ISBLANK(barcode))))", "PRODUCT_MASTER", "gtin_valid", "%", "ratio", "Synthetic codes count as invalid; filter them out"),
        ("Claim verification coverage", "How many claims were assessed?", "Assessed claims / all claim rows", "DIVIDE(COUNTROWS(FILTER(PRODUCT_CLAIMS, LEFT(claim_id,6) = \"CL-ENG\")), COUNTROWS(PRODUCT_CLAIMS))", "PRODUCT_CLAIMS", "claim_id", "%", "ratio", "OFF label tags are not assessed"),
        ("Model F1-score", "How good are trained models?", "Macro-F1 of trained models", "MAX(ML_MODEL_REGISTER[macro_f1]) for status = trained", "ML_MODEL_REGISTER", "macro_f1", "0–1", "max", "No trained model yet: blank"),
    ]
    add_sheet("POWER_BI_KPI_REFERENCE", ["kpi_id", "kpi_name", "business_question", "definition", "calculation_logic",
                                        "source_table", "source_column", "unit", "aggregation_method", "interpretation",
                                        "limitations"],
              [[f"KPI-{i:02d}", *k[:7], k[7], "see definition", k[8]] for i, k in enumerate(K, 1)],
              "KPI definitions for the Power BI pages.", key="kpi_id")

    # ------------------------------------------------------------------ RESEARCH REGISTER
    R = [
        ("Which nutrition-claim conditions apply in India?", "Food Safety and Standards (Advertising and Claims) Regulations, 2018 (compendium 14-12-2022)", "FSSAI", 2018, "FSSAI",
         "https://www.fssai.gov.in/upload/uploadfiles/files/Compendium_Advertising_Claims_Regulations_14_12_2022.pdf", "regulation", "Schedule I claim conditions", "fssai_claims.csv rules", "legal text, not health evidence", "regulatory", "public document", "verified_official_text"),
        ("What protein RDA to use?", "Nutrient Requirements for Indians", "ICMR-NIN", 2020, "ICMR-NIN", None, "expert report", "RDA 54 g/day sedentary adult man", "protein claim thresholds", "one reference person", "authoritative", "public document", "to confirm with guides"),
        ("How to set red thresholds?", "Guide to creating a front of pack nutrition label", "UK Department of Health / FSA", 2016, "UK DH", None, "guidance", "high/medium/low bounds", "provisional red bounds", "UK, not Indian", "moderate", "OGL", "placeholder"),
        ("Is the score sensible?", "Nutri-Score algorithm", "Santé publique France", 2023, "Santé publique France", None, "nutrient profiling", "A–E grades", "agreement reference (ρ 0.74)", "reference, not truth", "moderate", "public", "used as reference"),
        ("What does OFF India contain?", "Open Food Facts database", "Open Food Facts contributors", 2026, "openfoodfacts.org", "https://world.openfoodfacts.org", "crowdsourced database", "26,305 India products (19 Nov 2026)", "main catalogue", "crowdsourced, unverified", "moderate", "ODbL 1.0", "unverified"),
        ("Independent Indian packaged-food data", "Indian Packaged Foods Nutritional Composition Dataset", "Prashanth D. S., Devadiga A., Saathwik S.", 2026, "Mendeley Data", "https://doi.org/10.17632/rhswn9z9xr.1", "label transcription", "852 products, per serving", "external test set", "no barcodes; provenance sparse", "low–moderate", "CC BY 4.0 (README; confirm)", "unverified"),
        ("Ingredient compound knowledge", "FooDB", "Wishart lab (TMIC)", 2020, "foodb.ca", "https://foodb.ca", "database", "~70,900 compounds", "ingredient knowledge", "non-commercial only", "moderate", "CC BY-NC 4.0", "not imported"),
        ("Visual nutrition estimation", "Nutrition5k: Towards Automatic Nutritional Understanding of Generic Food", "Thames et al.", 2021, "CVPR", "https://arxiv.org/abs/2103.03375", "dataset paper", "5,066 dishes (paper)", "optional CV experiment", "US cafeteria meals", "moderate", "CC BY 4.0 (confirm)", "not imported"),
        ("Indian food composition", "Indian Nutrient Databank (INDB)", "Anuvaad Solutions / University of Edinburgh", 2024, "Current Developments in Nutrition", "https://pmc.ncbi.nlm.nih.gov/articles/PMC11277795", "database paper", "raw foods + 1,014 recipes", "nutrient plausibility", "not packaged products", "moderate", "unverified", "not imported"),
        ("How to model for Power BI?", "Understand star schema and the importance for Power BI", "Microsoft", 2024, "Microsoft Learn", "https://learn.microsoft.com/power-bi/guidance/star-schema", "guidance", "separate facts and dimensions", "workbook design", "vendor guidance", "practice", "public", "applied"),
    ]
    add_sheet("RESEARCH_AND_EVIDENCE_REGISTER", ["evidence_id", "research_question", "reference_title", "author",
                                                "publication_year", "publication_or_source", "DOI_or_URL",
                                                "methodology", "relevant_finding", "project_application",
                                                "limitations", "evidence_strength", "license", "verification_status"],
              [[f"EV-{i:02d}", *r] for i, r in enumerate(R, 1)], "References behind the methodology and data sources.", key="evidence_id")

    # ------------------------------------------------------------------ SOURCE REGISTER
    S = [
        ("SRC-OFF", "Open Food Facts", "crowdsourced product database", "https://world.openfoodfacts.org", "OFF full export, India-tagged (snapshot 2026-11-19)",
         "ODbL 1.0 (database), DbCL (contents), images CC BY-SA", "use and share with attribution; share-alike for changed databases", "allowed with ODbL obligations",
         "official CSV export (built earlier into ~/Downloads/powerbi_dataset)", OFF_SNAPSHOT, "daily export", 26305, "names 87%, nutrition ~43%", "medium", "unverified (crowdsourced)",
         "values can be wrong or stale; skewed to national brands", "main catalogue; PackSense and Shelfpedia would duplicate it"),
        ("SRC-PACKSENSE", "PackSense India", "derived dataset", "https://huggingface.co/datasets/PackSense/packsense-india", "release 2026-11-03",
         "ODbL 1.0", "as OFF", "allowed with ODbL obligations", "not acquired", None, "monthly", 25209, "no ingredients, no images", "medium", "unverified",
         "copy of OFF; not independent", "cross-check only; not imported"),
        ("SRC-SHELFPEDIA", "Shelfpedia India", "unknown", None, None, "unknown", "unknown", "unknown", "not found", None, None, None, None, None, "not found",
         "could not be located in search (20 Nov 2026)", "if it is OFF-derived it would duplicate SRC-OFF"),
        ("SRC-MENDELEY", "Indian Packaged Foods Nutritional Composition Dataset", "third-party research dataset", "https://data.mendeley.com/datasets/rhswn9z9xr/1", "packaged_foods_india.csv (852 rows)",
         "CC BY 4.0 (README; confirm on Mendeley page)", "use with attribution", "allowed if CC BY confirmed", "user-supplied local file", None, "one-off (v1)", 852,
         "ingredients 100%; no barcode or pack size", "low–medium", "unverified (third-party dataset)", "per serving; ambiguous zeros; provenance on 2–3 rows", "duplicate upload -Ieivcg.csv is identical (counted once)"),
        ("SRC-FOODB", "FooDB", "food composition / compounds", "https://foodb.ca", "FooDB v1.0", "CC BY-NC 4.0", "non-commercial use with attribution",
         "NOT permitted without the authors' permission", "not acquired", None, "infrequent", None, "compounds, not products", "medium", "reference", "not packaged SKUs", "ingredient knowledge only"),
        ("SRC-NUTRITION5K", "Nutrition5k", "food image dataset", "https://github.com/google-research-datasets/Nutrition5k", "Nutrition5k", "CC BY 4.0 (confirm)", "use with attribution",
         "allowed if CC BY confirmed", "not acquired (181 GB)", None, "static", None, "dish images, videos, depth, nutrition", "high (for its domain)", "reference",
         "US cafeteria meals; not packaged labels", "computer-vision experiment only"),
        ("SRC-DAILYFOOD", "Daily Food and Nutrition Dataset", "meal-level dataset", "https://www.kaggle.com/datasets/adilshamim8/daily-food-and-nutrition-dataset", "daily_food_nutrition_dataset.csv",
         "unknown (check Kaggle page)", "unknown", "unknown", "user-supplied local file (not imported)", None, None, 651, "no brand/barcode", "low", "unverified",
         "6 malformed and 54 duplicate rows", "meal analytics only; not imported"),
        ("SRC-INDB", "Indian Nutrient Databank (INDB)", "food composition", "https://pmc.ncbi.nlm.nih.gov/articles/PMC11277795", "INDB", "unverified", "unknown", "unknown",
         "not acquired", None, None, None, "foods and recipes", "medium", "reference", "not packaged products", "nutrient plausibility only"),
        ("SRC-OPENMRP", "OpenMRP", "unknown", None, None, "unknown", "unknown", "unknown", "not found", None, None, None, None, None, "not found", "could not be located", None),
        ("SRC-INVOICE", "Team Zepto purchase invoices", "team evidence", None, "data/prices/zepto_invoice_items.csv", "team-owned", "project use", "n/a", "hand-copied from invoices",
         None, "ad hoc", 21, "price, MRP, date", "high", "invoice-backed", "21 lines, Delhi, Oct 2026", "only evidence-backed prices"),
        ("SRC-WORKBOOK", "Team multi-retailer workbook", "team observations", None, "authentic_multi_retailer_dataset.xlsx → data/prices/workbook_retailer_prices.csv", "team-owned", "project use", "n/a",
         "hand-recorded", date(2026, 11, 16), "one-off", 80, "price only; no listing URL", "low", "unverified", "single day", "not live prices"),
        ("SRC-SYNTHETIC", "Synthetic demo records", "synthetic", None, "data/sample/synthetic_products.jsonl", "project-generated", "demo only", "n/a",
         "generated by scripts/make_synthetic_sample.py", None, None, 40, "full", "n/a", "synthetic", "not real products", "excluded from ML evaluation"),
        ("SRC-PROJECT", "Project reference and gold files", "project reference", None, "data/reference/*.csv, data/verified/eval/*.csv", "team-owned", "project use", "n/a",
         "team-written", None, "as edited", None, None, "medium", "seed / team gold", "small, in-sample", None),
    ]
    add_sheet("DATA_SOURCE_REGISTER", ["source_id", "source_name", "source_type", "source_url", "dataset_name", "license",
                                      "permitted_usage", "commercial_reuse_status", "acquisition_method",
                                      "collection_date", "update_frequency", "record_count", "field_coverage",
                                      "quality_rating", "verification_status", "limitations", "provenance_notes"],
              [list(s) for s in S], "Every source with licence, reuse status and limitations.", key="source_id")

    # ------------------------------------------------------------------ VALIDATION LISTS
    lists = {
        "product_categories": list(PROJECT_CATS) + ["other / OFF tag", "Mendeley category"],
        "nutrient_units": ["kcal", "g", "mg", "mcg"],
        "quantity_units": ["g", "ml", "kg", "l"],
        "verification_statuses": ["verified", "reviewed", "unverified", "unverified (crowdsourced)",
                                  "unverified (third-party dataset)", "synthetic (not a real product)"],
        "claim_statuses": ["Supported by available information", "Requires verification", "Insufficient information",
                           "Potentially inconsistent"],
        "matching_classifications": ["Exact match", "Probable match", "Different variant", "Alternative product", "Unresolved"],
        "dataset_split_names": ["train", "validation", "test", "external_test"],
        "source_types": sorted({s[2] for s in S}),
        "retailers": [r[1] for r in rt],
        "task_statuses": ["Not started", "In progress", "Blocked", "Done"],
        "priority_levels": ["Critical", "High", "Medium", "Low", "Future enhancement"],
    }
    n = max(len(v) for v in lists.values())
    vl = [[(v[i] if i < len(v) else None) for v in lists.values()] for i in range(n)]
    add_sheet("VALIDATION_LISTS", list(lists), vl, "Controlled vocabularies used by the Excel data validations.")

    return log, lists, pm, nf, po


# --------------------------------------------------------------------------------------- dictionary

DESC = {
    "product_id": ("Stable product key: P-OFF-<barcode>, P-MND-<S.No>, P-SYN-<code>, P-PRC-<hash>", "text"),
    "brand_id": ("Brand key BR-<normalised brand>", "text"), "category_id": ("Category key (CAT-PRJ/OFF/MND-…)", "text"),
    "ingredient_id": ("Ingredient key ING-<n> or ING-ADD-<code>", "text"), "allergen_id": ("Allergen key", "text"),
    "retailer_id": ("Retailer key RET-<n>", "text"), "source_id": ("Source key (DATA_SOURCE_REGISTER)", "text"),
    "gtin": ("Barcode only when it passes the GS1 check digit; leading zeros kept", "text"),
    "barcode": ("Barcode exactly as in the source, leading zeros kept", "text"),
    "gtin_valid": ("TRUE when the barcode passes the GS1 check digit", "boolean"),
    "verification_status": ("Evidence level of the row (none verified against a pack yet)", "text"),
    "record_type": ("What the row is: OFF product, Mendeley candidate, price-only, synthetic", "text"),
    "is_synthetic": ("TRUE for made-up demo records", "boolean"),
    "exclude_from_ml_eval": ("TRUE when the row must not be used for real-world ML evaluation", "boolean"),
    "product_name": ("Product name exactly as in the source", "text"),
    "normalized_product_name": ("Lower-case name without punctuation, used for matching only", "text"),
    "brand_name": ("Brand as written in the source", "text"),
    "normalized_brand_name": ("Lower-case brand without punctuation; the brand_id is built from it", "text"),
    "category": ("Category label: app category when one applies, otherwise the source category", "text"),
    "subcategory": ("More specific source category (OFF tag or Mendeley sub-category)", "text"),
    "pack_quantity": ("Net quantity of one pack as declared", "number"),
    "quantity_unit": ("Unit of pack_quantity (g or ml); no g/ml conversion is made", "text"),
    "serving_size": ("Serving size the source values refer to", "number"),
    "data_quality_score": ("Share of key fields present (completeness), not accuracy", "number"),
    "nutrient_name": ("Nutrient code, e.g. energy_kcal, total_sugars_g, sodium_mg", "text"),
    "nutrient_value": ("Value as given by the source on its own basis (per 100 g/ml for OFF, per serving for Mendeley)", "number"),
    "original_value_text": ("Source value as text, kept so entries like '<0.5' are not lost", "text"),
    "normalized_per_100g": ("Value per 100 g (Mendeley: value x 100 / serving size)", "number"),
    "normalized_per_100ml": ("Value per 100 ml for liquids (OFF only)", "number"),
    "confidence": ("Plausibility flag or caveat for the value", "text"),
    "missing_reason": ("Why nutrient_value is blank", "text"),
    "ingredient_order": ("Position of the ingredient in the declared list (1 = first)", "number"),
    "declared_percentage": ("Percentage printed on the label; blank when not declared (never estimated)", "number"),
    "claim_status": ("Supported, requires verification, insufficient information or potentially inconsistent", "text"),
    "regulatory_reference": ("FSSAI regulation and clause the rule comes from", "text"),
    "combined_score": ("Overall 0-100 decision-support score from the rule engine (prototype)", "number"),
    "nutrition_score": ("Nutrition sub-score 0-100 (rule-based)", "number"),
    "selling_price": ("Price paid or listed, INR", "number"),
    "mrp": ("Maximum retail price printed or listed, INR", "number"),
    "price_per_100g": ("selling_price per 100 g of the observed pack", "number"),
    "listed_pack_quantity": ("Total quantity of the observed pack (a multipack such as 5 x 40 ml gives 200)", "number"),
    "listed_multipack_count": ("Number of units in a multipack (5 for '5 x 40 ml'); blank for a single pack", "number"),
    "observation_timestamp": ("Date the price was observed or invoiced", "date"),
    "name_similarity": ("Token-sort similarity of brand + name, 0-1; not proof of identity", "number"),
    "match_classification": ("Exact, probable, different variant, alternative product or unresolved", "text"),
    "category_label": ("Category label; weak label unless annotation_status says reviewed", "text"),
    "dataset_split": ("train / validation / test / external_test; blank until a legitimate split exists", "text"),
    "leakage_group": ("Group key (brand) that must stay within one split", "text"),
    "completeness_percentage": ("Share of records with a value in the field", "number"),
    "license": ("Licence under which the source may be used", "text"),
    "commercial_reuse_status": ("Whether commercial reuse is allowed", "text"),
}
FK = {"product_id": "PRODUCT_MASTER", "brand_id": "BRAND_DIMENSION", "category_id": "CATEGORY_DIMENSION",
      "ingredient_id": "INGREDIENT_MASTER", "allergen_id": "ALLERGEN_MASTER", "retailer_id": "RETAILER_DIMENSION",
      "source_id": "DATA_SOURCE_REGISTER", "source_product_id": "PRODUCT_MASTER", "candidate_product_id": "PRODUCT_MASTER",
      "original_product_id": "PRODUCT_MASTER", "recommended_product_id": "PRODUCT_MASTER"}
UNIT_HINT = {"nutrient_value": "nutrient_unit", "normalized_per_100g": "per 100 g", "normalized_per_100ml": "per 100 ml",
             "selling_price": "INR", "mrp": "INR", "price_per_100g": "INR per 100 g", "price_per_100ml": "INR per 100 ml",
             "pack_quantity": "quantity_unit", "serving_size": "serving_unit", "data_quality_score": "% of key fields present",
             "completeness_percentage": "%", "declared_percentage": "%", "estimated_effort": "days", "actual_effort": "days"}
PBI = {"PRODUCT_MASTER": "DimProduct", "BRAND_DIMENSION": "DimBrand", "CATEGORY_DIMENSION": "DimCategory",
       "DATA_SOURCE_REGISTER": "DimSource", "RETAILER_DIMENSION": "DimRetailer", "INGREDIENT_MASTER": "DimIngredient",
       "ALLERGEN_MASTER": "DimAllergen", "NUTRITION_FACTS": "FactNutrition", "PRODUCT_PRICE_OBSERVATIONS": "FactPriceObservation",
       "PRODUCT_ANALYSIS": "FactAnalysis", "DATA_QUALITY_REPORT": "FactDataQuality", "ML_MODEL_REGISTER": "FactModelEvaluation",
       "PRODUCT_INGREDIENT_BRIDGE": "BridgeProductIngredient", "PRODUCT_ALLERGEN_BRIDGE": "BridgeProductAllergen",
       "PRODUCT_CLAIMS": "BridgeProductClaim", "PRODUCT_MATCHING": "BridgeProductMatching"}


def infer_type(values):
    vs = [v for v in values if v is not None]
    if not vs:
        return "text (empty)"
    t = {type(v) for v in vs}
    if t <= {bool}:
        return "boolean"
    if t <= {int, float}:
        return "number"
    if t <= {date, datetime}:
        return "date"
    return "text"


def dictionary_rows():
    rows = []
    for name, cols, data, opts in SHEETS:
        if name in ("README_AND_PROJECT_GUIDE", "DATA_DICTIONARY"):
            continue
        for j, c in enumerate(cols):
            col_vals = [r[j] for r in data[:5000]]
            desc, _ = DESC.get(c, (c.replace("_", " "), None))
            nullable = any(v is None for v in col_vals) or not col_vals
            pk = c == opts.get("key")
            fk = FK.get(c) if not pk else None
            allowed = None
            if c == "claim_status":
                allowed = "VALIDATION_LISTS.claim_statuses"
            elif c == "match_classification":
                allowed = "VALIDATION_LISTS.matching_classifications"
            elif c in ("status",) and name == "PROJECT_PROGRESS_TRACKER":
                allowed = "VALIDATION_LISTS.task_statuses"
            elif c == "priority":
                allowed = "VALIDATION_LISTS.priority_levels"
            unit = UNIT_HINT.get(c)
            rows.append([name, c, desc[0].upper() + desc[1:], infer_type(col_vals), unit, allowed, nullable, pk, fk,
                         "see DATA_SOURCE_REGISTER via source_id" if "source_id" in cols else "project definition",
                         "copied as published" if c in ("product_name", "brand_name", "barcode") else None,
                         NOTES.get(name), PBI.get(name, "reference only"),
                         "label/target" if c.endswith("_label") or c == "target_variable" else
                         ("group key for leakage-safe splits" if c == "leakage_group" else None)])
    return rows


# --------------------------------------------------------------------------------------- writing

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")
VALIDATED = {"claim_status": "claim_statuses", "match_classification": "matching_classifications",
             "priority": "priority_levels", "dataset_split": "dataset_split_names"}


def write_workbook(lists):
    wb = Workbook(write_only=True)
    list_col = {k: get_column_letter(i + 1) for i, k in enumerate(lists)}
    list_len = {k: len(v) for k, v in lists.items()}
    for name, cols, data, opts in SHEETS:
        ws = wb.create_sheet(name[:31])
        ws.freeze_panes = "A2"
        widths = opts.get("widths", {})
        for j, c in enumerate(cols, 1):
            ws.column_dimensions[get_column_letter(j)].width = widths.get(c, min(max(len(c) + 4, 14), 40))
        n = max(len(data), 1)
        last = get_column_letter(len(cols))
        # data validation from VALIDATION_LISTS
        for j, c in enumerate(cols, 1):
            key = VALIDATED.get(c) or ("task_statuses" if (c == "status" and name == "PROJECT_PROGRESS_TRACKER") else None)
            if key:
                col = list_col[key]
                dv = DataValidation(type="list", formula1=f"VALIDATION_LISTS!${col}$2:${col}${list_len[key] + 1}",
                                    allow_blank=True)
                dv.add(f"{get_column_letter(j)}2:{get_column_letter(j)}{n + 1}")
                ws.data_validations.append(dv)
        # conditional formatting for status columns
        for j, c in enumerate(cols, 1):
            L = get_column_letter(j)
            rng = f"{L}2:{L}{n + 1}"
            if c in ("claim_status", "quality_status", "is_synthetic"):
                ws.conditional_formatting.add(rng, FormulaRule(
                    formula=[f'OR({L}2="Potentially inconsistent",{L}2="fail",{L}2=TRUE)'],
                    fill=PatternFill("solid", fgColor="F8CBAD")))
                ws.conditional_formatting.add(rng, FormulaRule(
                    formula=[f'OR({L}2="Supported by available information",{L}2="pass")'],
                    fill=PatternFill("solid", fgColor="C6EFCE")))
            if c == "completeness_percentage":
                ws.conditional_formatting.add(rng, CellIsRule(operator="lessThan", formula=["50"],
                                                              fill=PatternFill("solid", fgColor="FFEB9C")))
        header = []
        for c in cols:
            cell = WriteOnlyCell(ws, value=c)
            cell.fill, cell.font = HEADER_FILL, HEADER_FONT
            header.append(cell)
        ws.append(header)
        date_idx = {j for j, c in enumerate(cols) if any(isinstance(r[j], (date, datetime)) for r in data[:2000])}
        wrap_idx = {j for j, c in enumerate(cols) if name == "README_AND_PROJECT_GUIDE" and c == "content"}
        for r in data:
            out = []
            for j, v in enumerate(r):
                if j in date_idx and isinstance(v, (date, datetime)):
                    cell = WriteOnlyCell(ws, value=v)
                    cell.number_format = "yyyy-mm-dd"
                    out.append(cell)
                elif j in wrap_idx:
                    cell = WriteOnlyCell(ws, value=v)
                    cell.alignment = Alignment(wrap_text=True, vertical="top")
                    out.append(cell)
                else:
                    out.append(v)
            ws.append(out)
        if not data:
            ws.append([None] * len(cols))
        tname = "tbl_" + re.sub(r"[^A-Za-z0-9_]", "_", name)
        t = Table(displayName=tname, ref=f"A1:{last}{n + 1}")
        t._initialise_columns()
        for tc, c in zip(t.tableColumns, cols):
            tc.name = c
        t.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
        ws.add_table(t)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT)


def readme_rows(log):
    order = [s[0] for s in SHEETS]
    rows = [
        ("Project", "Title", "AI-Based Multimodal Packaged Food Analysis and Consumer Decision Support System"),
        ("Project", "Objective", "Help consumers understand, evaluate and compare Indian packaged foods with explainable, evidence-labelled analysis."),
        ("Workbook", "Purpose", "One relational, documented analytical source for Power BI, ML experiments, data validation and reporting."),
        ("Workbook", "Built", f"{BUILD_DATE} by scripts/build_master_workbook.py from local files only (no downloads, no scraping)."),
        ("Workbook", "How to use", "Each sheet is one Excel table (tbl_<SHEET>). Join tables only through the keys listed below. Read DATA_DICTIONARY before analysis."),
        ("Architecture", "Layers", "Dimensions (PRODUCT_MASTER, BRAND, CATEGORY, SOURCE, RETAILER, INGREDIENT, ALLERGEN) → facts (NUTRITION_FACTS, PRICES, ANALYSIS, DATA_QUALITY, MODEL_REGISTER) and bridges (ingredients, allergens, claims, matching). Reference sheets document sources, KPIs, evidence and progress."),
        ("Keys", "Primary keys", "product_id, brand_id, category_id, ingredient_id, allergen_id, retailer_id, source_id; every fact/bridge row also has its own id."),
        ("Keys", "Relationships", "PRODUCT_MASTER[product_id] 1→* NUTRITION_FACTS, PRODUCT_INGREDIENT_BRIDGE, PRODUCT_ALLERGEN_BRIDGE, PRODUCT_CLAIMS, PRODUCT_ANALYSIS, PRODUCT_PRICE_OBSERVATIONS, IMAGE_OCR_DATA, ML_TRAINING_DATA; BRAND/CATEGORY/SOURCE 1→* PRODUCT_MASTER; INGREDIENT_MASTER 1→* PRODUCT_INGREDIENT_BRIDGE; ALLERGEN_MASTER 1→* PRODUCT_ALLERGEN_BRIDGE; RETAILER 1→* PRICES."),
        ("Data rules", "Missing values", "Blank means unknown. Nothing missing was converted to zero. Zeros in the Mendeley data may mean 'not declared' and are flagged in NUTRITION_FACTS[confidence]."),
        ("Data rules", "Synthetic data", "40 synthetic demo records (P-SYN-*) are labelled is_synthetic = TRUE and excluded from ML_TRAINING_DATA. Filter them out of business visuals."),
        ("Data rules", "Verification", "No record has been verified against a physical pack. OFF is crowdsourced; Mendeley is third-party and per serving."),
        ("Data rules", "Prices", "Only 101 real rows: 21 invoice-backed and 80 unverified workbook rows from one day. These are not live prices."),
        ("Data rules", "Not product records", "FooDB, INDB, Nutrition5k and the Daily Food dataset are not packaged products and are not counted; their reference sheets are empty because nothing was downloaded."),
        ("Counts", "Honest total", f"{COUNTS['PRODUCT_MASTER']} product records: OFF 26,305, price-only 27, Mendeley candidates 852 (some probably duplicate OFF), synthetic 40. Not 50,000."),
        ("Power BI", "Import", "Get Data → Excel → select the tbl_* tables (not the sheets). Build relationships as in docs/POWER_BI_DATA_MODEL_GUIDE.md. Set single-direction filters from dimensions to facts."),
        ("AI/ML", "Usage", "Use ML_TRAINING_DATA category rows with a brand-grouped split (leakage_group). Use Mendeley rows as an external test set. Never use synthetic rows for evaluation."),
        ("Refresh", "Procedure", "Re-run scripts/build_master_workbook.py after the Power BI dataset or source files change; the script never edits its inputs."),
        ("Licensing", "Obligations", "OFF: ODbL (attribute Open Food Facts; share-alike). Mendeley: CC BY 4.0 (cite DOI 10.17632/rhswn9z9xr.1; confirm licence). FooDB: CC BY-NC (no commercial use). See DATA_SOURCE_REGISTER."),
        ("Terms", "GTIN", "Global Trade Item Number: the barcode; valid when its last digit matches the GS1 check-digit calculation."),
        ("Terms", "Star schema", "Model with central fact tables (measurements) linked to dimension tables (descriptions) by keys."),
        ("Terms", "Leakage group", "Rows sharing a value (brand) must stay in the same split so a model is not tested on brands it trained on."),
    ]
    rows += [("Sheet", s, NOTES.get(s, "")) for s in order]
    rows += [("Build log", f"step {i}", t) for i, t in enumerate(log, 1)]
    return [[a, b, c] for a, b, c in rows]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--powerbi-dir", default="~/Downloads/powerbi_dataset")
    ap.add_argument("--mendeley-csv", default="~/Downloads/packaged_foods_india.csv")
    args = ap.parse_args()
    log, lists, *_ = build(args)
    # README and DATA_DICTIONARY go first; DATA_SOURCE_REGISTER third (spec order), the rest as built
    NOTES["README_AND_PROJECT_GUIDE"] = "Guide to the workbook, keys, rules, licences and build log."
    NOTES["DATA_DICTIONARY"] = "Every column of every sheet with type, keys and usage."
    readme = ["README_AND_PROJECT_GUIDE", ["section", "item", "content"], [], {"widths": {"content": 120, "item": 24}}]
    SHEETS.insert(0, tuple(readme))
    dd_cols = ["table_name", "column_name", "description", "data_type", "unit", "allowed_values", "nullable",
               "primary_key", "foreign_key", "source", "transformation_rule", "business_definition", "PowerBI_usage",
               "ML_usage"]
    SHEETS.insert(1, ("DATA_DICTIONARY", dd_cols, [], {"widths": {"description": 50, "business_definition": 50}}))
    dd = dictionary_rows()
    SHEETS[1] = ("DATA_DICTIONARY", dd_cols, dd, SHEETS[1][3])
    COUNTS["DATA_DICTIONARY"] = len(dd)
    order = ["README_AND_PROJECT_GUIDE", "DATA_DICTIONARY", "DATA_SOURCE_REGISTER", "PRODUCT_MASTER", "BRAND_DIMENSION",
             "CATEGORY_DIMENSION", "NUTRITION_FACTS", "INGREDIENT_MASTER", "PRODUCT_INGREDIENT_BRIDGE", "ALLERGEN_MASTER",
             "PRODUCT_ALLERGEN_BRIDGE", "PRODUCT_CLAIMS", "PRODUCT_ANALYSIS", "PRODUCT_PRICE_OBSERVATIONS",
             "RETAILER_DIMENSION", "PRODUCT_MATCHING", "PRODUCT_RECOMMENDATIONS", "IMAGE_OCR_DATA",
             "FOOD_COMPOSITION_REFERENCE", "FOOD_IMAGE_ML_REFERENCE", "ML_TRAINING_DATA", "ML_MODEL_REGISTER",
             "DATA_QUALITY_REPORT", "PROJECT_PROGRESS_TRACKER", "POWER_BI_KPI_REFERENCE",
             "RESEARCH_AND_EVIDENCE_REGISTER", "VALIDATION_LISTS"]
    by = {s[0]: s for s in SHEETS}
    SHEETS[:] = [by[n] for n in order]
    rr = readme_rows(log)
    SHEETS[0] = ("README_AND_PROJECT_GUIDE", ["section", "item", "content"], rr, SHEETS[0][3])
    COUNTS["README_AND_PROJECT_GUIDE"] = len(rr)
    write_workbook(lists)
    stats = {"workbook": str(OUT.relative_to(ROOT)), "sheets": len(SHEETS), "rows": {s[0]: len(s[2]) for s in SHEETS},
             "build_log": log}
    (OUT.parent / "build_stats.json").write_text(json.dumps(stats, indent=2, default=str), encoding="utf-8")
    print(json.dumps(stats, indent=2, default=str))


if __name__ == "__main__":
    main()
