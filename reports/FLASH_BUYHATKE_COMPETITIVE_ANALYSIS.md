# Flash and BuyHatke: competitive functional analysis

**Date:** 21 Nov 2026 · **Scope:** public web pages, app-store listings, published terms, robots.txt and press coverage only. No login, no app install, no private API, no anti-bot bypass. **Status:** research only; nothing in the application was changed.

How to read this report: every statement is tagged with its evidence class.

| Tag | Meaning |
|---|---|
| **[FACT]** | Stated on the company's own public page, store listing, terms, or reputable press, with URL |
| **[OBSERVED]** | I saw it myself on 21 Nov 2026 with an ordinary single request (status codes, page structure) |
| **[INFERENCE]** | My technical reading of facts/observations; plausible, not confirmed |
| **[ASSUMPTION]** | Unverified; listed so it is not mistaken for a fact |
| **[RECOMMEND]** | What this project should build independently |

---

## 1. Flash (flash.co, Flashmonk Private Limited)

### 1.1 Verified public facts

- **[FACT]** Operated by Flashmonk Private Limited, Bangalore (CIN U72900KA2022PTC157982); founded 2022 by former Flipkart SVP Ranjith Boyanapalli; raised USD 12.5 M. Sources: <https://home.flash.co/about-us>, Economic Times 3 Sep 2025 <https://m.economictimes.com/tech/artificial-intelligence/former-flipkart-executive-ranjith-boyanapalli-launches-ai-powered-shopping-assistant/articleshow/123663877.cms>.
- **[FACT]** Pivot: Flash began as a post-purchase order/email tracker ("2 Billion+ emails processed", "60 Million+ orders tracked" on <https://us.flash.co/>) and moved to pre-purchase AI research. Inc42, 3 Feb 2026: <https://inc42.com/startups/flashs-ai-pivot-why-the-blume-backed-startup-went-from-shopping-rewards-to-agentic-commerce>.
- **[FACT]** URL workflow: "Add flash.co/ in front of a product URL to get instant AI breakdown", or paste the URL, or share a reel/link in the app or on WhatsApp. Sources: <https://flash.tech/>, Inc42 (above), Google Play listing <https://play.google.com/store/apps/details?id=com.flashmonk.flash>.
- **[FACT]** Output per product: a "Flash Score" (AI score out of 100), pros/cons, alternatives, and a price comparison "across 15,000+ stores, refreshed on every check" (store listing, Nov 2026). Earlier listings said 8,500+ and 10,000+ stores, so the coverage claim changes over time.
- **[FACT]** Categories emphasised: skincare, haircare, fragrance, oral care, electronics, appliances, baby care, supplements (App Store "What's New", v5.0.0). **Packaged food is not an emphasised category.**
- **[FACT]** Press reports that Flash "uses crawlers and scrapers to collect data from across the internet", including YouTube, Reddit, blogs and Google reviews (Economic Times, above). This is the company's account to the press, not technical documentation.
- **[FACT]** Terms of use (India, last updated 20 Aug 2025): "Flash AI ... extracts product information from shared links"; users "shall not use any automated systems, robots, or similar processes to access or monitor the Platform"; short version: "Use Flash to research, not to resell. Our rankings are AI-generated opinions, not guarantees. Affiliate links never change the order." Sources: <https://flash.tech/terms-and-use.html>, <http://flash.co/terms-of-use>, US terms <https://flash.co/us/terms-of-use>.
- **[FACT]** Revenue signals: affiliate links (terms), a planned paid tier (ET), a rewards/points programme (terms §20).

### 1.2 Directly observed behaviour (21 Nov 2026)

- **[OBSERVED]** `https://flash.co/` returns **HTTP 403** to a plain command-line request. I did not retry with a browser fingerprint or any other workaround. The site is protected against non-browser clients.
- **[OBSERVED]** `https://flash.co/robots.txt` is Cloudflare-managed: `Content-Signal: search=yes,ai-train=no,use=reference` for all agents, and explicit `Disallow: /` for ~30 AI/training crawlers (GPTBot, ClaudeBot, CCBot, Google-Extended, Amazonbot, etc.). The file states the signals are an express reservation of rights under EU Directive 2019/790 Art. 4.
- **[OBSERVED]** A cached rendering of a flash.co page (via a search provider) showed a "Top 16 Products" list: product name, price in USD, a numeric score (e.g. 90, 70), and the store name (Walmart, Ulta Beauty, eBay…). So a list view pairs **one score + one best price + one store** per product.
- **Not observed:** I did not exercise the `flash.co/<url>` prefix flow, the error page for unsupported links, or how variants/pack sizes are shown. Doing so needs a browser session on a site that refuses scripted clients; I left it for a manual check by you in a normal browser if wanted.

### 1.3 Technical inference

- **[INFERENCE]** The prefix trick (`flash.co/https://shop/…`) means the full retailer URL becomes a path on flash.co; the server must parse an embedded URL, normalise it, and resolve it to a product. This is a URL-resolution + identity-resolution pipeline exactly like the one in §3 of `PRODUCT_URL_RESOLUTION_TECHNICAL_RESEARCH.md`.
- **[INFERENCE]** "Refreshed on every check" plus 15,000 stores implies a search/price aggregation layer (shopping-search APIs, affiliate feeds, or crawling); which mix is not public.
- **[INFERENCE]** Flash's strength is review synthesis; its weakness for our domain is that it gives a generic "score", not label-grounded nutrition, ingredient or FSSAI claim checks.

### 1.4 Unverified assumptions

- **[ASSUMPTION]** That Flash resolves variants (size/flavour) correctly. No public evidence either way.
- **[ASSUMPTION]** That Flash prices are location-specific for Indian quick commerce. Not stated.

---

## 2. BuyHatke (buyhatke.com, Buyhatke Internet Pvt Ltd)

### 2.1 Verified public facts

- **[FACT]** Products: price history graph, price-drop alerts ("Watch Price"), cross-store price compare, "Look-A-Like" (similar cheaper items), auto-coupons at checkout, "Spend Lens" (spending across stores), flight/hotel/ride/food/grocery comparison. Sources: <https://buyhatke.com/>, Chrome Web Store <https://chromewebstore.google.com/detail/buyhatke-price-history-tr/ojplmecpdpgccookcobabopnaifgidhf>.
- **[FACT]** URL workflow: "Find best price by adding 'buyhatke.com/' before any product link"; works with Amazon, Flipkart, Myntra, Meesho, Croma, Ajio, Nykaa, Tata Cliq (site banner). Also paste a link into the site/app search.
- **[FACT]** Price history depth: "For every product… you can see the item's price history for 3 months" (Chrome listing); "over the last 90 days" (<https://www.buyhatke.com/price-history-price-tracker>).
- **[FACT]** Grocery compare page is titled "Compare Grocery Prices on Blinkit, Zepto, Instamart & More" (<https://buyhatke.com/grocery-price-comparison>). The comparison itself is rendered client-side; its method is not documented.
- **[FACT]** Revenue: brand ads, Google ads, upcoming "Buyhatke Goodies"; the extension "may use affiliate links for certain stores". BuyHatke states **Amazon blocked its affiliate ID because the extension displayed price graphs on Amazon**, and it chose to keep the features. Source: <https://buyhatke.com/how-we-earn>, <https://buyhatke.com/clarification-on-buyhatke-extension>.
- **[FACT]** Extension terms (effective 1 Dec 2024): the extension collects URLs of pages visited, product searches and results, cart items, and "other product information" on supported merchant sites. Source: <https://buyhatke.com/extension-terms>.
- **[FACT]** Scale claims: 8M+ active users, "100K+ trusted stores", 4.8★ Chrome Web Store (site home, Nov 2026). Earlier page: "100+ stores".

### 2.2 Directly observed behaviour (21 Nov 2026)

- **[OBSERVED]** `https://buyhatke.com/robots.txt`: `Allow: /` for all agents; disallows `/api/`, `/redirect/`, `/webview/`, survey and payment paths; sitemap at `/api/sitemap/sitemap.xml`.
- **[OBSERVED]** Prefix flow: `https://buyhatke.com/https://www.flipkart.com/` answers **HTTP 308** to `https://buyhatke.com/https:/www.flipkart.com` — the double slash is collapsed by the web server. So the server treats the embedded URL as a path and must re-parse a malformed `https:/` scheme. A robust resolver has to tolerate this.
- **[OBSERVED]** One public product page from the sitemap (`/myntra-roadster-men-uv-protected-rectangle-sunglass-price-in-india-111-10335675`), single request:
  - URL pattern: `<store>-<slug>-price-in-india-<storeId>-<storeProductId>`; the title repeats `111_10335675` (store 111 = Myntra; 10335675 = Myntra's own product ID). **BuyHatke's identity key is (store ID, retailer product ID)**, not GTIN.
  - `<link rel="canonical">` and `og:url` both point at the clean BuyHatke URL; `og:image` is the retailer's own CDN image (hot-linked, not re-hosted).
  - JSON-LD present: only `BreadcrumbList`. **No `schema.org/Product` or `Offer` markup.**
  - Visible: rating 4.2 (1.4K), current price ₹497, struck-through ₹1,999, "75% OFF", "Buy on Myntra", and "Compare 5 Available Prices": Myntra ₹372 "25% Cheaper", Flipkart ₹419 "16% Cheaper", Myntra ₹497, Flipkart ₹499, Flipkart ₹573, each with "Free delivery".
  - **No visible observation timestamp** next to the prices in the server-rendered text; the history chart is drawn client-side.
- **Not observed:** grocery compare results, pin-code handling, unsupported-URL error page. These need an interactive session.

### 2.3 Technical inference

- **[INFERENCE]** "Compare 5 Available Prices" lists the same store twice (Myntra ₹372 and ₹497), so the compare list is **listings/offers**, not stores; different sellers or size variants of a near-identical item are grouped. That grouping is a "probable match / look-alike" tier, not exact identity. For apparel this is tolerable; for packaged food it would mix pack sizes and flavours.
- **[INFERENCE]** The extension sees prices as the user browses (terms §3), which is a crowd-sourced observation channel: price history can be built from users' own page views, not only from server crawling.
- **[INFERENCE]** "X% Cheaper" compares absolute prices; there is no unit-price (₹/100 g) normalisation visible. For groceries this is the main gap a food-focused tool can fill.

### 2.4 Unverified assumptions

- **[ASSUMPTION]** That BuyHatke's grocery compare is pin-code aware.
- **[ASSUMPTION]** That BuyHatke has data agreements with any quick-commerce platform. Nothing public says so.

---

## 3. Feature comparison (against this project)

| Capability | Flash | BuyHatke | This project today | Evidence |
|---|---|---|---|---|
| Paste / prefix a product URL | Yes (`flash.co/`) | Yes (`buyhatke.com/`) | Yes, paste URL in Analyse (`/api/analyze-url`, `/api/product-candidates/from-url`) | Facts §1.1, §2.1; `src/api/main.py:284,380` |
| Share from social reels | Yes | No | No | Fact |
| Product identity key | Not public | (store ID, retailer product ID) | `external_product_id` = `url:<sha>` / `off:<code>`; GTIN validated | Observed §2.2; `src/database/models.py:50` |
| GTIN / barcode identity | Not public | Not visible | Yes (check digit, OFF lookup) | `src/acquisition/validation.py:13` |
| Variant / pack-size handling | Not public | Mixed listings in compare | Pack size parsed, multipack column, identity conflicts flagged | `normalise/units.py`, `product_url.py:269` |
| Cross-store price compare | Yes, 15k stores claimed | Yes | Yes, but only from recorded observations | `src/catalog.py:323` |
| Unit price (₹/100 g) | Not visible | Not visible | **Yes** | `catalog.py` `price_per_100` |
| Price history | Not stated | 90 days | Per-retailer first/last change from observations | `catalog.py` |
| Price timestamp shown | Not observed | Not visible | **Yes**, every observation dated with source | `catalog.py` notes |
| Price-drop alerts | Planned ("coming soon") | Yes | No | Facts |
| Alternatives | Yes (score-ranked) | Look-A-Like (visual/price) | Yes, nutrition-based (`/alternatives`) | `src/recommend/` |
| Review synthesis | Core feature | Rating only | No | — |
| Nutrition / ingredient / claim analysis | Ingredient breakdowns for beauty | No | **Core feature** (FSSAI claims, Nutri-Score, INS additives) | `src/analyse/` |
| Provenance per field | Not public | No | **Yes** (`field_evidence`, `FieldProvenance`) | `acquisition/models.py:52` |
| Source authorization registry | Not public | Not public | **Yes**, fail-closed | `acquisition/registry.py` |

---

## 4. Recommended independent implementation [RECOMMEND]

1. **Do not copy either product's model.** Both lean on wide crawling, browser-extension data capture or affiliate economics that are out of scope and partly in tension with retailer terms (see `SOURCE_AUTHORIZATION_AND_COMPLIANCE_REGISTER.md`).
2. **Borrow the user-facing ideas that are compliant:**
   - one-box "paste any product link" with friendly handling of malformed/embedded URLs (BuyHatke's `https:/` collapse shows why);
   - a stable, canonical product page per resolved product (BuyHatke's canonical URL keyed by retailer product ID);
   - a compare list with a clear "% cheaper" cue — but **per 100 g/ml** and **with observation date and source**, which neither competitor shows;
   - explicit tiers: "exact same product" vs "similar / alternative" (BuyHatke blurs them).
3. **Differentiate on what they lack:** label-grounded food intelligence, unit-price normalisation, honest freshness labels ("price seen 3 days ago at Blinkit, pin 110001, entered by you"), and field-level provenance.
4. **Optional, compliant analogue of BuyHatke's crowd data:** user-submitted price observations with proof (screenshot/receipt), modelled on Open Prices (ODbL), rather than an extension that harvests browsing.

## Sources

Flash: <https://home.flash.co/about-us> · <https://flash.tech/> · <https://flash.tech/terms-and-use.html> · <http://flash.co/terms-of-use> · <https://flash.co/us/terms-of-use> · <https://flash.co/robots.txt> · <https://play.google.com/store/apps/details?id=com.flashmonk.flash> · <https://apps.apple.com/in/app/flash-co-ai-shopping-app/id6444209029> · <https://inc42.com/startups/flashs-ai-pivot-why-the-blume-backed-startup-went-from-shopping-rewards-to-agentic-commerce> · <https://m.economictimes.com/tech/artificial-intelligence/former-flipkart-executive-ranjith-boyanapalli-launches-ai-powered-shopping-assistant/articleshow/123663877.cms>

BuyHatke: <https://buyhatke.com/> · <https://buyhatke.com/how-we-earn> · <https://buyhatke.com/what-we-do> · <https://buyhatke.com/clarification-on-buyhatke-extension> · <https://buyhatke.com/extension-terms> · <https://buyhatke.com/grocery-price-comparison> · <https://buyhatke.com/robots.txt> · <https://www.buyhatke.com/price-history-price-tracker> · <https://chromewebstore.google.com/detail/buyhatke-price-history-tr/ojplmecpdpgccookcobabopnaifgidhf>
