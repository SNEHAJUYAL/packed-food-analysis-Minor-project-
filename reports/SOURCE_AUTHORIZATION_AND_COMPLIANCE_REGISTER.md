# Source authorization and compliance register

**Date checked:** 21 Nov 2026 · **Status:** research only; the code registry (`src/acquisition/registry.py`) was **not** changed. This register is the evidence base for future `SourceRegistration` entries. Not legal advice: terms change, so recheck before a demo or submission.

Tags: **[FACT]** quoted/linked public text · **[OBSERVED]** robots.txt or behaviour seen today · **[INFERENCE]** · **[RECOMMEND]**.

## 1. Register

| Source | Type | robots.txt (21 Nov) [OBSERVED] | Terms on automated access / reuse [FACT] | Authorized channel | Server fetch allowed? | Recommended registry status |
|---|---|---|---|---|---|---|
| **Open Food Facts** | Open database | (not rechecked) | ODbL data, DbCL contents, CC BY-SA images; API limits: 15 product req/min/IP, 10 search req/min/IP; bulk ⇒ use CSV/JSONL export; asks API users to fill a usage form. <https://openfoodfacts.github.io/documentation/docs/Product-Opener/api> | API v3 (v2 deprecated), data exports | Yes, within limits | Keep `permitted`. **Fix:** registry says `requests_per_minute=60`; OFF documents 15/min for product reads and 10/min for search |
| **Open Prices** | Open dataset | — | Data ODbL, proofs CC BY-SA 4.0; API and JSONL dumps. <https://prices.openfoodfacts.org/about> | API, dumps | Yes | New entry, `official_api`, attribution "Open Prices / Open Food Facts" |
| **Blinkit** | Quick commerce | Disallows `/s/*`, `/cart`, `/checkout`, `/account`, `/cln/*`, `/bct/*`; product pages not disallowed. <https://www.blinkit.com/robots.txt> | Licence "does not include… any collection, use or derivative use of the Blinkit Platform, its contents, any product listings, descriptions, or prices… or any use of data mining, robots, or similar data gathering and extraction tools". <https://blinkit.com/terms> | None public | **No** | `denied` for server fetch; user upload/manual only |
| **Zepto** | Quick commerce | not checked | "shall not use any deep-link, robot, spider or other automatic device… or any similar or equivalent manual process, to access, acquire, copy or monitor any portion of the Platform or Content" (§10.4). <https://www.zeptonow.com/terms-of-service> | None public | **No** | `denied` for server fetch |
| **Swiggy / Instamart** | Quick commerce | not checked | "shall not use any 'deep-link', 'page-scrape', 'robot', 'spider' or other automatic device…"; new §15 permits user-authorised "AI Assistants" Swiggy itself enables, for ordering on the user's account. <https://www.swiggy.com/terms-and-conditions> | Only AI-assistant integrations Swiggy permits (not a data feed) | **No** | `denied`; §15 is not a licence to extract prices |
| **BigBasket** | Grocery | `Allow: /` with wildcard disallows (`/*?page=`, `/p/`, `/product/`, `/ps/`, `/_next/data/`, some `/pd/<id>/*`). <https://www.bigbasket.com/robots.txt> | §10.9 no page-scrape/robot/spider; §14.2 licence excludes "any collection and use of any product listings, descriptions, or prices… or any use of data mining, robots". <https://www.bigbasket.com/terms-and-conditions/> | Seller/partner programmes only | **No** | Existing `bigbasket` placeholder: keep `enabled=False`; status `denied` until a written feed agreement exists |
| **JioMart** | Grocery | not checked | Licence excludes "(b) any collection and use of product listings, description, or prices… (e) any use of data mining, robots"; 9.4.2 no spiders/robots; 9.4.5 no bots or scraping. <https://www.jiomart.com/page/terms-and-conditions> | None public | **No** | `denied` |
| **Flipkart** | Marketplace | not checked | Affiliate API terms apply to API data. <https://affiliate.flipkart.com/api-docs/af_tou.html> | **Affiliate API** (feeds with price, MRP, stock) | Only via API with credentials | `unknown` until you register and read API ToU |
| **Amazon.in** | Marketplace | not checked | Creators API licence agreement; PA-API 5 deprecated (403). <https://affiliate-program.amazon.in/creatorsapi/docs/en-us/paapiv5-deprecation> | **Creators API** (10 qualifying sales / 30 days) | Only via API | `unknown`, likely unreachable |
| **Flash.co** | Competitor | Cloudflare content signals `search=yes, ai-train=no, use=reference`; ~30 AI crawlers fully disallowed; plain requests get 403. <https://flash.co/robots.txt> | "shall not use any automated systems, robots, or similar processes to access or monitor the Platform"; "Use Flash to research, not to resell". <https://flash.tech/terms-and-use.html> | None | **No** | Not a data source. Manual feature study only |
| **BuyHatke** | Competitor | `Allow: /`; disallows `/api/`, `/redirect/`, `/webview/`. <https://buyhatke.com/robots.txt> | Extension terms forbid reverse engineering and commercial use without consent. <https://buyhatke.com/extension-terms> | None for data | **No** (robots permits crawling pages, but its price data is BuyHatke's and retailers') | Not a data source |
| **GS1 India DataKart** | Product master data | — | Paid registration as solution provider with company documents. <https://www.gs1india.org/datakart/datakart-for-solution-providers> | Licensed access | Only with licence | `unknown`; future option for a funded project |
| **ONDC** | Commerce network | — | Network participation agreements. <https://www.ondc.org/> | Buyer-app participation | Only as participant | Out of scope |
| **User uploads** (saved page, screenshots, photos, receipts) | User-provided | n/a | User owns/controls what they upload; site terms still govern redistribution of saved pages | Upload endpoint (exists: `/api/analyze-upload`) | n/a (no fetch) | `user_submitted`, keep; do not republish raw pages |
| **Manual price entry** | You / testers | n/a | Your own observation of a price | `POST /api/products/{id}/prices` | n/a | `manual`, keep |

## 2. Key compliance finding [INFERENCE — decision is yours]

On 20 Nov 2026 the project decided that "Analyse" may fetch **one** user-submitted shop page (Blinkit, Zepto, Instamart, BigBasket, Flipkart Minutes, Amazon, JioMart) with SSRF checks, robots.txt and no retries (`docs/data_sources.md`, `services.analyze_url`, test `test_analyze_url_reads_one_shop_page_on_request_and_falls_back_to_upload`).

The terms read today for Blinkit, Zepto, Swiggy, BigBasket and JioMart prohibit **collecting product listings, descriptions or prices** and using **robots or automatic devices**, some explicitly "or any similar or equivalent manual process". A server fetching and parsing a page on a user's request is still automated collection by the project's server, even though it is one page and robots.txt allows it. robots.txt permission does not override a site's terms.

**Recommended authorized alternative:** for these five platforms, switch "Analyse a link" to *identify, don't fetch*: canonicalise the URL and extract the retailer and listing ID locally (no request to the retailer), then ask the user for a saved page, screenshot or manual entry, which the project already supports. Keep server fetch for sources whose terms or licence allow it (Open Food Facts; brand websites only after checking their terms). This would change the 20 Nov decision and the test that pins it, so it needs your approval before any code change.

## 3. Operating rules (apply to every source)

1. Unknown or undocumented source ⇒ blocked (already enforced by `SourceRegistry.policy_decision`).
2. `authorization_evidence` must cite the URL and date of the terms/licence relied on.
3. Respect robots.txt with a wildcard-aware parser; robots permission never overrides terms.
4. Rate limits: the stricter of the source's documented limit and 1 request/second/host (existing `MIN_HOST_INTERVAL`).
5. Honest, stable User-Agent with project contact; no UA rotation, no headless anti-detection, no proxies, no cookies from user sessions.
6. A 401/403/429/CAPTCHA/challenge page ends the attempt; never retry around it.
7. SSRF: public addresses only, pinned DNS, per-hop validation, ports 80/443, no credentials in URLs, size/time limits.
8. Store attribution, licence, retrieval time and method per field (`FieldProvenance`).
9. Personal data: do not store names/addresses/phone numbers from receipts or screenshots; redact before storing proofs.
10. ODbL share-alike: if OFF/Open Prices data is merged into a published database, publish that database under ODbL with attribution.
