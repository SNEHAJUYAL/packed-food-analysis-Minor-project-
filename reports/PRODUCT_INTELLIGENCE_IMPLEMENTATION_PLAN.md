# Product intelligence implementation plan

**Date:** 21 Nov 2026 · **Status:** plan only. Nothing here has been implemented; every step needs your go-ahead.
Inputs: the five research reports of 21 Nov 2026 and an inspection of `src/`, `api/`, `web/` in `/Users/snehajuyal/Downloads/minor project` (working tree has uncommitted QA fixes from 20 Nov; this plan does not touch them).

Evidence classes used: **[OBSERVED]** in this repo · **[FACT]** / **[REPO]** from the research reports · **[INFERENCE]** · **[ASSUMPTION]** · **[RECOMMEND]**.

## 1. Principles
1. **Extend, don't duplicate.** One URL pipeline (`acquisition/product_url.py` + `extract/fetch.py`), one matcher module (`normalise/matcher.py` grows into the identity resolver), one price model (`acquisition/models.PriceObservation` mirrored in the DB).
2. **Fail closed** on sources (registry), **fail safe** on network (SSRF), **fail honest** on data (no undated or inferred prices).
3. Every new value carries `FieldProvenance`.

## 2. Current architecture touchpoints [OBSERVED]

| Area | Files | Keep | Change |
|---|---|---|---|
| URL intake | `api/main.py:284` (`/api/product-candidates/from-url`), `:380` (`/api/analyze-url`); `services.analyze_url` | Endpoints and response models | Route both through one resolver |
| Validation | `product_url._parse_submitted_url`, `fetch.validate_url`, `validation.valid_http_url` | Rules | Merge into one `url_resolution.validate_submitted_url` |
| Authorization | `acquisition/registry.py` | Fail-closed design | Add `fetch_mode` (server_fetch / user_upload_only / api) and evidence dates; fix OFF rate limit (15/min product, 10/min search) |
| Fetch | `extract/fetch.py` | Per-hop checks, limits, cache, robots | DNS pinning transport; protego robots; downgrade block; canonical cache key |
| Metadata | `extract/jsonld.py`, `html_parser.py`, `llm_fallback.py`, OCR | All | Add `opengraph` syntax; read `ProductGroup`/`hasVariant` |
| Normalisation | `normalise/units.py`, `build.py`, `ingredients.py` | All | Add title normaliser (brand/base/variant/size) + brand alias table |
| Identity | `normalise/matcher.py`, `validation.valid_gtin`, `product_url._identity_conflicts` | GTIN check, RapidFuzz | Turn into tiered resolver with review queue |
| Prices | `database/models.PriceObservation`, `catalog.price_summary`, `catalog.add_price`, `database/prices.py` | Unit price, outliers, trend | Align columns with acquisition model; listing entity; freshness |
| Comparison / recommendations | `src/recommend/*`, `/api/products/compare`, `/alternatives` | Ranking | Exclude same-family variants from "alternatives"; show "other sizes" |
| Frontend | `web/src/app/analyze/page.tsx`, `compare/`, `products/` | Pages | URL box messages, resolution preview, price freshness badges |

## 3. Phased plan [RECOMMEND]

### Phase A — URL resolver core (no network changes)
- New `src/acquisition/url_resolution.py` with pure functions:
  `validate_submitted_url()`, `unwrap_embedded_url()`, `canonicalize_url()`, `extract_listing_identifier()` returning a `ResolvedURL(submitted, canonical, host, retailer_id, listing_id, id_type, notes)`.
- Use it in `product_url.authorize_product_url`, `services.analyze_url` and `fetch._cache_path` (canonical URL as key).
- Tests: tracker stripping, `https:/` repair, `m.` hosts, fragments, IDN, each retailer pattern from **real URLs you paste** (patterns in the URL report are inferences to verify).

### Phase B — Network safety
- Pinned-DNS httpx transport in `extract/fetch.py`; re-resolve + validate per hop; block https→http.
- Replace `urllib.robotparser` with protego (BSD-3; one new dependency, needs your approval); 5xx/unreachable robots ⇒ disallow.
- Tests with fake resolvers: rebinding (first answer public, second private), metadata IP, IPv4-mapped IPv6, redirect to private.

### Phase C — Source policy alignment
- Registry gains `fetch_mode` and `terms_checked_on`. Add entries per `SOURCE_AUTHORIZATION_AND_COMPLIANCE_REGISTER.md` (Blinkit, Zepto, Instamart, BigBasket, JioMart = `user_upload_only`).
- `analyze_url` for `user_upload_only` hosts: resolve and identify locally, **no request**, return a structured "upload a saved page or screenshot" response with the detected retailer and listing ID. **This reverses the 20 Nov decision; do it only if you agree.**

### Phase D — Identity resolver and review queue
- Alembic migration: `product_variant_crosswalk` (source record → product, tier, evidence JSON, reviewer, decided_at), `match_review_item`, normalised identity columns (`gtin14`, `brand_norm`, `base_name_norm`, `variant_norm`, `pack_count`, `unit_quantity`, `total_quantity`).
- `normalise/matcher.py` → `resolve_identity(candidate) -> list[MatchCandidate(tier, score, reasons)]` using blocking + hard rules + weighted score (identity report §3). OFF fuzzy match becomes one candidate source.
- Labelled evaluation set (~300 pairs with hard negatives) under `data/evaluation/`.

### Phase E — Price model upgrade
- Migration: `retailer_listing` table; `price_observation` gains `listing_id`, `source_id`, `observation_method`, `mrp_inr`, `availability`, `pin_code`, `pack_count`, `unit_quantity`, `recorded_at`, `proof_ref`; backfill MRP rows from existing `source` text ("pack mrp", "mrp on invoice").
- `price_summary`: freshness labels (current ≤ 72 h / recent ≤ 30 d / historical), MRP sanity check, compare only tier-1 offers, "other sizes" block by unit price.
- Optional later: Open Prices import (ODbL attribution), Flipkart Affiliate adapter after you register and accept its API terms.

### Phase F — Frontend
- Analyse page: show the resolution preview ("Blinkit listing 12345, canonical link …"), clear messages for unsupported/blocked/upload-only, and the upload path inline.
- Compare/product pages: per-offer date, pin code, method, verification badge; "other sizes" section; no "current" label without a fresh verified observation.

## 4. Error handling contract (all URL paths)

| Code | When | User message (plain) |
|---|---|---|
| `invalid_url` | Unparseable / not http(s) | "That doesn't look like a full product link." |
| `blocked_destination` | Private/local/metadata address, bad port, credentials | "That address can't be opened for safety reasons." |
| `source_not_supported` | Not in registry | "We can't read this site automatically. Upload a saved page or screenshots." |
| `source_upload_only` | Registry says terms forbid fetching | "We recognised this {retailer} product. Its terms don't allow automatic reading, so please upload a screenshot or saved page." |
| `robots_disallowed` | robots.txt forbids | existing message |
| `source_refused` | 401/403/429/challenge | "The site declined the request. Upload a saved page instead." (no retry) |
| `fetch_failed` / `timeout` / `too_large` | network | existing messages |
| `no_product_found` | Nothing extracted | "We couldn't find product details on that page." |

## 5. Risks and assumptions
- [ASSUMPTION] Retailer URL patterns change; keep them in data, with tests from real samples.
- [ASSUMPTION] Few GTINs on Indian quick-commerce pages ⇒ heavy review queue; mitigated by label-photo barcode reading (existing OCR path).
- [INFERENCE] Phases A and B touch `extract/fetch.py`, which another session may also be editing; coordinate before starting.

## 6. Single recommended next implementation task

**Phase A: build `src/acquisition/url_resolution.py` (validation consolidation, embedded-URL unwrapping, canonicalisation, tracker stripping, retailer listing-ID extraction) as pure, network-free functions with unit tests, and use the canonical URL as the cache key and `listing_url` in the existing URL candidate flow.**

Why this first: it has no network or legal risk, needs no new dependency, removes three duplicate validators, fixes duplicate products from tracker parameters today, and every later phase (upload-only handling, identity resolution, retailer listings in prices) depends on a canonical URL and a listing ID. DNS pinning (Phase B) is the immediate follow-up because it is the main remaining SSRF gap.
