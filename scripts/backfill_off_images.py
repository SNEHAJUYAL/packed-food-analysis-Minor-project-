"""Add the Open Food Facts front-of-pack photo link to stored Open Food Facts products that lack one.

    PYTHONPATH=src python scripts/backfill_off_images.py

Only the image URL is stored (CC BY-SA, hosted by Open Food Facts); the image is not downloaded.
Products whose Open Food Facts page has no photo keep "image not available". Uses the free product API,
well under its 100 requests a minute.
"""
from __future__ import annotations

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


def main() -> int:
    client = httpx.Client(headers={"User-Agent": catalog.USER_AGENT}, timeout=20)
    found = missing = failed = 0
    with session_scope() as s:
        rows = [r for r in s.scalars(select(ProductRow).where(ProductRow.external_product_id.like("off:%")))
                if not ((r.field_evidence or {}).get("image_url") or {}).get("value")]
        print(f"{len(rows)} Open Food Facts products without an image link", flush=True)
        for i, row in enumerate(rows, 1):
            code = row.external_product_id.split(":", 1)[1]
            try:
                r = client.get(f"{catalog.OFF_BASE}/api/v2/product/{code}.json",
                               params={"fields": "image_front_url,image_url"})
                if r.status_code == 429:
                    time.sleep(30)
                    r = client.get(f"{catalog.OFF_BASE}/api/v2/product/{code}.json",
                                   params={"fields": "image_front_url,image_url"})
                p = (r.json() or {}).get("product") or {}
            except (httpx.HTTPError, ValueError):
                failed += 1
                continue
            url = p.get("image_front_url") or p.get("image_url")
            if url and str(url).startswith("https://"):
                ev = dict(row.field_evidence or {})
                ev["image_url"] = {"value": url, "label": "declared", "source": "open-food-facts",
                                   "note": "image reference only (CC BY-SA); not downloaded or checked"}
                row.field_evidence = ev
                found += 1
            else:
                missing += 1
            if i % 50 == 0:
                s.commit()
                print(f"  {i}/{len(rows)}: {found} found, {missing} without photo", flush=True)
            time.sleep(0.8)
        s.commit()
        from services import rescore_all
        rescore_all(s)  # the stored reports carry the image link too
    print({"images_added": found, "no_photo_on_off": missing, "failed": failed})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
