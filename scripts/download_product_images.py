"""Download product photos into the web app so they show offline: web/public/product-images/<id>.<ext>.

    PYTHONPATH=src python scripts/download_product_images.py [--only-priced]

Sources, in order:
1. The Open Food Facts front-of-pack photo already linked to the product (CC BY-SA, credit Open Food Facts).
2. data/samples/web_image_links.csv (product_id, image_url, source_page): photos found by web image search for
   products Open Food Facts has no photo for. These belong to the brand or shop that published them; they are
   kept for this local college demo only (the folder is git-ignored) and their source is recorded.

Each downloaded file is checked to be a real JPEG/PNG/WebP under 3 MB. The product keeps the original link
as the image's source.
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import httpx  # noqa: E402
from sqlalchemy import select  # noqa: E402

import catalog  # noqa: E402
from database.models import ProductRow  # noqa: E402
from database.session import session_scope  # noqa: E402

DEST = ROOT / "web" / "public" / "product-images"
EXTRA = ROOT / "data" / "samples" / "web_image_links.csv"
MAX_BYTES = 3 * 1024 * 1024
MAGIC = {b"\xff\xd8\xff": "jpg", b"\x89PNG": "png", b"RIFF": "webp"}


def kind(data: bytes) -> str | None:
    for sig, ext in MAGIC.items():
        if data.startswith(sig) and (ext != "webp" or data[8:12] == b"WEBP"):
            return ext
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only-priced", action="store_true")
    args = ap.parse_args()
    DEST.mkdir(parents=True, exist_ok=True)
    extra = {}
    if EXTRA.exists():
        extra = {int(r["product_id"]): r for r in csv.DictReader(open(EXTRA, encoding="utf-8")) if r.get("image_url")}
    client = httpx.Client(headers={"User-Agent": catalog.USER_AGENT}, timeout=20, follow_redirects=True)
    stats = {"downloaded": 0, "already": 0, "no_image": 0, "failed": 0}
    with session_scope() as s:
        for row in s.scalars(select(ProductRow).order_by(ProductRow.id)):
            if args.only_priced and not row.prices and row.id not in extra:
                continue
            ev = dict(row.field_evidence or {})
            if (ev.get("image_local") or {}).get("value"):
                stats["already"] += 1
                continue
            url, source, page = (ev.get("image_url") or {}).get("value"), "Open Food Facts (CC BY-SA)", None
            if not url and row.id in extra:
                url, source, page = extra[row.id]["image_url"], "web image search", extra[row.id].get("source_page")
            if not url:
                stats["no_image"] += 1
                continue
            try:
                r = client.get(url)
                data = r.content if r.status_code == 200 else b""
            except httpx.HTTPError:
                data = b""
            ext = kind(data[:16]) if data else None
            if not ext or len(data) > MAX_BYTES:
                stats["failed"] += 1
                continue
            name = f"{row.id}.{ext}"
            (DEST / name).write_bytes(data)
            ev["image_local"] = {"value": f"/product-images/{name}", "label": "declared", "source": source,
                                 "note": f"downloaded from {url}" + (f" (found on {page})" if page else "")}
            if not (ev.get("image_url") or {}).get("value"):
                ev["image_url"] = {"value": url, "label": "declared", "source": source,
                                   "note": "image reference; product association not verified"}
            row.field_evidence = ev
            stats["downloaded"] += 1
            if stats["downloaded"] % 25 == 0:
                s.commit()
                print(stats, flush=True)
            time.sleep(0.3)
        s.commit()
        from services import rescore_all
        rescore_all(s)
    print(stats)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
