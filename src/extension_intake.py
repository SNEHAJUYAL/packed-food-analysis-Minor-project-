"""Browser-extension intake: product fields a user saw on a page, reviewed and sent on purpose.

Nothing here fetches the retailer page. The extension runs in the user's own browser, only when they click
it, and sends only the fields they approved. This module applies the per-site policy, then reuses the
existing pipeline: ``canonicalize_url`` -> ``build_product`` -> ``classify_match`` (via
``services.match_open_food_facts``) -> ``catalog.add_price`` (source + time on the observation) ->
``services.analyse_row`` -> ``catalog.price_summary`` / ``alternatives``.

Site policy (config/extension_sites.json):

* ``auto_fill``  the extension may read visible product fields on click (open-data or permitted sites)
* ``user_entry`` the form opens with only the URL; the user types what they see (sites whose terms forbid
                 automated collection of listings or prices, and every site not reviewed yet)
* ``blocked``    the extension stops
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Optional
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

import catalog
import services
from core.config import CONFIG_DIR
from core.schema import NUTRIENTS
from database import repository as repo
from extract.url_clean import canonicalize_url
from normalise.build import build_product
from normalise.units import parse_pack_size
from recommend.alternatives import alternatives

MODES = ("auto_fill", "user_entry", "blocked")
EVIDENCE_KIND = "captured by browser extension"
# Stored sources a page observation may be matched to. Synthetic demo rows are left out: they cannot take
# real prices, and a real shelf price must never be attached to a made-up product.
MATCH_SOURCES = ("open_food_facts", "manual", "url", "photo", "saved_page")
CLOCK_SKEW = timedelta(minutes=5)


class IntakeError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


@lru_cache(maxsize=None)
def site_policy() -> dict:
    with open(CONFIG_DIR / "extension_sites.json", encoding="utf-8") as fh:
        data = json.load(fh)
    for site in data["sites"]:
        if site["mode"] not in MODES:
            raise ValueError(f"unknown extension mode {site['mode']!r} for {site['host']}")
    return {"policy_version": data["policy_version"], "default_mode": data["default_mode"],
            "default_reason": data["default_reason"],
            "sites": [{k: site.get(k) for k in ("host", "mode", "retailer", "reason", "terms_url")}
                      for site in data["sites"]]}


def host_of(url: str) -> Optional[str]:
    try:
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return None
    return host.removeprefix("www.") or None


def policy_for(host: Optional[str]) -> dict:
    """The policy entry for a host; subdomains follow their parent (in.openfoodfacts.org -> openfoodfacts.org)."""
    pol = site_policy()
    if host:
        for site in pol["sites"]:
            if host == site["host"] or host.endswith("." + site["host"]):
                return site
    return {"host": host, "mode": pol["default_mode"], "retailer": None, "reason": pol["default_reason"],
            "terms_url": None}


def _retailer_key(site: dict, host: Optional[str]) -> str:
    if site.get("retailer") in catalog.RETAILERS:
        return site["retailer"]
    return "other"


def _check_policy(site: dict, capture_mode: str, field_origin: dict[str, str]) -> None:
    if site["mode"] == "blocked":
        raise IntakeError(403, "site_not_permitted",
                          f"{site['host']} does not allow this. {site['reason']}")
    read_from_page = capture_mode == "auto_fill" or any(v == "page" for v in field_origin.values())
    if read_from_page and site["mode"] != "auto_fill":
        raise IntakeError(409, "policy_mismatch",
                          f"The extension may not read {site['host']} automatically; type the values you see. "
                          "Update the extension if this keeps happening.")


def _extraction(fields: dict) -> dict:
    ex: dict = {"source": "browser-extension (user-reviewed)"}
    for key in ("name", "brand", "variant", "ingredients_text", "pack_size_text", "image_url"):
        value = fields.get(key)
        if value is not None and str(value).strip():
            ex[key] = str(value).strip()
    if fields.get("price_inr") is not None:
        ex["price"] = f"INR {fields['price_inr']}"
    if fields.get("mrp_inr") is not None:
        ex["mrp"] = f"INR {fields['mrp_inr']}"
    nutrition = {k: str(v) for k, v in (fields.get("nutrition") or {}).items() if v not in (None, "")}
    if nutrition:
        ex["nutrition"] = nutrition
        ex["nutrition_basis_text"] = "per 100 ml" if fields.get("nutrition_basis") == "per_100ml" else "per 100 g"
    return ex


def _validate(fields: dict) -> None:
    if not (fields.get("name") or "").strip():
        raise IntakeError(422, "validation_error", "Enter the product name.")
    unknown = sorted(set(fields.get("nutrition") or {}) - set(NUTRIENTS))
    if unknown:
        raise IntakeError(422, "validation_error", "Unknown nutrition fields: " + ", ".join(unknown))
    if fields.get("nutrition") and not fields.get("nutrition_basis"):
        raise IntakeError(422, "validation_error", "Choose per 100 g or per 100 ml for the nutrition values.")
    size = (fields.get("pack_size_text") or "").strip()
    if size and not parse_pack_size(size):
        raise IntakeError(422, "validation_error", "Pack size not understood; write it like 200 g or 1 l.")
    if fields.get("price_inr") is not None and not size:
        raise IntakeError(422, "validation_error", "Enter the pack size the price is for (for example 200 g).")


def _observed_at(value: Optional[datetime], now: datetime) -> datetime:
    when = value or now
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    if when > now + CLOCK_SKEW:
        raise IntakeError(422, "validation_error", "The time the price was seen cannot be in the future.")
    return min(when, now)


def record_observation(s: Session, req: dict, web_base: Optional[str] = None) -> dict:
    """Validate a reviewed page observation, match it, store it with provenance, and build the panel."""
    if not req.get("user_confirmed"):
        raise IntakeError(422, "not_confirmed", "Review the fields and confirm before sending.")
    fields = req["fields"]
    page_url = canonicalize_url(req["page_url"])
    if not page_url.lower().startswith(("https://", "http://")):
        raise IntakeError(422, "validation_error", "The page address must be an http(s) URL.")
    host = host_of(page_url)
    site = policy_for(host)
    _check_policy(site, req["capture_mode"], req.get("field_origin") or {})
    _validate(fields)
    now = datetime.now(timezone.utc)
    observed_at = _observed_at(req.get("observed_at"), now)
    barcode = (fields.get("barcode") or "").strip() or None

    product = build_product([_extraction(fields)], url=page_url, category_override=fields.get("category"))
    product.warnings.append("Values seen on the page by the user and reviewed before sending; not verified "
                            "against the pack.")
    steps = [{"step": "browser-extension", "outcome": "ok",
              "detail": f"{req['capture_mode']} on {host}; fields reviewed and confirmed by the user; "
                        f"policy {req.get('policy_version') or 'unknown'}; extension "
                        f"{req.get('extension_version') or 'unknown'}"}]

    match = services.match_open_food_facts(s, product, barcode=barcode, source_types=MATCH_SOURCES)
    if barcode and not (match and match["classification"] == "exact"):
        # Not stored yet: look the barcode up in Open Food Facts (registered, rate-limited source).
        try:
            off = catalog.import_off(s, barcode)
        except catalog.CatalogError as exc:
            steps.append({"step": "open-food-facts-barcode", "outcome": "not found", "detail": exc.message})
        else:
            match = {"product_id": off["product_id"], "barcode": barcode, "classification": "exact",
                     "confidence": "certain", "reason": "Same barcode (GTIN): the same product and pack.",
                     "score": 100.0, "pack_match": None, "name": None, "brand": None}
            steps.append({"step": "open-food-facts-barcode", "outcome": "ok",
                          "detail": f"imported Open Food Facts record #{off['product_id']}"})
    steps.append(services._off_match_step(match))

    same_item = bool(match and (match["classification"] == "exact" or
                                (match["classification"] == "probable" and match["confidence"] == "high")))
    if same_item:
        row = repo.get_row(s, match["product_id"])
        created = False
    else:
        # The match (if any) is shown as a candidate but never merged: a new record keeps the page values.
        digest = hashlib.sha256(json.dumps({"url": page_url, "fields": fields}, sort_keys=True, default=str,
                                           ensure_ascii=False).encode()).hexdigest()[:32]
        price_less = product.model_copy(deep=True)
        price_less.price_inr = type(product.price_inr)()   # the observation below carries the price
        row = repo.save_product(s, price_less, source_type="manual", external_id=f"extension:{digest}",
                                barcode=barcode, extraction_method="browser-extension", extraction_log=steps,
                                site=host)
        created = True

    prices = None
    if fields.get("price_inr") is not None:
        prices = catalog.add_price(s, row.id, {
            "retailer": _retailer_key(site, host), "price_inr": float(fields["price_inr"]),
            "pack_size_text": fields.get("pack_size_text"), "observed_at": observed_at,
            "place": req.get("place"), "listing_url": page_url}, evidence_kind=EVIDENCE_KIND)
    else:
        services.analyse_row(s, row)
    s.refresh(row)
    res = repo.latest_analysis(s, row.id)
    report = res.report if res is not None else services.analyse_row(s, row)
    prices = prices or catalog.price_summary(s, row.id)
    alts = alternatives(s, row.id, "balanced", 3, store=False, scope="all") or {}

    value = report["dimensions"]["value"]
    return {
        "product_id": row.id,
        "created": created,
        "match": ({k: match.get(k) for k in ("product_id", "classification", "confidence", "reason", "score",
                                             "pack_match")} if match else None),
        "attached_to_match": same_item,
        "product": {"name": row.name, "brand": row.brand, "category": row.category,
                    "pack_size": row.pack_size, "pack_unit": row.pack_unit},
        "score": {"overall": report["overall"].get("score"), "grade": report["overall"].get("grade"),
                  "status": report["status"], "missing_fields": report["missing_fields"],
                  "notes": report["overall"].get("notes", [])},
        "unit_price": {"price_per_100": value.get("price_per_100"), "category_median": value.get("category_median"),
                       "basis": prices.get("basis") if prices else None},
        "prices": {"cheapest": prices.get("cheapest"), "spread": prices.get("spread"),
                   "observations": len(prices.get("observations") or []),
                   "retailers": prices.get("retailers")} if prices else None,
        "alternatives": [{k: a.get(k) for k in ("product_id", "name", "brand", "grade", "overall", "price_per_100",
                                                "rationale")} for a in alts.get("alternatives", [])],
        "provenance": {"source": f"{catalog.RETAILERS[_retailer_key(site, host)]}"
                                 f"{' (' + req['place'] + ')' if req.get('place') else ''}, {EVIDENCE_KIND}",
                       "source_url": page_url, "site_mode": site["mode"],
                       "observed_at": observed_at.isoformat(), "recorded_at": now.isoformat()},
        "web_url": f"{web_base.rstrip('/')}/products/{row.id}" if web_base else None,
        "disclaimer": "Consumer decision support, not a medical or clinical score.",
    }
