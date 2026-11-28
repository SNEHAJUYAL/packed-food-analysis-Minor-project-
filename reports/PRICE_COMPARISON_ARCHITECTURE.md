# Price comparison architecture

**Date:** 21 Nov 2026 · **Status:** research and design only.
Tags: **[FACT]** · **[OBSERVED]** · **[REPO]** · **[INFERENCE]** · **[ASSUMPTION]** · **[RECOMMEND]**.

**Rule carried through the whole design: no price or availability is ever shown as current unless a dated observation from a named, authorized source supports it. Never fabricate prices.**

## 1. Legitimate price sources

| Source | What it gives | Access conditions | Fit for this project | Evidence |
|---|---|---|---|---|
| **Manual observations** (you or a tester reading the app/shop) | Selling price, MRP, pack, pin code, time | None beyond honest recording | **Primary today**; already supported (`POST /api/products/{id}/prices`, `database/prices.py` import) | [OBSERVED] repo |
| **User-submitted observations with proof** (screenshot, receipt, invoice) | Same, with evidence image | User consent; store proof, strip personal data | **Recommended next**; mirrors Open Prices | [REPO] <https://github.com/openfoodfacts/open-prices> |
| **Purchase invoices** you hold | Paid price, MRP on invoice, date | Your own documents | Already present in workbook data ("mrp on invoice" in `catalog._evidence_of`) | [OBSERVED] |
| **Open Prices** (Open Food Facts) | Crowdsourced prices, location (OSM id), date, proofs | Data ODbL (attribution + share-alike), proofs CC BY-SA 4.0; API + JSONL dumps | Good model; Indian coverage unknown — check | [FACT] <https://prices.openfoodfacts.org/about>, API <https://prices.openfoodfacts.org/api/docs> |
| **Flipkart Affiliate API** | Product feed: `mrp`, `price`, `inStock`, `productUrl`, brand, size variants; delta feeds | Registered affiliate; token; 20 calls/s; feed URLs valid 10 h; API Terms of Use apply | Possible for Flipkart (and maybe Flipkart Minutes, unconfirmed); needs affiliate approval and a ToU review | [FACT] <https://affiliate.flipkart.com/api-docs/af_overview.html>, <https://affiliate.flipkart.com/api-docs/af_faq.html> |
| **Amazon Creators API** (successor of PA-API 5) | GetItems/SearchItems incl. offers | Associates enrolment **and at least 10 qualifying sales in 30 days**; PA-API 5 calls now return 403 | Unlikely for a student project (sales threshold) | [FACT] <https://affiliate-program.amazon.in/creatorsapi/docs/en-us/paapiv5-deprecation>, <https://affiliate-program.amazon.com/creatorsapi/docs> |
| **GS1 India DataKart** | Brand-owner master data (dimensions, nutrition, GTIN) — **not prices** | Paid solution-provider registration with company documents | Identity/label data, not prices; out of reach for an individual | [FACT] <https://www.gs1india.org/datakart/datakart-for-solution-providers> |
| **ONDC** | Seller catalogues incl. price via network protocol | Must be a registered network participant (buyer app) | Not open data; out of scope | [FACT] <https://www.ondc.org/> |
| **Open Food Facts** | No prices | ODbL | Identity/nutrition only | [FACT] |
| **Quick-commerce sites (Blinkit, Zepto, Instamart, BigBasket, JioMart)** | Live prices on their pages | Terms prohibit collecting listings/prices and automated tools; no public API found | **Not an automated source.** Only the user's own observation/screenshot/saved page | [FACT] see compliance register |

## 2. Price concepts (keep them distinct)

| Concept | Definition | Storage rule |
|---|---|---|
| **MRP** | Maximum retail price printed on the pack, inclusive of taxes (Legal Metrology (Packaged Commodities) Rules, 2011) | Own column `mrp_inr`; source "pack", "listing" or "invoice"; never used as selling price |
| **Selling price** | Price charged at that retailer, place and time | `selling_price_inr`; required for comparison |
| **Discount** | `(MRP − selling) / MRP` | **Derived**, never stored as input truth; a listing's own "% off" kept as raw text only |
| **Unit price** | Selling price per 100 g / 100 ml (and per kg / per L for display) | Derived from selling price and **total** net quantity (`pack_count × unit_quantity`); null if quantity unknown |
| **Historical price** | Any observation older than the freshness window | Kept forever; shown with date |
| **Current verified price** | Observation within the freshness window, from an authorized source, verification status `verified` | The only price allowed to carry a "current" label |

[ASSUMPTION — verify the legal text before citing in the report] The 2022 amendment to the Packaged Commodities Rules requires a **unit sale price** declaration on packs alongside MRP, and the Consumer Protection (E-Commerce) Rules 2020 require marketplaces to show total price and break-ups. If confirmed, a label-OCR'd unit sale price can be cross-checked against the computed unit price.

## 3. Observation data model [RECOMMEND]

The acquisition model already has most fields (`acquisition/models.PriceObservation`: selling_price, mrp, discount_percent, availability, location.pin_code, observed_at, currency). The **database** table `price_observation` (`database/models.py:185`) lacks them. Align the table with the model:

| Column | Type | Note |
|---|---|---|
| id, product_id | existing | product = canonical variant |
| listing_id | FK → new `retailer_listing` (retailer, listing id, canonical URL, listing title) | replaces free-text `source` for retailer attribution |
| source_id | text, FK-like to registry `source_id` | who authorised the data |
| observation_method | enum: manual_entry, user_submission, invoice, screenshot_ocr, saved_page, official_api, affiliate_feed, open_dataset | |
| selling_price_inr | numeric(10,2) > 0 | existing `price_inr` renamed or kept |
| mrp_inr | numeric(10,2) nullable, ≥ selling price check | new |
| currency | char(3) default INR | |
| pack_count, unit_quantity, unit (g/ml), total_quantity | as observed on the listing | supports multipack |
| unit_price_per_100 | derived, stored with derivation version | existing column |
| availability | enum: in_stock, out_of_stock, unknown | new; default unknown, never inferred |
| pin_code | char(6) nullable | quick commerce prices are location-specific |
| observed_at | timestamptz, **required, user-supplied or source time**, not insert time | existing default `utcnow` should not silently stand in for observation time |
| recorded_at | timestamptz default now | new |
| evidence_status | existing enum | verified / declared / unverified / synthetic |
| proof_ref | text nullable | stored proof file hash/path; personal data redacted |
| recorded_by | text nullable (pseudonymous) | for user submissions |

Indexes: `(product_id, observed_at desc)`, `(listing_id, observed_at desc)`.

## 4. Comparison logic [RECOMMEND, building on `catalog.price_summary`]

1. Only compare offers whose listings are linked to the **same canonical variant** (identity tier 1). Different pack sizes (tier 2) are compared on unit price in a separate "other sizes" block.
2. Freshness: quick commerce prices change daily, so label `current` only if `observed_at` ≤ 72 h and pin code matches the user's (or is shown); 3–30 days = "recent"; older = "historical". Thresholds are a design choice to show the user, not a fact about retailers.
3. Outliers: keep the existing median rule (`< 0.5×` or `> 1.8×` median per-100 price ⇒ "check"), applied per variant.
4. History: per listing, a step chart from observations only — no interpolation and no "lowest ever" claim beyond what was observed.
5. Display per offer: retailer, price, MRP, unit price, pin code, observed date, method, verification badge. "Cheapest" only among `current` offers.
6. MRP sanity: flag `selling_price > mrp` (illegal to charge above MRP in India) as a data error, not a deal.

## 5. What exists vs missing [OBSERVED]

| Capability | Status |
|---|---|
| Dated observations with source text | Exists (`price_observation`, `price_summary`) |
| Unit price per 100 g/ml | Exists |
| Per-retailer latest/lowest/highest, change %, trend | Exists |
| Outlier flag | Exists |
| Category median comparison | Exists (`repo.peer_unit_prices`) |
| MRP stored separately | **Missing** in DB (detected from source text only) |
| Availability, pin code | **Missing** in DB (present in acquisition model) |
| Retailer listing entity | **Missing** |
| Freshness labels | **Missing** (notes say "none of these is a live price", which is honest but coarse) |
| Proof storage for user submissions | **Missing** |
| Affiliate/API adapters | **Missing**; registry already has a disabled `bigbasket` `authorized_feed` placeholder and a disabled `operator_price_file` |

## Sources
Flipkart Affiliate API <https://affiliate.flipkart.com/api-docs/af_prod_ref.html>, glossary <http://affiliate.flipkart.com/api-docs/af_glossary.html> · Amazon Creators API <https://affiliate-program.amazon.com/creatorsapi/docs> · Open Prices <https://prices.openfoodfacts.org/about> · GS1 India DataKart <https://www.gs1india.org/services/datakart> · ONDC <https://www.ondc.org/> · Legal Metrology (Packaged Commodities) Rules, 2011 (Department of Consumer Affairs, <https://consumeraffairs.nic.in/>) — check the current consolidated text before quoting.
