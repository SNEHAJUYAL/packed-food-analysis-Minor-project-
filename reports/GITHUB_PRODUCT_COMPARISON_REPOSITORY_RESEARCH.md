# Public GitHub repository research: product URL extraction, matching and price comparison

**Date:** 21 Nov 2026 · **Status:** research only. No repository was cloned, installed or copied into the project.

## Method and inspection depth

- Metadata (license SPDX id, stars, last push, archived flag) came from the public GitHub REST API on 21 Nov 2026. Where the API reported `NOASSERTION`, I read the repository's LICENSE file directly.
- READMEs were read for the repositories marked **R** below. Source-code-level claims marked **K** come from the projects' public documentation and well-known API surface, not from a line-by-line review in this task. **No repository's tests were run.**
- Search terms used on GitHub: price comparison india, price tracker amazon flipkart, product matching entity resolution, ssrf protection python, url unshortener, open prices receipts, plus targeted look-ups of known libraries.
- Evidence tags as in the other reports: **[FACT]** (license, metadata, README text), **[OBSERVED]** (what I read), **[INFERENCE]**, **[ASSUMPTION]**, **[RECOMMEND]**.

**License warning.** A permissive license (MIT/BSD/Apache) allows reuse with attribution and license-notice retention; Apache-2.0 also has a patent clause and NOTICE-file duty. **AGPL-3.0, GPL-3.0 and LGPL-3.0 are copyleft**: copying their code into this project would oblige you to release the combined work under the same terms (AGPL also for network use). Data licenses (ODbL) are separate from code licenses. Nothing here is legal advice, and none of these licenses grants rights to any retailer's data.

## 1. Repository comparison matrix

Maintenance status: **Active** = pushed within the last 60 days; **Stale** = no push for more than 12 months; **Archived** = read-only on GitHub.

| repository_name | repository_url | license | language | framework | functionality | extraction_method | product_matching_method | price_handling | architecture | reusable_concepts | limitations | maintenance_status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| extruct (R,K) | <https://github.com/scrapinghub/extruct> | BSD-3-Clause | Python | lxml | Extracts JSON-LD, Microdata, RDFa, Open Graph, microformats from HTML | Parses embedded structured metadata | None | Returns `offers.price` as text | Library | **Already a dependency.** Enable `opengraph` syntax too | Only what the page declares; no rendering | Active (2026-10-15), 985★ |
| price-parser (K) | <https://github.com/scrapinghub/price-parser> | BSD-3-Clause | Python | none | Parses "₹1,299.00" into amount + currency | Regex/heuristics on a string | None | Decimal amount, currency symbol, thousands/decimal separators | Library | Robust Indian-format price text parsing (`1,20,000`) | Does not know MRP vs selling price | Active (2026-11-02), 351★ |
| trafilatura (K) | <https://github.com/adbar/trafilatura> | Apache-2.0 | Python | lxml | Main-text + metadata extraction; also a crawler | DOM heuristics, metadata | None | None | Library + CLI | Fallback main-text for description extraction | Article-oriented; crawler features out of scope | Active (2026-11-20), 7.2k★ |
| courlan (K) | <https://github.com/adbar/courlan> | Apache-2.0 | Python | none | URL cleaning, normalisation, tracker-param removal, spam filters | URL string rules | None | None | Library | Tracker list and `clean_url` / `normalize_url` design | Generic; no retailer ID rules | Active (2026-11-16), 181★ |
| tldextract (K) | <https://github.com/john-kurkowski/tldextract> | BSD-3-Clause | Python | none | Splits subdomain / registrable domain / public suffix | Public Suffix List | None | None | Library | Correct registrable-domain check for source allowlist (`amazon.in` vs `amazon.in.evil.com`) | Fetches PSL on first use unless a snapshot is bundled; must disable network | Active (2026-11-01), 2.0k★ |
| w3lib (K) | <https://github.com/scrapy/w3lib> | BSD-3-Clause | Python | none | `canonicalize_url`, `safe_url_string`, query helpers | URL string rules | None | None | Library | Reference algorithm for query sorting and percent-encoding normalisation | Canonicalises syntax only, not semantics | Active (2026-11-17), 422★ |
| url-normalize (K) | <https://github.com/niksite/url-normalize> | MIT | Python | none | RFC 3986 normalisation | String rules | None | None | Library | Small, permissive alternative to w3lib | No tracker removal | Active (2026-11-19), 100★ |
| rfc3986 (K) | <https://github.com/python-hyper/rfc3986> | Apache-2.0 (LICENSE file; API says NOASSERTION) | Python | none | Strict URI parsing and validation | Parser | None | None | Library | Strict validator to replace three ad-hoc validators | Low-level | Active (2026-11-16), 189★ |
| ClearURLs Rules (R) | <https://github.com/ClearURLs/Rules> | **LGPL-3.0** | JSON data | WebExtension | Per-site rules for tracking params and redirect wrappers | Regex rules per provider | None | None | Rules database | Concept of per-provider "rules + rawRules + redirections" | LGPL: reuse rules as data with care; do not vendor without honouring license | Active (2026-11-18), 257★ |
| unfurl (K) | <https://github.com/RyanDFIR/unfurl> | Apache-2.0 | Python | Flask (UI) | Decodes URL components (IDs, timestamps, nested URLs) | Parsers per URL type | None | None | Library + UI | Idea of recursive decoding of URLs embedded in URLs (like `buyhatke.com/https:/…`) | Forensics-oriented | Active (2026-11-15), 784★ |
| protego (K) | <https://github.com/scrapy/protego> | BSD-3-Clause | Python | none | robots.txt parser with wildcards, `$`, crawl-delay, sitemaps | Parser | None | None | Library | **Fixes a real gap**: stdlib `urllib.robotparser` ignores `*`/`$` wildcards that Blinkit and BigBasket use | Parsing only | Active (2026-11-18), 98★ |
| ssrfguard (R) | <https://github.com/kmoneil/ssrfguard> | Apache-2.0 | Python | httpx / requests | SSRF guard that connects to the IP it validated (DNS pinning) | n/a | n/a | n/a | httpx transport wrapper | **Pattern**: resolve once, validate all answers, connect to that IP, keep SNI/Host | 3★, new; maturity unproven — use as design reference, not dependency | Active (2026-11-02) |
| Advocate (R) | <https://github.com/JordanMilne/Advocate> | Apache-2.0 (LICENSE file) | Python | requests | SSRF-preventing requests wrapper | n/a | n/a | n/a | Adapter | Historical reference for connect-time validation | **Archived, unmaintained** | Archived (2023-08-31) |
| RapidFuzz (K) | <https://github.com/rapidfuzz/RapidFuzz> | MIT | C++/Python | none | Fast string similarity (token_set_ratio etc.) | n/a | String similarity | n/a | Library | **Already a dependency** (`normalise/matcher.py`) | Similarity is not identity | Active (2026-11-09), 4.2k★ |
| jellyfish (K) | <https://github.com/jamesturk/jellyfish> | MIT | Python/Rust | none | Jaro-Winkler, phonetic (Metaphone) | n/a | String/phonetic similarity | n/a | Library | Brand-name phonetic keys (e.g. "Haldiram's" / "Haldirams") | Phonetics tuned for English | Active (2026-10-16), 2.2k★ |
| recordlinkage (K) | <https://github.com/J535D165/recordlinkage> | BSD-3-Clause | Python | pandas | Indexing/blocking, comparison, classifiers | n/a | Blocking + feature vectors + classifier | n/a | Library | Blocking by brand + unit, comparison vectors | Batch/pandas oriented | Stale (2024-02-21), 1.1k★ |
| dedupe (K) | <https://github.com/dedupeio/dedupe> | MIT | Python | none | Active-learning record dedup | n/a | Learned blocking + logistic regression with human labelling | n/a | Library | **Active-learning review loop** idea for the match review queue | Needs labelled pairs; slower development pace | Stale-ish (2025-07-29), 4.5k★ |
| Splink (K) | <https://github.com/moj-analytical-services/splink> | MIT | Python | DuckDB/Spark/Postgres SQL | Probabilistic (Fellegi-Sunter) record linkage | n/a | m/u probabilities per field, match weights, thresholds | n/a | SQL-backend library | **Explainable match weights per field** (GTIN, brand, size) | Designed for people/entities; product variants need custom comparisons | Active (2026-11-11), 2.6k★ |
| Zingg (K) | <https://github.com/zinggAI/zingg> | **AGPL-3.0** | Java/Scala | Spark | ML entity resolution | n/a | Learned blocking + classifier | n/a | Spark app | Concepts only | AGPL + Spark: unsuitable to embed | Active (2026-11-03), 1.3k★ |
| Ditto (R) | <https://github.com/megagonlabs/ditto> | Apache-2.0 | Python | PyTorch, Transformers | Deep entity matching with pretrained LMs | n/a | Fine-tuned cross-encoder on serialized record pairs | n/a | Research code | Pair serialization "COL title VAL … " for an optional re-ranker | GPU, research code, needs training data | Stale (2024-04-17), 322★ |
| DeepMatcher (K) | <https://github.com/anhaidgroup/deepmatcher> | BSD-3-Clause | Python | PyTorch | Deep entity/text matching | n/a | RNN/attention matcher | n/a | Library | Benchmark baseline only | Superseded by LM methods; stale | Stale (2024-06-18), 623★ |
| py_entitymatching (K) | <https://github.com/anhaidgroup/py_entitymatching> | BSD-3-Clause | Python | pandas, scikit-learn | Magellan EM workflow (block → label → features → ML) | n/a | Rule + ML matchers | n/a | Library | Workflow template incl. debugging blockers | Stale | Stale (2024-05-29), 195★ |
| WDC Products (R) | <https://github.com/wbsg-uni-mannheim/wdcproducts> | Not stated in API (check repo); data from Common Crawl | Python (notebooks) | conda, PyTorch | Builds the WDC Products entity-matching benchmark | schema.org offers from Common Crawl | Clusters by GTIN/MPN; benchmarks pair-wise and multi-class | Price is an attribute (93% density) | Research pipeline | **Evaluation design**: corner cases, unseen entities; GTIN-based clustering as weak labels | 64 GB+ RAM; not food/India | Stale (paper EDBT 2024) |
| sentence-transformers (K) | <https://github.com/huggingface/sentence-transformers> | Apache-2.0 | Python | PyTorch | Text embeddings, cross-encoder re-rankers | n/a | Embedding similarity / re-ranking | n/a | Library | Candidate retrieval for "probable match/alternative", never exact proof | Model download, CPU cost; new dependency | Active (2026-11-20), 19.3k★ |
| pgvector (K) | <https://github.com/pgvector/pgvector> | PostgreSQL License (LICENSE file) | C | PostgreSQL extension | Vector similarity search in Postgres | n/a | ANN over embeddings | n/a | DB extension | Keep embeddings next to products in the existing Postgres | Requires extension install on the DB server | Active (2026-11-21), 23.8k★ |
| FAISS (K) | <https://github.com/facebookresearch/faiss> | MIT | C++/Python | none | ANN vector search | n/a | ANN | n/a | Library | Offline evaluation of image/text embeddings | Separate index to keep in sync | Active (2026-11-20), 41.8k★ |
| Open Food Facts server (K) | <https://github.com/openfoodfacts/openfoodfacts-server> | **AGPL-3.0** (code); data ODbL | Perl | Apache/mod_perl | Product database + API | Crowdsourced + OCR | Barcode as primary key | None (prices in Open Prices) | Monolith | Barcode-first identity; API v3; rate limits documented | AGPL code; reuse via API/data only | Active (2026-11-21), 1.2k★ |
| openfoodfacts-python (K) | <https://github.com/openfoodfacts/openfoodfacts-python> | MIT (LICENSES/MIT.txt; API says NOASSERTION) | Python | requests | OFF API client | API | Barcode lookup | None | SDK | Could replace hand-written OFF calls in `normalise/matcher.py` | Adds a dependency | Active (2026-11-01), 477★ |
| Robotoff (K) | <https://github.com/openfoodfacts/robotoff> | **AGPL-3.0** | Python | Falcon, ML models | OCR/image predictions for OFF (brand, category, nutrition) | OCR + ML | Logo/brand detection | None | Service | Concept: predictions become **"insights" a human accepts** | AGPL | Active (2026-11-20), 117★ |
| Open Prices (R) | <https://github.com/openfoodfacts/open-prices> | **AGPL-3.0** (code); data **ODbL**, proof images CC BY-SA 4.0 | Python | Django (REST API) | Crowdsourced product prices with proofs (receipts, price tags) | User submission + receipt OCR (incl. Gemini) | Barcode (OFF code) + location (OpenStreetMap ID) | Price, currency, date, location, proof, discount flags | Web app + API + JSONL dumps | **Closest legitimate model for this project's prices**: observation + proof + location + date | Sparse India coverage (assumption, not measured) | Active (2026-11-19), 113★ |
| changedetection.io (K) | <https://github.com/dgtlmoon/changedetection.io> | Apache-2.0 | Python | Flask | Page-change monitoring incl. price restock | Scheduled fetch + diff | None | Price-change detection | Self-hosted app | Notification/threshold design | Its normal use (scheduled re-fetching) would be prohibited crawling on Indian grocery sites | Active (2026-11-20), 35.9k★ |
| siddiquiaffan/price-tracker (R) | <https://github.com/siddiquiaffan/price-tracker> | **GPL-3.0** | JavaScript | Node.js, Telegram bot, MongoDB | Track Amazon/Flipkart prices, alert on change | Scrapes retailer pages; README says it routes via an HTTPS proxy | Retailer URL as key | Stores price changes | Bot + worker | Alert UX only | Scraping + proxy pattern conflicts with retailer terms; GPL | Active (2026-10-13), 87★ |
| purvanshjoshi/Price-Tracker "Price Scout" (R) | <https://github.com/purvanshjoshi/Price-Tracker> | MIT | Java + JavaScript | Spark Java, Selenium, Chrome MV3 | Real-time Amazon/Flipkart/Croma comparison | Headless Selenium; README lists "User-Agent rotation and AutomationControlled bypass" | Search by title | SQLite price history | Extension + API + scraper pool | **Negative example**: anti-bot evasion is exactly what this project must not do | Evasion; fragile | Active (2026-11-20), 12★ |
| shravanasati/Ecommerce-Price-Tracker (metadata only) | <https://github.com/shravanasati/Ecommerce-Price-Tracker> | MIT | not inspected | not inspected | "Track real-time product prices on Amazon, Flipkart" | Not inspected (README not at `main`) | Not inspected | Not inspected | Not inspected | None identified | Not inspected | Stale (2024-01-22) |

## 2. Findings by research area

**Verified public facts**
- [FACT] The mature, permissively licensed building blocks for URL work are extruct, w3lib, url-normalize, rfc3986, tldextract, courlan and protego (all BSD/MIT/Apache).
- [FACT] Probabilistic linkage (Splink, MIT) and active learning (dedupe, MIT) are the maintained open-source options for explainable matching; deep matchers (Ditto, DeepMatcher) are research code, last pushed 2024.
- [FACT] Open Prices is the only open, licensed price-observation dataset found; its data is ODbL and proofs are CC BY-SA 4.0 (<https://prices.openfoodfacts.org/about>).
- [FACT] The India-specific price trackers found on GitHub all scrape retailer pages directly, and the most recent one documents anti-bot evasion.

**Directly observed (README reading)**
- [OBSERVED] ssrfguard's README states the core SSRF flaw precisely: validating a hostname's IP and then letting the HTTP client resolve DNS again. Its CVE list is the author's claim and was not verified by me.
- [OBSERVED] Price Scout's README lists "Stealth Integration: Custom User-Agent rotation and AutomationControlled bypass".

**Technical inference**
- [INFERENCE] No public repository provides a compliant end-to-end "Indian grocery URL → verified product → unit price" pipeline. The project's existing source registry plus provenance model is already more principled than any India price tracker found.
- [INFERENCE] The project's `extract/fetch.py` re-resolves DNS in httpx after `validate_url` checks it: the same class of flaw ssrfguard describes (see URL research report §4).

**Unverified assumptions**
- [ASSUMPTION] Open Prices has few Indian observations. Not measured here; measure it via its API before relying on it.

## 3. Reusable concepts ranked for this project [RECOMMEND]

| Rank | Concept | From | How to reuse | License action |
|---|---|---|---|---|
| 1 | Connect-to-validated-IP (DNS pinning) | ssrfguard (design), Advocate (history) | Implement a small custom httpx transport in `extract/fetch.py`; do not add the 3★ package as a dependency | Write own code; no copying |
| 2 | Wildcard-aware robots.txt | protego | Replace `urllib.robotparser` in `allowed_by_robots` | BSD-3: add dependency, keep notice |
| 3 | URL canonicalisation + tracker stripping | w3lib / url-normalize / courlan | Own `canonicalize_url()` with a small curated param list; optionally call w3lib | BSD/MIT/Apache: fine as dependency |
| 4 | Registrable-domain matching | tldextract | Use with a bundled PSL snapshot and network fetch disabled | BSD-3 |
| 5 | Open Graph extraction | extruct (already installed) | Add `"opengraph"` to `syntaxes` in `extract/jsonld.py:109` | Already a dependency |
| 6 | Price-string parsing | price-parser | For Indian number formats in `normalise/units.py` / `database/prices.py` | BSD-3 |
| 7 | Explainable field match weights | Splink | Hand-coded weights first; Splink only if datasets grow | MIT |
| 8 | Price observation with proof + location | Open Prices | Mirror its data model (price, date, location, proof, discount flag); optionally import ODbL data with attribution | ODbL share-alike applies to a derived database |
| 9 | Human-accepted "insights" | Robotoff | Match candidates become review items a person accepts | Concept only (AGPL) |
| 10 | Evaluation by corner cases / unseen entities | WDC Products | Build a small labelled Indian packaged-food pair set with hard negatives (same brand, different size/flavour) | Concept only |

Do **not** reuse: scraping/evasion code from India price trackers (terms conflict and GPL), Zingg/Robotoff/OFF-server/Open-Prices **code** (AGPL), ClearURLs rules verbatim without LGPL compliance.
