"""Bring the products named in the team's research workbooks into the app, with full analysis and images.

    PYTHONPATH=src python scripts/load_workbook_products.py

For every distinct product in data/annotation/imported_candidates/consolidated_product_candidates.csv
(misleading_indian_food_products.xlsx, indian_packaged_food_annotation_records.xlsx and
master_verified_food_corpus.xlsx):

1. Search Open Food Facts (free API, India first) by brand + name and pick the closest match.
2. Import it: nutrition, ingredients, minerals and the front-of-pack photo URL that Open Food Facts publishes
   (CC BY-SA). The photo is linked, not copied.
3. Score it like any other product.

The workbooks' own claims and statements stay in the annotation candidates; they are not used as label data.
Products without a reliable match are reported, not guessed. Results: data/samples/workbook_product_matches.csv.
"""
from __future__ import annotations

import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rapidfuzz import fuzz  # noqa: E402
from sqlalchemy import select  # noqa: E402

import catalog  # noqa: E402
from database.models import ProductRow  # noqa: E402
from database.session import session_scope  # noqa: E402

CANDIDATES = ROOT / "data" / "annotation" / "imported_candidates" / "consolidated_product_candidates.csv"
OUT = ROOT / "data" / "samples" / "workbook_product_matches.csv"
CUTOFF = 72
BRAND_ALIASES = {"gcmmf (amul)": "amul", "nestlé india": "nestle", "hindustan unilever": "", "mondelez india": "cadbury",
                 "mondelez": "cadbury", "pepsico india": "", "itc": "", "bikaner seva": "bikano", "marico": "",
                 "hector beverages": "paper boat", "unilever": "knorr", "orkla india (mtr)": "mtr",
                 "drums food international": "epigamia", "sproutlife foods (mamaearth/yoga bar)": "yoga bar",
                 "sproutlife foods": "yoga bar", "tata consumer products": "tata sampann", "adani wilmar": "fortune",
                 "everest food products": "everest", "britannia industries": "britannia",
                 "patanjali ayurved": "patanjali", "parle products": "parle", "dabur": "", "hershey india": "hershey's",
                 "kellogg's": "", "haldiram's": "", "mother dairy": "mother dairy", "mdh": "mdh"}


def products() -> list[tuple[str, str]]:
    seen, out = set(), []
    with open(CANDIDATES, encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            name = (r["normalized_product_name"] or r["original_product_name"] or "").strip()
            brand = (r["normalized_brand"] or r["original_brand"] or "").strip()
            key = name.lower()
            if name and key not in seen:
                seen.add(key)
                out.append((name, brand))
    return out


def query_for(name: str, brand: str) -> str:
    alias = BRAND_ALIASES.get(brand.lower(), brand)
    q = name.replace("(", " ").replace(")", " ")
    return q if not alias or alias.split()[0].lower() in q.lower() else f"{alias} {q}"


def main() -> int:
    rows = []
    with session_scope() as s:
        for name, brand in products():
            q = query_for(name, brand)
            result = {"workbook_product": name, "workbook_brand": brand, "search": q, "status": "not found",
                      "product_id": "", "matched_name": "", "match_score": "", "grade": "", "score": "",
                      "image_url": "", "open_food_facts_url": "", "note": ""}
            for attempt in range(4):
                try:
                    hits = catalog._off_search(q, None, 10, india_only=True) or catalog._off_search(q, None, 10, india_only=False)
                    break
                except catalog.CatalogError as exc:
                    hits = []
                    result["note"] = exc.message
                    time.sleep(15 * (attempt + 1))
            scored = sorted(((fuzz.token_set_ratio(q.lower(), f"{h.get('brands') or ''} {h.get('product_name') or ''}".lower()),
                              fuzz.ratio(q.lower(), f"{h.get('brands') or ''} {h.get('product_name') or ''}".lower()), h)
                             for h in hits if h.get("product_name") and h.get("code")),
                            key=lambda t: (-t[0], -t[1]))
            if scored and scored[0][0] >= CUTOFF:
                best = scored[0][2]
                try:
                    out = catalog.import_off(s, str(best["code"]))
                    row = s.get(ProductRow, out["product_id"])
                    rep = out["report"]
                    result.update(status="imported", product_id=out["product_id"],
                                  matched_name=f"{best.get('brands') or ''} {best.get('product_name')}".strip(),
                                  match_score=round(scored[0][0]), grade=rep["overall"].get("grade") or "",
                                  score=rep["overall"].get("score") if rep["overall"].get("score") is not None else "",
                                  image_url=((row.field_evidence or {}).get("image_url") or {}).get("value") or "",
                                  open_food_facts_url=f"https://world.openfoodfacts.org/product/{best['code']}",
                                  note="" if rep["overall"].get("score") is not None else "Open Food Facts has too little nutrition to grade it")
                    s.commit()
                except catalog.CatalogError as exc:
                    result["note"] = exc.message
            elif scored:
                result["note"] = f"closest Open Food Facts result was too different ({scored[0][2].get('product_name')})"
            rows.append(result)
            print(result["status"], "|", name, "->", result["matched_name"], result["grade"], flush=True)
            time.sleep(6.5)  # Open Food Facts search allows 10 requests a minute
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"{sum(r['status'] == 'imported' for r in rows)} of {len(rows)} imported -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
