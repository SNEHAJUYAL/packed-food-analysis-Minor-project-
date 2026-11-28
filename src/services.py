"""Use cases behind the API: analyse a URL into the database, read stored analyses, compare.

Order for a URL (spec, extraction workflow): validate URL and destination -> fetch with
limits -> JSON-LD -> HTML -> optional LLM fallback (grounded, schema-checked) ->
normalise -> match against stored Open Food Facts records -> record source, method
and time per field -> flag missing and conflicting data -> partial result if needed.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.config import scoring_config
from acquisition.product_url import authorize_product_url
from acquisition.registry import DEFAULT_SOURCE_REGISTRY, SourceRegistry
from database import repository as repo
from database.models import ProductRow, ProductSource
from extract.fetch import FetchError, fetch, public_source_fetch_error, validate_url
from extract.html_parser import extract_html
from extract.jsonld import extract_jsonld
from extract import label_image, label_ocr, llm_fallback
from normalise.build import build_product
from normalise.match_class import CLASSES as MATCH_CLASSES, MatchParty, classify_match
from extract.url_clean import canonicalize_url
from pipeline import analyse_product

log = logging.getLogger("fdi.services")
OFF_MATCH_CUTOFF = 85
# Central source policy for every server-side product URL acquisition path.
# Tests may replace this with an explicit synthetic registration.
URL_SOURCE_REGISTRY: SourceRegistry = DEFAULT_SOURCE_REGISTRY


def _filled(ex: Optional[dict]) -> list[str]:
    if not ex:
        return []
    keys = [k for k in ("name", "brand", "price", "pack_size_text", "ingredients_text", "image_url") if ex.get(k)]
    if ex.get("nutrition"):
        keys.append(f"nutrition ({len(ex['nutrition'])} values)")
    if ex.get("claims_text"):
        keys.append("claims text")
    return keys


def run_extraction(html: str, url: str, *, allow_llm: bool = True) -> tuple[list[dict], list[dict], str]:
    """Run the extractors in order. Returns (extractions, log, method summary)."""
    steps, found = [], []
    for name, fn in (("json-ld", extract_jsonld), ("html", extract_html)):
        ex = fn(html, url)
        fields = _filled(ex)
        steps.append({"step": name, "outcome": "ok" if fields else "nothing found",
                      "detail": ", ".join(fields) if fields else "no usable fields"})
        if fields:
            found.append(ex)
    if any(f.get("nutrition") or f.get("ingredients_text") for f in found):
        steps.append({"step": "llm-fallback", "outcome": "skipped",
                      "detail": "structured data or a nutrition table was found"})
    elif not allow_llm:
        steps.append({"step": "llm-fallback", "outcome": "skipped",
                      "detail": "disabled for user-supplied saved pages; the file is parsed locally"})
    elif not llm_fallback.available():
        steps.append({"step": "llm-fallback", "outcome": "skipped",
                      "detail": "no ANTHROPIC_API_KEY set; deterministic extractors only"})
    else:
        try:
            ex = llm_fallback.extract_llm(html, url)
        except Exception as e:  # the fallback is optional; never fail the request because of it
            ex = None
            steps.append({"step": "llm-fallback", "outcome": "failed", "detail": type(e).__name__})
        else:
            fields = _filled(ex)
            steps.append({"step": "llm-fallback", "outcome": "ok" if fields else "nothing found",
                          "detail": (", ".join(fields) + "; every value checked against the page text")
                          if fields else "no grounded values"})
            if fields:
                found.append(ex)
    method = "+".join(f["source"] for f in found) or "none"
    return found, steps, method


def match_open_food_facts(s: Session, product: Product, category: Optional[str] = None, *,
                          barcode: Optional[str] = None,
                          source_types: Optional[tuple[str, ...]] = ("open_food_facts",)) -> Optional[dict]:
    """Best stored Open Food Facts record for the candidate, with an identity class (reference only).

    Returns the best match classified as exact / probable / different_variant / alternative (never
    ``unresolved``). An exact match needs a shared barcode; a name+brand score alone is at most probable.
    The match is a cross-check and is never merged into the product (Open Food Facts is reference data).
    """
    name = product.name.value
    if not name:
        return None
    cat = category if category is not None else product.category.value
    # ``source_types`` widens the search beyond Open Food Facts (the browser extension also matches stored
    # retailer and manual rows); ``barcode`` lets a user-supplied GTIN settle identity as ``exact``.
    q = select(ProductRow).join(ProductSource)
    if source_types:
        q = q.where(ProductSource.source_type.in_(source_types))
    if cat:
        q = q.where(ProductRow.category == cat)
    candidate = MatchParty(name=name, brand=product.brand.value, variant=product.variant.value,
                           category=product.category.value, barcode=barcode,
                           pack_size=product.pack_size.value, pack_unit=product.pack_unit.value)
    best = None
    for row in s.scalars(q).unique():
        stored = MatchParty(name=row.name, brand=row.brand, variant=row.variant, category=row.category,
                            barcode=row.barcode,
                            pack_size=float(row.pack_size) if row.pack_size is not None else None,
                            pack_unit=row.pack_unit)
        res = classify_match(candidate, stored)
        if res.classification == "unresolved":
            continue
        accept = res.classification == "exact" or res.name_similarity >= OFF_MATCH_CUTOFF
        rank = (MATCH_CLASSES.index(res.classification), -res.name_similarity)
        if accept and (best is None or rank < best["_rank"]):
            best = {"product_id": row.id, "barcode": row.barcode, "name": row.name, "brand": row.brand,
                    "score": round(res.name_similarity, 1), "classification": res.classification,
                    "confidence": res.confidence, "reason": res.reason, "pack_match": res.pack_match,
                    "_rank": rank}
    if best is not None:
        best.pop("_rank", None)
    return best


def _off_match_step(match: Optional[dict]) -> dict:
    """One consistent extraction-log step for the Open Food Facts cross-check."""
    if not match:
        return {"step": "open-food-facts-match", "outcome": "no match",
                "detail": "no stored Open Food Facts record above the similarity cutoff"}
    return {"step": "open-food-facts-match", "outcome": match["classification"],
            "detail": (f"{match['classification']} match ({match['confidence']} confidence) with stored record "
                       f"#{match['product_id']} ({match['brand']} {match['name']}), name similarity "
                       f"{match['score']}. {match['reason']} Reference only, values not merged.")}


def analyse_row(s: Session, row: ProductRow) -> dict:
    """Score a stored product against the stored products of its category and keep the result."""
    product = repo.to_product(row)
    peers = repo.peer_unit_prices(s, row.category, row.nutrition_basis, exclude_id=row.id)
    report = analyse_product(product, peers)
    repo.save_analysis(s, row, report)
    return report


def payload(row: ProductRow, report: dict, off_match: Optional[dict] = None) -> dict:
    src = repo.source_info(row)
    log_steps = row.sources[-1].extraction_log if row.sources else []
    extra = extras(row)
    if off_match:
        extra = {**extra, "off_match": {k: v for k, v in off_match.items()
                                        if k in ("product_id", "classification", "confidence", "reason", "score")}}
    return {"product_id": row.id, "status": report["status"], "is_synthetic": repo.is_synthetic(row),
            "source": src, "missing_fields": report["missing_fields"], "conflicts": report["product"]["conflicts"],
            "extraction_log": log_steps, "methodology_version": report["methodology_version"], "report": report,
            "extras": extra}


def extras(row: ProductRow) -> dict:
    """Stored facts that are shown but not scored: minerals and vitamins, image reference, OFF Nutri-Score."""
    ev = row.field_evidence or {}
    return {"micronutrients": ev.get("micronutrients") or {},
            "image_url": (ev.get("image_url") or {}).get("value"),
            "image_local": (ev.get("image_local") or {}).get("value"),
            "image_source": (ev.get("image_local") or ev.get("image_url") or {}).get("source"),
            "off_nutriscore_grade": (ev.get("off_nutriscore_grade") or {}).get("value"),
            "price_observation_count": len(row.prices)}


def analyze_url(s: Session, url: str, category: Optional[str] = None, refresh: bool = False) -> dict:
    # Registered sources (e.g. Open Food Facts) follow their registry policy and keep
    # redirects on their own hosts. Any other public page is analysed as a single
    # user-submitted page, fetched only on the user's request: SSRF checks, robots.txt,
    # timeout, size limit and per-host pacing still apply (docs/data_sources.md).
    # Bulk crawling of unregistered sites is not done anywhere.
    # An Open Food Facts product page: read the product through the Open Food Facts API instead of parsing
    # its HTML, which gives the full nutrition table, ingredients and minerals.
    submitted = url
    url = canonicalize_url(url)
    off = re.match(r"^https?://(?:[a-z]{2,3}\.|world\.)openfoodfacts\.org/product/(\d{4,14})(?:[/?#]|$)", url.strip(), re.I)
    if off:
        import catalog
        try:
            return catalog.import_off(s, off.group(1))
        except catalog.CatalogError as exc:
            raise FetchError(exc.code, exc.message, exc.status) from exc
    registration, decision, _ = authorize_product_url(url, URL_SOURCE_REGISTRY)
    if registration is not None and (decision is None or not decision.allowed):
        message = ("This source is not currently supported for automated product extraction. You can upload a saved "
                   "product page or packaging screenshots instead.")
        raise FetchError("unsupported_source", message, 403)
    allowed_hosts = registration.allowed_domains if registration is not None else None

    try:
        validate_url(url)
        html = fetch(url, use_cache=not refresh, allowed_hosts=allowed_hosts)
    except FetchError as exc:
        code, message, status = public_source_fetch_error(exc)
        raise FetchError(code, message, status) from exc
    steps = []
    if url != submitted.strip():
        steps.append({"step": "canonicalize-url", "outcome": "ok",
                      "detail": "removed tracking parameters and normalised the address before fetching"})
    steps.append({"step": "fetch", "outcome": "ok", "detail": "SSRF checks, robots.txt and size limit passed"})
    found, ex_steps, method = run_extraction(html, url)
    steps += ex_steps
    if not any(ex.get(key) for ex in found for key in
               ("name", "ingredients_text", "nutrition", "pack_size_text")):
        raise FetchError("product_extraction_failed",
                         "The page was retrieved, but the required product information could not be extracted. "
                         "Upload packaging images or enter the product details manually.", 422)
    product = build_product(found, url=url, category_override=category)
    match = match_open_food_facts(s, product)
    steps.append(_off_match_step(match))
    if product.conflicts:
        steps.append({"step": "conflicts", "outcome": "flagged", "detail": "; ".join(product.conflicts)})
    row = repo.save_product(s, product, source_type="url", extraction_method=method, extraction_log=steps)
    report = analyse_row(s, row)
    log.info("analysed url=%s product_id=%s status=%s method=%s", url, row.id, report["status"], method)
    return payload(row, report, off_match=match)


class UploadError(ValueError):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


HTML_TYPES = {"text/html", "application/xhtml+xml"}
MAX_PAGE_BYTES = 5 * 1024 * 1024
_CANONICAL_RES = (re.compile(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)', re.I),
                  re.compile(r'<link[^>]+href=["\']([^"\']+)["\'][^>]*rel=["\']canonical', re.I),
                  re.compile(r'<meta[^>]+property=["\']og:url["\'][^>]*content=["\']([^"\']+)', re.I))


def page_url_in(html: str) -> Optional[str]:
    """The page's own address from a saved copy (canonical link or og:url), if it states one."""
    for rx in _CANONICAL_RES:
        m = rx.search(html)
        if m and m.group(1).strip().lower().startswith(("https://", "http://")):
            return m.group(1).strip()
    return None


def _clean_site(site: Optional[str]) -> Optional[str]:
    if not site:
        return None
    site = site.strip().lower()
    return repo.site_of(site if "://" in site else f"https://{site}")


def upload_kind(filename: str, content_type: Optional[str]) -> Optional[str]:
    ct = (content_type or "").split(";")[0].strip().lower()
    name = (filename or "").lower()
    if ct in label_image.MEDIA_TYPES:
        return "image"
    if ct in HTML_TYPES or name.endswith((".html", ".htm")):
        return "html"
    by_ext = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
              ".gif": "image/gif"}
    return "image" if any(name.endswith(e) for e in by_ext) else None


def image_media_type(filename: str, content_type: Optional[str]) -> str:
    ct = (content_type or "").split(";")[0].strip().lower()
    if ct in label_image.MEDIA_TYPES:
        return ct
    name = (filename or "").lower()
    return "image/png" if name.endswith(".png") else "image/webp" if name.endswith(".webp") \
        else "image/gif" if name.endswith(".gif") else "image/jpeg"


_NUTRIENT_INPUT_NAMES = {
    "energy": "energy", "protein": "protein", "carbohydrate": "carbohydrate",
    "total carbohydrates": "carbohydrate", "total sugars": "total_sugars",
    "sugars": "total_sugars", "added sugars": "added_sugars", "total fat": "total_fat",
    "fat": "total_fat", "saturated fat": "saturated_fat", "trans fat": "trans_fat",
    "fibre": "fibre", "fiber": "fibre", "sodium": "sodium",
}


def _manual_correction_extraction(corrections: dict) -> dict:
    extraction = {"source": "user-correction"}
    for key in ("name", "brand", "variant", "pack_size_text", "ingredients_text"):
        value = corrections.get(key)
        if value is not None and str(value).strip():
            extraction[key] = str(value).strip()
    basis = corrections.get("nutrition_basis_text")
    if basis in {"per_100g", "per_100ml"}:
        extraction["nutrition_basis_text"] = "per 100 g" if basis == "per_100g" else "per 100 ml"
    elif basis:
        extraction["nutrition_basis_text"] = str(basis).strip()
    nutrition: dict[str, str] = {}
    for line in str(corrections.get("nutrition_text") or "").splitlines():
        match = re.match(r"\s*([^:=]+)\s*[:=]\s*(.+?)\s*$", line)
        if not match:
            continue
        nutrient = _NUTRIENT_INPUT_NAMES.get(match.group(1).strip().lower())
        if nutrient:
            nutrition[nutrient] = match.group(2).strip()
    if nutrition:
        extraction["nutrition"] = nutrition
    return extraction


def analyze_upload(s: Session, data: bytes, filename: str, content_type: Optional[str],
                   page_url: Optional[str] = None, site: Optional[str] = None,
                   category: Optional[str] = None, client=None, name: Optional[str] = None,
                   corrections: Optional[dict] = None) -> dict:
    """Analyse a pack photo, an app screenshot, or a product page saved from the browser.

    Nothing is fetched: a saved page is read as it was saved, a photo is read by the vision model.
    page_url (optional) records where the page or listing was; site says which shop it is from,
    so alternatives can be drawn from the same shop.
    """
    if not data:
        raise UploadError(422, "empty_file", "The uploaded file is empty.")
    if page_url and not page_url.strip().lower().startswith(("https://", "http://")):
        raise UploadError(422, "validation_error", "page_url must start with http:// or https://")
    page_url = page_url.strip() if page_url else None
    kind = upload_kind(filename, content_type)
    digest = hashlib.sha256(data).hexdigest()[:32]

    if kind == "image":
        media_type = image_media_type(filename, content_type)
        if len(data) > label_image.MAX_IMAGE_BYTES:
            raise UploadError(413, "too_large", "Images must be 8 MB or smaller.")
        use_claude = client is not None or label_image.available_for_images()
        if not use_claude and not label_ocr.available():
            if os.environ.get("VERCEL"):  # the hosted API has no Tesseract program (see api/requirements.txt)
                raise UploadError(503, "photo_reader_missing",
                                  "Photo reading is not available on the hosted site. Upload a page saved from "
                                  "the browser, or enter the product details manually.")
            raise UploadError(503, "photo_reader_missing",
                              "Reading photos needs the free Tesseract OCR program (on a Mac: brew install "
                              "tesseract, then restart the API), or an Anthropic API key in .env. "
                              "Saved product pages work without either.")
        steps = [{"step": "upload", "outcome": "ok", "detail": f"image ({media_type}, {len(data) // 1024} KB)"}]
        try:
            if use_claude:
                ex = label_image.extract_image(data, media_type, client=client)
                transcript, method, step = (ex or {}).get("description"), "label-photo", "label-photo"
                note = "every value checked against the model's transcript of the image (next step)"
            else:
                ex, transcript = label_ocr.extract_ocr(data)
                method = step = "label-ocr"
                note = "read with offline OCR (Tesseract); OCR can misread curved or shiny packs"
        except ValueError as e:
            raise UploadError(422, "validation_error", str(e))
        except Exception as e:  # unreadable image file
            raise UploadError(422, "unreadable_image", f"The image could not be read ({type(e).__name__}).")
        fields = _filled(ex)
        steps.append({"step": step, "outcome": "ok" if fields else "nothing found",
                      "detail": (", ".join(fields) + f"; {note}, so compare the text with the pack")
                      if fields else "no label values could be read; try a sharper, flatter photo of the "
                                     "ingredients and nutrition panel"})
        if transcript:
            steps.append({"step": "transcript", "outcome": "ok", "detail": transcript[:2000]})
        if ex and ex.get("unreadable"):
            steps.append({"step": "unreadable", "outcome": "flagged",
                          "detail": "could not be read with confidence: " + ", ".join(ex["unreadable"][:10])})
        found, source_type, external_id = ([ex] if fields else []), "photo", f"photo:{digest}"
    elif kind == "html":
        if len(data) > MAX_PAGE_BYTES:
            raise UploadError(413, "too_large", "Saved pages must be 5 MB or smaller.")
        html = data.decode("utf-8", errors="replace")
        stated = page_url_in(html)
        page_url = page_url or stated
        steps = [{"step": "upload", "outcome": "ok",
                  "detail": f"saved page ({len(data) // 1024} KB), read as saved; nothing fetched"
                            + (f"; page address from the file: {stated}" if stated and page_url == stated else "")}]
        found, ex_steps, method = run_extraction(html, page_url or "", allow_llm=False)
        steps += ex_steps
        source_type = "saved_page"
        external_id = repo.external_id_for_url(page_url) if page_url else f"page:{digest}"
    else:
        raise UploadError(415, "unsupported_type",
                          "Upload a photo or screenshot (JPEG, PNG, WebP, GIF) or a saved web page (.html).")

    correction = {key: value for key, value in (corrections or {}).items()
                  if value is not None and str(value).strip()}
    if name and name.strip():
        correction["name"] = name.strip()[:200]
    if correction:
        corrected = _manual_correction_extraction(correction)
        found = [corrected] + found  # explicit user corrections take precedence over OCR/page values
        steps.append({"step": "manual-correction", "outcome": "ok",
                      "detail": "user-supplied corrections take precedence; original upload/OCR transcript is retained"})
    product = build_product(found, url=canonicalize_url(page_url) if page_url else None, category_override=category)
    match = match_open_food_facts(s, product)
    steps.append(_off_match_step(match))
    if product.conflicts:
        steps.append({"step": "conflicts", "outcome": "flagged", "detail": "; ".join(product.conflicts)})
    row = repo.save_product(s, product, source_type=source_type, external_id=external_id,
                            extraction_method=method, extraction_log=steps,
                            site=_clean_site(site) or repo.site_of(page_url))
    report = analyse_row(s, row)
    log.info("analysed upload kind=%s product_id=%s status=%s method=%s", kind, row.id, report["status"], method)
    return payload(row, report, off_match=match)


def analyze_manual(s: Session, values: dict) -> dict:
    """Save and analyse details explicitly entered by the user, retaining manual provenance."""
    extraction = {"source": "manual-entry", "name": values["name"].strip()}
    for key in ("brand", "variant", "ingredients_text"):
        value = values.get(key)
        if value is not None and str(value).strip():
            extraction[key] = str(value).strip()
    if values.get("pack_size") is not None and values.get("pack_unit"):
        extraction["pack_size_text"] = f"{values['pack_size']} {values['pack_unit']}"
    if values.get("nutrition_basis"):
        extraction["nutrition_basis_text"] = ("per 100 g" if values["nutrition_basis"] == "per_100g"
                                               else "per 100 ml")
    if values.get("nutrition"):
        extraction["nutrition"] = {key: str(value) for key, value in values["nutrition"].items()
                                   if value not in (None, "")}
    if values.get("price_inr") is not None:
        extraction["price"] = f"INR {values['price_inr']}"

    product = build_product([extraction], category_override=values.get("category"))
    product.warnings.append("User-entered information; not independently verified against package evidence.")
    identity_payload = {key: values.get(key) for key in
                        ("name", "brand", "category", "variant", "pack_size", "pack_unit",
                         "ingredients_text", "nutrition_basis", "nutrition", "price_inr")}
    digest = hashlib.sha256(json.dumps(identity_payload, sort_keys=True, ensure_ascii=False,
                                       separators=(",", ":"), default=str).encode()).hexdigest()[:32]
    external_id = f"manual:{digest}"
    steps = [{"step": "manual-entry", "outcome": "ok",
              "detail": "product details supplied by the user; values are unverified"}]
    match = match_open_food_facts(s, product)
    steps.append(_off_match_step(match))
    row = repo.save_product(s, product, source_type="manual", external_id=external_id,
                            extraction_method="manual-entry", extraction_log=steps)
    report = analyse_row(s, row)
    return payload(row, report, off_match=match)


def get_analysis(s: Session, product_id: int) -> Optional[dict]:
    row = repo.get_row(s, product_id)
    if row is None:
        return None
    res = repo.latest_analysis(s, product_id)
    report = res.report if res is not None else analyse_row(s, row)
    return payload(row, report)


def summary(row: ProductRow, res) -> dict:
    return {"product_id": row.id, "name": row.name, "brand": row.brand, "category": row.category,
            "pack_size": row.pack_size, "pack_unit": row.pack_unit, "price_per_100": res.price_per_100,
            "overall": res.overall_score, "grade": res.grade, "status": res.status,
            "source_type": row.sources[-1].source_type if row.sources else "manual",
            "is_synthetic": repo.is_synthetic(row),
            "source_url": row.sources[-1].source_url if row.sources else None,
            "collected_at": repo._iso(row.sources[-1].collected_at) if row.sources else None}


def list_products(s: Session, category: Optional[str] = None, q: Optional[str] = None, limit: int = 50) -> dict:
    rows = repo.latest_analyses(s, category)
    if q:
        ql = q.lower()
        rows = [(r, a) for r, a in rows if ql in f"{r.brand or ''} {r.name or ''}".lower()]
    return {"products": [summary(r, a) for r, a in rows[:limit]], "total": len(rows)}


def rescore_all(s: Session) -> int:
    """Recompute every stored analysis (after ingestion, or after a methodology change)."""
    n = 0
    for row in s.scalars(select(ProductRow).order_by(ProductRow.id)):
        analyse_row(s, row)
        n += 1
    return n


def methodology_version() -> str:
    return scoring_config()["methodology_version"]
