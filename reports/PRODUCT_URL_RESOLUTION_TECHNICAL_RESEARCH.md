# Product URL resolution: technical research and design

**Date:** 21 Nov 2026 · **Status:** research and design only; no code changed.
Tags: **[FACT]** standard/spec/public doc · **[OBSERVED]** seen in this repo or on a live public page today · **[REPO]** public GitHub finding · **[INFERENCE]** · **[ASSUMPTION]** · **[RECOMMEND]**.

## 1. Target pipeline

```
User URL
 → 1 URL validation (syntax, scheme, port, credentials, length)
 → 2 Unwrap embedded URLs (e.g. "flash.co/https://…", "https:/…")
 → 3 Source authorization (registry, fail closed)           ← no network before this point
 → 4 Safe redirect resolution (pinned DNS, per-hop checks, allowlist)
 → 5 Canonicalization (host, path, query, tracker removal)
 → 6 Retailer product-identifier extraction (from canonical URL)
 → 7 robots.txt check (wildcard-aware) and single fetch
 → 8 Metadata extraction (JSON-LD, Microdata, Open Graph, HTML, OCR/LLM fallback)
 → 9 Field normalization (title, brand, variant, pack size, price/MRP)
 → 10 Product identity resolution (see PRODUCT_IDENTITY_MATCHING_RESEARCH.md)
 → 11 Candidate product record with provenance (not auto-saved)
```

## 2. What exists vs what is missing [OBSERVED in repo]

| Stage | Exists? | Where | Gap |
|---|---|---|---|
| 1 Validation | **Yes, three times** | `acquisition/product_url.py:98` `_parse_submitted_url`; `extract/fetch.py:118` `validate_url`; `acquisition/validation.py:24` `valid_http_url` | Three slightly different rule sets; no max length; no IDNA/punycode normalisation. Consolidate into one function |
| 2 Unwrap embedded URL | No | — | Users will paste `buyhatke.com/https:/www.flipkart.com/…`, app share text ("Check this out! https://…"), or `https:/` with one slash |
| 3 Authorization | **Yes** | `acquisition/registry.py` (fail-closed `policy_decision`), `product_url.py:122` `authorize_product_url` (no network) | Registry knows domains but not per-domain **purpose** (server fetch vs user upload only). `services.analyze_url` fetches unregistered shop pages with `allowed_hosts=None` (decided 20 Nov; see compliance register) |
| 4 Redirects | **Mostly** | `fetch.safe_get`: `follow_redirects=False`, re-validates each hop, MAX_REDIRECTS=5, host allowlist for registered sources, `trust_env=False`, size and time limits | **No DNS pinning**: `validate_url` resolves, then httpx resolves again at connect (DNS-rebinding TOCTOU). No https→http downgrade check. No short-link expansion policy |
| 5 Canonicalization | **No** | Only `services.page_url_in` reads `<link rel=canonical>`/`og:url` from saved pages; cache key is a hash of the raw URL (`fetch._cache_path`) | Same product pasted with `?utm_source=…`, `&affid=…`, `#reviews`, mixed-case host, or `m.` sub-domain becomes a different cache entry and a different `url:<sha>` product |
| 6 Identifier extraction | **No** | `ProductIdentity.source_product_id`, `RetailerListing.listing_id` exist in models but nothing fills them from URLs | Needed for dedup and cross-retailer identity |
| 7 robots.txt | **Partly** | `fetch.allowed_by_robots` uses stdlib `urllib.robotparser` | stdlib parser does **not** implement `*` and `$` wildcards (RFC 9309). Blinkit (`Disallow: /s/*`) and BigBasket (`Disallow: /*?page=`) use them. Also treats every fetch failure as "allowed"; RFC 9309 says unreachable/5xx means assume disallow |
| 8 Metadata | **Yes** | `extract/jsonld.py` (extruct `json-ld`+`microdata`, `@graph` walk, richness ranking), `extract/html_parser.py`, `extract/llm_fallback.py`, OCR | Open Graph not requested from extruct; `og:image`/`og:title` useful when JSON-LD is missing (e.g. BuyHatke page had only `BreadcrumbList`) |
| 9 Normalization | **Yes** | `normalise/units.py` (`parse_pack_size`, `parse_quantity`), `normalise/build.py`, `normalise/ingredients.py` | No title normaliser that separates brand / name / variant / size tokens; no brand alias table |
| 10 Identity | **Partly** | `valid_gtin`, `_identity_conflicts`, `normalise/matcher.py` (OFF fuzzy ≥85) | See identity report |
| 11 Candidate | **Yes** | `ProductURLCandidate`, `ProductURLResult`, `/api/product-candidates/from-url` | Candidate is not linked to a canonical URL or listing ID |

## 3. Stage designs

### 3.1 Validation [FACT + RECOMMEND]
- Parse with one strict parser (RFC 3986). Accept only `http`/`https`; ports 80/443; no userinfo; max length 2,048; host converted to IDNA A-label and lower-cased; trailing dot removed.
- Reject IP-literal hosts unless a registered source explicitly lists them (none do).

### 3.2 Unwrapping [OBSERVED + RECOMMEND]
- [OBSERVED] `https://buyhatke.com/https://www.flipkart.com/` → 308 to `https://buyhatke.com/https:/www.flipkart.com` (server collapses `//`).
- Extract the **first** `https?:/{1,2}` occurrence in the pasted text, repair a single slash to two, and strip surrounding share text. Unwrap at most one level, and only from a fixed list of known wrapper hosts (flash.co, buyhatke.com, Google `url?q=`); never follow a wrapper's server-side redirect just to learn the target.

### 3.3 Safe redirect resolution and SSRF [FACT + RECOMMEND]
Threats: private ranges (RFC 1918, `100.64/10`, `fc00::/7`), loopback, link-local incl. cloud metadata `169.254.169.254` and `fd00:ec2::254`, IPv4-mapped IPv6, decimal/octal IP spellings, DNS rebinding, redirects into any of these, proxies from environment.
- Already covered [OBSERVED]: `_blocked_ip` rejects non-global addresses incl. IPv4-mapped; `.localhost/.local/.internal` names; per-hop re-validation; `trust_env=False`.
- **Add DNS pinning** [REPO concept: ssrfguard]: resolve once, validate every A/AAAA answer, then connect to that IP while sending the original `Host` header and TLS SNI. In httpx this is a custom transport (or an `httpcore` network backend) that receives the pinned address. Every redirect hop repeats resolve → validate → connect-to-IP.
- Block scheme downgrade on redirect (https → http) for registered sources.
- Short links (`amzn.in`, `amzn.to`, `fkrt.it`, `dl.flipkart.com`, `bit.ly`) [ASSUMPTION about which hosts users paste]: expand only if the shortener host is itself registered for expansion, and only with `HEAD`/`GET` limited to reading the `Location` header; the target must then pass authorization again.
- Log each hop (from, to, status) into `extraction_log` for provenance.

### 3.4 Canonicalization [FACT + RECOMMEND]
Generic rules (w3lib/url-normalize behaviour): lower-case scheme/host; drop default port; remove fragment; resolve `.`/`..`; normalise percent-encoding; sort remaining query parameters; drop empty parameters.
Tracker removal (curated list, not a full rules DB): `utm_*`, `gclid`, `fbclid`, `msclkid`, `igshid`, `mc_cid`, `mc_eid`, `ref`, `ref_`, `tag` (Amazon associate tag), `affid`, `affExtParam1/2` (Flipkart affiliate), `cmpid`, `srsltid`, `_branch_match_id`.
Retailer rules: keep only parameters that identify the product (e.g. Flipkart `pid`); rewrite mobile hosts (`m.`/`www.`) to the registered canonical host.
Store **both** the submitted URL and the canonical URL; the canonical URL becomes the cache key and the `listing_url` value.

### 3.5 Retailer identifier extraction [INFERENCE — verify each pattern against real submitted URLs before relying on it]

| Retailer | Typical product-URL shape | Identifier |
|---|---|---|
| Amazon.in | `/…/dp/B0XXXXXXXX`, `/gp/product/B0XXXXXXXX` | ASIN (10 chars, `B0…` or ISBN-10) |
| Flipkart | `/<slug>/p/itm…?pid=XXXXXXXXXXXXXXXX` | `pid` query value (also `itm…` path token) |
| BigBasket | `/pd/<digits>/<slug>/` | numeric product id |
| Blinkit | `/prn/<slug>/prid/<digits>` | `prid` |
| Zepto | `/pn/<slug>/pvid/<uuid>` | `pvid` (the project's `ImageReference.pvid` field suggests this is already seen in workbook data) |
| Swiggy Instamart | app-first; web share links vary | Not reliably derivable; treat as unknown |
| JioMart | `/p/groceries/<slug>/<digits>` | trailing numeric id |
| Open Food Facts | `/product/<barcode>/<slug>` | barcode (GTIN) |

Output `(retailer_id, listing_id, id_type)`; an ID is a **listing** identity within that retailer's namespace, never a GTIN.

### 3.6 Metadata extraction [FACT]
- `schema.org/Product`: `name`, `brand`, `gtin`/`gtin8/12/13/14`, `sku`, `mpn`, `image`, `size`, `weight`, `nutrition` (`NutritionInformation`), `offers` → `Offer.price`, `priceCurrency`, `availability`, `priceValidUntil`, `seller`; `AggregateOffer.lowPrice/highPrice`. Schema.org says GTIN must be 8/12/13/14 digits with a valid GS1 check digit and need not be left-padded (<https://schema.org/Product>).
- `ProductGroup` + `hasVariant` + `variesBy` express size/flavour variants; use them when present to avoid merging variants.
- Open Graph: `og:title`, `og:image`, `og:url`, and `product:price:amount` / `product:price:currency` where sites use the OG product namespace.
- Precedence per field: JSON-LD Product > Microdata > OG > visible HTML > OCR of label image > LLM fallback, each recorded in `FieldProvenance.extraction_method` (already supported).

### 3.7 Title, variant and pack-size normalization [RECOMMEND]
- Tokenise the title; strip the brand (matched against a brand alias table built from OFF `brands` + existing products); extract size tokens with `parse_pack_size` (`200 g`, `1 kg`, `6 x 30 g`, `Pack of 2`), variant tokens (flavour words, "Sugar Free", "Classic", "Masala"), and leave the rest as the base name.
- Keep raw title; store normalised `brand_norm`, `base_name_norm`, `variant_norm`, `net_quantity_g_or_ml`, `pack_count`.

## 4. Security summary
- Keep: fail-closed registry, per-hop validation, no proxies, size/time limits, per-host spacing, identifiable User-Agent (`FoodDecisionIntelligence/0.1 (academic project, MSIT GGSIPU)`), never retry a 403.
- Fix: DNS pinning; wildcard robots parser; "robots unreachable ⇒ disallow" for 5xx; https downgrade block; one validator.
- Never: rotate user agents, use headless browsers to defeat bot checks, use residential proxies, replay cookies, call private app APIs.

## 5. Sources
RFC 3986 <https://www.rfc-editor.org/rfc/rfc3986> · RFC 9309 (robots) <https://www.rfc-editor.org/rfc/rfc9309> · schema.org Product <https://schema.org/Product>, Offer <https://schema.org/Offer>, ProductGroup <https://schema.org/ProductGroup> · Open Graph <https://ogp.me/> · OWASP SSRF Prevention Cheat Sheet <https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html> · robots files read 21 Nov 2026: <https://www.blinkit.com/robots.txt>, <https://www.bigbasket.com/robots.txt>, <https://buyhatke.com/robots.txt>, <https://flash.co/robots.txt> · repos: <https://github.com/scrapy/w3lib>, <https://github.com/niksite/url-normalize>, <https://github.com/adbar/courlan>, <https://github.com/scrapy/protego>, <https://github.com/kmoneil/ssrfguard>, <https://github.com/john-kurkowski/tldextract>, <https://github.com/scrapinghub/extruct>.
