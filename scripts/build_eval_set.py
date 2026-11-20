"""Build the one consolidated evaluation dataset: data/eval/fdi_eval_v1.jsonl.

    PYTHONPATH=src .venv/bin/python scripts/build_eval_set.py --off-export path/to/off_india.jsonl

Run once; the measurement script (src/evaluation/fdi_eval.py) then reads only the frozen file and the
local cache, so results repeat exactly. Every record says where its input and its ground truth came from.
Free sources only: the Open Food Facts CSV export (AWS Open Data), the Open Food Facts product API
(images and typed label values), and the 12 shop pages whose labels were hand-copied on 16 Nov 2026
(data/prices/web_sourced_labels.csv).

Three tasks, one file:
  nutriscore   OFF India product in the five categories with a Nutri-Score grade. Input: the OFF record.
               Reference: OFF's Nutri-Score grade (a reference scheme, not health truth).
  label_photo  A real pack photo of the nutrition panel (and the ingredients photo when OFF has one).
               Truth: the per-100 g values and ingredient text OFF volunteers typed from the same pack.
  shop_page    A real Indian shop product page. Input: the page HTML saved at build time.
               Truth: the label values hand-copied from that page into web_sourced_labels.csv.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
import time
from datetime import date
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from database.ingest import category_for, read_jsonl  # noqa: E402

OUT_DIR = ROOT / "data" / "eval"
OUT = OUT_DIR / "fdi_eval_v1.jsonl"
CACHE = OUT_DIR / "cache"          # images and page snapshots (git-ignored; rebuilt by this script)
UA = "FDI-evaluation/1.0 (student minor project; Open Food Facts read-only)"
OFF_API = "https://world.openfoodfacts.org/api/v2/product/{code}?fields=" \
          "code,product_name,brands,quantity,nutrition_data_per,nutriments,ingredients_text," \
          "ingredients_text_en,selected_images,images,lang"
TODAY = date.today().isoformat()
PHOTOS_PER_CATEGORY = 12
# OFF key -> (our field, factor to our unit)
TRUTH_KEYS = {"energy-kcal_100g": ("energy", 1), "proteins_100g": ("protein", 1),
              "carbohydrates_100g": ("carbohydrate", 1), "sugars_100g": ("total_sugars", 1),
              "fat_100g": ("total_fat", 1), "saturated-fat_100g": ("saturated_fat", 1),
              "fiber_100g": ("fibre", 1), "sodium_100g": ("sodium", 1000)}
SHOP_NUTRIENTS = {"energy": "energy", "protein": "protein", "carbohydrate": "carbohydrate",
                  "total_sugars": "total_sugars", "added_sugars": "added_sugars", "total_fat": "total_fat",
                  "saturated_fat": "saturated_fat", "trans_fat": "trans_fat", "fibre": "fibre", "sodium": "sodium"}


def _num(text) -> float | None:
    import re
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(text or ""))
    return float(m.group(0).replace(",", ".")) if m else None


def nutriscore_records(path: Path) -> list[dict]:
    out = []
    for rec in read_jsonl(path):
        g = (rec.get("nutriscore_grade") or "").lower()
        cat = category_for(rec.get("categories_tags") or [])
        if g not in "abcde" or len(g) != 1 or not cat:
            continue
        out.append({"id": f"ns-{rec['code']}", "task": "nutriscore", "category": cat,
                    "source": "Open Food Facts CSV export (AWS Open Data, ODbL)",
                    "source_url": f"https://world.openfoodfacts.org/product/{rec['code']}",
                    "retrieved_on": TODAY, "input": {"off_record": rec},
                    "truth": {"nutriscore_grade": g},
                    "truth_source": "Nutri-Score grade computed by Open Food Facts from the same nutrient values"})
    return out


def _image_url(code: str, imgid: str, rev: str | None, key: str) -> str:
    folder = code if len(code) <= 8 else f"{code[0:3]}/{code[3:6]}/{code[6:9]}/{code[9:]}"
    return f"https://images.openfoodfacts.org/images/products/{folder}/{key}.{rev}.full.jpg"


def _selected(prod: dict, kind: str) -> tuple[str | None, str | None]:
    """Full-size URL of the selected nutrition/ingredients image, preferring English."""
    images = prod.get("images") or {}
    keys = [f"{kind}_en", f"{kind}_{prod.get('lang') or 'en'}"] + sorted(k for k in images if k.startswith(kind + "_"))
    for key in keys:
        meta = images.get(key)
        if isinstance(meta, dict) and meta.get("rev"):
            return _image_url(prod["code"], meta.get("imgid"), meta["rev"], key), key
    return None, None


def photo_records(client: httpx.Client, pool: list[dict]) -> list[dict]:
    by_cat: dict[str, list[dict]] = {}
    for rec in pool:
        cat = category_for(rec.get("categories_tags") or [])
        nm = rec.get("nutriments") or {}
        if cat and all(k in nm for k in ("energy-kcal_100g", "proteins_100g", "carbohydrates_100g", "fat_100g")):
            by_cat.setdefault(cat, []).append(rec)
    rng = random.Random(20261118)
    out = []
    for cat, recs in sorted(by_cat.items()):
        rng.shuffle(recs)
        taken = 0
        for rec in recs:
            if taken >= PHOTOS_PER_CATEGORY:
                break
            time.sleep(0.7)  # OFF asks for at most 100 product reads a minute
            try:
                r = client.get(OFF_API.format(code=rec["code"]))
                prod = r.json().get("product") if r.status_code == 200 else None
            except Exception:
                prod = None
            if not prod or prod.get("nutrition_data_per") not in ("100g", None):
                continue
            nut_url, nut_key = _selected(prod, "nutrition")
            if not nut_url:
                continue
            nm = prod.get("nutriments") or {}
            truth = {f: round(float(nm[k]) * factor, 3) for k, (f, factor) in TRUTH_KEYS.items()
                     if nm.get(k) not in (None, "")}
            if len(truth) < 5:
                continue
            ing_url, ing_key = _selected(prod, "ingredients")
            img = _download(client, nut_url)
            if not img:
                continue
            if ing_url:
                _download(client, ing_url)
            out.append({"id": f"ph-{prod['code']}", "task": "label_photo", "category": cat,
                        "name": prod.get("product_name"), "brand": prod.get("brands"),
                        "source": "Open Food Facts product photos (CC BY-SA) and typed values (ODbL)",
                        "source_url": f"https://world.openfoodfacts.org/product/{prod['code']}",
                        "retrieved_on": TODAY,
                        "input": {"nutrition_image_url": nut_url, "nutrition_image_key": nut_key,
                                  "ingredients_image_url": ing_url, "ingredients_image_key": ing_key},
                        "truth": {"nutrition_per_100": truth,
                                  "ingredients_text": prod.get("ingredients_text_en") or prod.get("ingredients_text")},
                        "truth_source": "values typed by Open Food Facts volunteers from the same pack; crowd-entered, "
                                        "not checked by us"})
            taken += 1
        print(f"label_photo {cat}: {taken}", file=sys.stderr)
    return out


def _cache_name(url: str, ext: str) -> Path:
    return CACHE / (hashlib.sha256(url.encode()).hexdigest()[:24] + ext)


def _download(client: httpx.Client, url: str) -> bool:
    path = _cache_name(url, ".jpg")
    if path.exists():
        return True
    try:
        r = client.get(url)
    except Exception:
        return False
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
        return False
    path.write_bytes(r.content)
    return True


def shop_records() -> list[dict]:
    from extract.fetch import FetchError, fetch
    out = []
    for i, row in enumerate(csv.DictReader(open(ROOT / "data" / "prices" / "web_sourced_labels.csv", encoding="utf-8")), 1):
        url = row["source_url"]
        nut = json.loads(row["nutrition_json"] or "{}")
        truth = {SHOP_NUTRIENTS[k]: _num(v) for k, v in nut.items() if k in SHOP_NUTRIENTS and _num(v) is not None}
        status, snapshot = "ok", None
        t0 = time.perf_counter()
        try:
            html = fetch(url, use_cache=False)
            snapshot = _cache_name(url, ".html")
            snapshot.write_text(html, encoding="utf-8")
        except FetchError as exc:
            status = f"{type(exc).__name__}: {exc}"[:200]
        except Exception as exc:  # network errors
            status = f"{type(exc).__name__}: {exc}"[:200]
        out.append({"id": f"sp-{i:02d}", "task": "shop_page", "category": None,
                    "name": row["product_name"], "brand": row["brand"],
                    "source": row["source_name"], "source_url": url, "retrieved_on": TODAY,
                    "input": {"fetch_status": status, "fetch_ms": round(1000 * (time.perf_counter() - t0)),
                              "snapshot": snapshot.name if snapshot else None},
                    "truth": {"basis": row["basis"] or None, "nutrition_per_100": truth,
                              "ingredients_text": row["ingredients"] or None, "name": row["product_name"],
                              "brand": row["brand"]},
                    "truth_source": f"label hand-copied from this page on {row['looked_up_on']}"})
        print(f"shop_page {i}: {status[:60]}", file=sys.stderr)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--off-export", type=Path, required=True, help="OFF India JSONL from scripts/off_export_to_jsonl.py")
    ap.add_argument("--skip-photos", action="store_true")
    ap.add_argument("--skip-shops", action="store_true")
    a = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    # Photo candidates come from the committed 466-record subset, so the photo sample is the same on any machine.
    pool = read_jsonl(ROOT / "data" / "sample" / "off_india_subset.jsonl")
    records = nutriscore_records(a.off_export)
    print(f"nutriscore: {len(records)}", file=sys.stderr)
    with httpx.Client(headers={"User-Agent": UA}, timeout=30, follow_redirects=True) as client:
        if not a.skip_photos:
            records += photo_records(client, pool)
    if not a.skip_shops:
        records += shop_records()
    with open(OUT, "w", encoding="utf-8") as fh:
        for r in records:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(records)} records to {OUT.relative_to(ROOT)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
