"""List products that have everything to present: grade, ingredients, nutrition, photo, prices, alternatives.

    PYTHONPATH=src python scripts/list_complete_products.py [--base http://localhost:3000]

Writes data/samples/complete_products.csv and prints a short table. Checks come from the stored data and the
same API logic the app uses, so a product listed here shows every section filled in.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import catalog  # noqa: E402
from database import repository as repo  # noqa: E402
from database.session import session_scope  # noqa: E402
from recommend.alternatives import alternatives  # noqa: E402

OUT = ROOT / "data" / "samples" / "complete_products.csv"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:3000")
    args = ap.parse_args()
    rows = []
    with session_scope() as s:
        for row, res in repo.latest_analyses(s):
            if repo.is_synthetic(row) or res.overall_score is None or not row.prices:
                continue
            rep = res.report
            ev = row.field_evidence or {}
            photo = (ev.get("image_local") or {}).get("value") or (ev.get("image_url") or {}).get("value")
            nutrients = sum(1 for v in rep["dimensions"]["nutrition"]["facts"].values() if v.get("value") is not None)
            ingredients = len((rep.get("ingredients_normalised") or {}).get("items") or [])
            alts = alternatives(s, row.id, "nutrition", 3, store=False, scope="all") or {}
            prices = catalog.price_summary(s, row.id) or {}
            shops = [r for r in prices.get("retailers") or []]
            ok = photo and nutrients >= 6 and ingredients >= 1 and alts.get("alternatives") and shops
            name = row.name if not row.brand or (row.name or "").lower().startswith(row.brand.lower()) else f"{row.brand} {row.name}"
            rows.append({
                "product": name, "grade": res.grade, "score": res.overall_score, "nutrients_known": nutrients,
                "ingredients": ingredients, "minerals_vitamins": len(ev.get("micronutrients") or {}),
                "photo": "yes" if photo else "no", "shops_with_prices": len(shops),
                "price_history_points": len(prices.get("observations") or []),
                "cheapest": f"{prices.get('cheapest')} ₹{shops[0]['latest_price_inr']:g}" if shops else "",
                "healthier_alternative": (alts.get("alternatives") or [{}])[0].get("name") or "",
                "complete": "yes" if ok else "no",
                "report_link": f"{args.base}/products/{row.id}",
                "search_text": name,
            })
    rows.sort(key=lambda r: (r["complete"] != "yes", -r["shops_with_prices"], r["product"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r["complete"], "|", r["product"], "|", r["grade"], r["score"], "| nut", r["nutrients_known"], "ingr",
              r["ingredients"], "photo", r["photo"], "shops", r["shops_with_prices"], "|", r["report_link"])
    print(f"{sum(r['complete'] == 'yes' for r in rows)} complete of {len(rows)} priced products -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
