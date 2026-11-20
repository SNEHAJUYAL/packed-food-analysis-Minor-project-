"""Write a sample file of products to try in the app: data/samples/sample_products.xlsx (and .csv).

    PYTHONPATH=src python scripts/make_sample_file.py [--base http://localhost:3000]

Includes every product that has a recorded price or came from the team's workbooks, plus the best-documented
products of each category. Each row has the grade, the evidence behind it, and links to try: the report, the
typed-name search, the Open Food Facts page and the product photo.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import catalog  # noqa: E402
from database import repository as repo  # noqa: E402
from database.session import session_scope  # noqa: E402

OUT = ROOT / "data" / "samples"
COLUMNS = ["product", "brand", "category", "grade", "score", "data_status", "data_source", "has_photo",
           "minerals_or_vitamins", "price_observations", "cheapest_shop", "cheapest_price_inr", "price_evidence",
           "report_link", "type_this_in_search", "search_link", "open_food_facts_link", "photo_link"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:3000")
    args = ap.parse_args()
    wb_ids = set()
    matches = OUT / "workbook_product_matches.csv"
    if matches.exists():
        wb_ids = {int(r["product_id"]) for r in csv.DictReader(open(matches, encoding="utf-8")) if r["product_id"]}
    rows = []
    with session_scope() as s:
        per_cat: dict[str, int] = {}
        for row, res in repo.latest_analyses(s):
            if repo.is_synthetic(row):
                continue
            ev = row.field_evidence or {}
            image = (ev.get("image_url") or {}).get("value")
            micro = ev.get("micronutrients") or {}
            pick = row.id in wb_ids or bool(row.prices)
            if not pick and image and res.overall_score is not None and res.status != "insufficient_data":
                cat = row.category or "other"
                if per_cat.get(cat, 0) < 8:
                    per_cat[cat] = per_cat.get(cat, 0) + 1
                    pick = True
            if not pick:
                continue
            prices = catalog.price_summary(s, row.id) if row.prices else None
            cheapest = (prices or {}).get("retailers", [{}])[0] if (prices or {}).get("retailers") else {}
            src = row.sources[-1] if row.sources else None
            name = row.name if not row.brand or (row.name or "").lower().startswith(row.brand.lower()) else f"{row.brand} {row.name}"
            off = row.external_product_id.split(":", 1)[1] if row.external_product_id.startswith("off:") else None
            rows.append({
                "product": row.name, "brand": row.brand, "category": (row.category or "other").replace("_", " "),
                "grade": res.grade or "", "score": res.overall_score if res.overall_score is not None else "",
                "data_status": res.status.replace("_", " "),
                "data_source": {"open_food_facts": "Open Food Facts", "manual": "invoice / web-sourced label",
                                "url": "product page", "photo": "pack photo", "saved_page": "saved page"}.get(
                    src.source_type if src else "", src.source_type if src else ""),
                "has_photo": "yes" if image else "no", "minerals_or_vitamins": len(micro),
                "price_observations": len(row.prices), "cheapest_shop": cheapest.get("retailer_label", ""),
                "cheapest_price_inr": cheapest.get("latest_price_inr", ""), "price_evidence": cheapest.get("evidence", ""),
                "report_link": f"{args.base}/products/{row.id}", "type_this_in_search": name,
                "search_link": f"{args.base}/analyze?q={quote(name or '')}#search",
                "open_food_facts_link": f"https://world.openfoodfacts.org/product/{off}" if off else "",
                "photo_link": image or "",
            })
    rows.sort(key=lambda r: (r["price_observations"] == 0, r["category"], r["product"] or ""))
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "sample_products.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
        wb = Workbook()
        ws = wb.active
        ws.title = "Products to try"
        ws.append(COLUMNS)
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in rows:
            ws.append([r[c] for c in COLUMNS])
            for col in ("report_link", "search_link", "open_food_facts_link", "photo_link"):
                cell = ws.cell(row=ws.max_row, column=COLUMNS.index(col) + 1)
                if cell.value:
                    cell.hyperlink = cell.value
                    cell.style = "Hyperlink"
        ws.freeze_panes = "A2"
        for i, width in enumerate([34, 18, 18, 7, 7, 14, 24, 9, 10, 10, 18, 10, 12, 36, 34, 40, 46, 50], 1):
            ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = width
        notes = wb.create_sheet("How to read this")
        for line in [
            "Grades and scores come from the app's explainable, rule-based scoring (methodology v0.1.0, prototype).",
            "Not a medical assessment. Missing values are unknown, never zero.",
            "data_source: Open Food Facts = crowdsourced (ODbL); invoice / web-sourced label = name and prices from "
            "Zepto invoices, label data found by web search and marked unverified.",
            "price_evidence: invoice = paid on a Zepto invoice; hand = typed in; unverified = from a research workbook.",
            "Photos are Open Food Facts images (CC BY-SA), linked, not copied.",
            "Links work while the app is running on this computer (./run.sh api and ./run.sh web).",
        ]:
            notes.append([line])
        notes.column_dimensions["A"].width = 120
        wb.save(OUT / "sample_products.xlsx")
    except ImportError:
        pass
    print(f"{len(rows)} products -> {OUT / 'sample_products.xlsx'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
