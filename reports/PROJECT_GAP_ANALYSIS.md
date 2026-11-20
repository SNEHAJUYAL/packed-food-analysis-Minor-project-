# Project Gap Analysis

Audit date: 20 Nov 2026. "Implemented" means code exists and tests pass; "Validated" means measured on
real data. Issue IDs refer to `reports/BUG_AND_ERROR_REGISTER.md`.

| Area | Planned | Implemented (evidence) | Validated on real data? | Gap | Priority | Issues |
|---|---|---|---|---|---|---|
| Web application | Next.js consumer app: analyse, report, compare, alternatives, products, dashboard, insights, methodology | Yes: `web/src/app/*` (10 routes), 35 components; 50 Vitest tests pass; tsc and ESLint clean | No live run in this audit (app not running) | End-to-end demo run and usability test | High | BUG-23 |
| Backend API | FastAPI with analysis, products, compare, alternatives, prices, ask, health | Yes: 16 routes in `src/api/main.py`; every route used by `web/src/lib/api.ts` exists | Through tests only (SQLite) | PostgreSQL test run; live contract check | High | BUG-09, BUG-23 |
| Database | PostgreSQL schema with migrations | Yes: 11 tables, Alembic head `0002`, `alembic check` clean, local DB reachable | Yes (counts in this audit) | Licence, verification, quality, retailer/location fields | High | BUG-10 |
| Product acquisition | URL-first with source authorisation | Yes: `src/acquisition/registry.py` (OFF the only enabled external source), SSRF-safe fetcher | 12 real pages: 5 blocked (403), 0 % nutrient accuracy | Realistic source coverage; honest reporting | High | BUG-05 |
| Photo / multimodal input | Read pack photos | Yes: Tesseract OCR path, optional Claude vision | 57 photos: accuracy 1 %, coverage 3 % | Accuracy far too low to claim | High | BUG-04 |
| Data engineering | Clean, deduplicate, normalise, provenance | Units and evidence labels yes (`src/normalise/units.py`, five evidence labels); duplicates flagged in candidates | Partly | GTIN validator, duplicate rules, licence column, reproducible ~3.5K build | High | BUG-11–15 |
| Dataset | 25K–50K records | 466 real + 40 synthetic in DB; ~85 candidates | 0 verified | Reproducible in-scope set; pack-verified subset | Critical | BUG-01 |
| AI/ML | Trained, evaluated components | None trained (TF-IDF fitted per request, fuzzy matching, OCR, external LLMs) | n/a | One properly evaluated model | Critical | BUG-03 |
| Nutrition intelligence | Category-specific explainable scoring | Yes: `src/score/*`, `config/scoring.json`, `category_weights.csv` | ρ 0.737 vs Nutri-Score (n 1,712); biscuits ρ 0.50; balanced accuracy 43 % | Held-out validation; grade bands; one headline figure | High | BUG-07, BUG-08 |
| Claim analysis | Evidence-backed claim checks | Yes: 18 FSSAI rules, `src/analyse/claims.py` | 22 hand cases only (circular) | Blind real claim set | Medium | BUG-16 |
| Price intelligence | Authorised, timestamped prices | Loader and sheet exist (`database/prices.py`, `scripts/load_market_prices.py`) | 21 invoice lines; everything else unverified or synthetic | Real dated observations | Critical (for prices) | BUG-02, BUG-14 |
| Product matching | Exact variant and pack-size verification | Fuzzy matching (rapidfuzz cutoff 85) | Synthetic only | Real match evaluation from pack-check | Medium | BUG-01 |
| Recommendations | Relevant, explainable alternatives | Yes, same-shop preference and reasons | Not evaluated | Relevance judgements and metrics | Medium | BUG-17 |
| AI answers | Free LLM answers | Gemini (search-grounded) and Groq in `src/answer.py` | Mocked tests | Hosted Gemini broken; provider order | High / Low | BUG-06, BUG-20 |
| Power BI | 5 dashboards | Nothing | — | Export layer, model, measures | Future (next phases) | BUG-24 |
| Quality assurance | Integration and acceptance tests | 257 Python + 50 web unit/integration tests | Not on PostgreSQL; not end to end | Postgres run, acceptance run | High | BUG-09, BUG-23 |
| Documentation | Consolidated final docs | 31 docs, 40+ reports | — | Contradictory metrics, stale counts, many overlapping reports | Medium | BUG-07, BUG-21 |
| Version control | Clean history | 5 modified + 13 untracked files | — | Commit evaluation and image work | Medium | BUG-18 |

## Biggest deficiencies

1. **No verified data** (0 pack-checked products).
2. **No real prices** beyond 21 invoice lines.
3. **No trained model.**
4. **Real-world extraction is weak** (photos 1 %, shop pages 0 % for nutrients), while fixture results look
   strong.
5. **Integration evidence is test-only** (SQLite, no live run).

## Addendum: intended URL pipeline vs what exists

| Stage | Exists? | Where | Gap |
|---|---|---|---|
| `validate_url()` | Yes | `src/extract/fetch.py:118` (scheme, credentials, ports, localhost, private/link-local/reserved IPs, IPv4-mapped IPv6) and `src/acquisition/product_url.py:98` (syntax only, before policy) | DNS rebinding (BUG-26) |
| `resolve_redirects()` | Yes | `safe_get`: manual redirects, re-validated each hop, host allowlist for registered sources, `MAX_REDIRECTS` (loop-safe) | none found |
| `canonicalize_url()` | No (only `rel=canonical` for saved pages, `services.py:193`) | — | BUG-28 |
| `extract_product_identifier()` | Partial | OFF barcode regex in `analyze_url` | no retailer listing IDs |
| `extract_product_data()` | Yes | JSON-LD, HTML, optional LLM | weak on real pages (BUG-05) |
| `resolve_product_identity()` | Partial | fuzzy OFF match, reference only | no exact/probable classes (BUG-29) |
| `generate_purchase_link()` | No | — | not implemented |
| Source authorisation | Yes | registry: OFF enabled; BigBasket disabled; workbook import enabled offline | unregistered retailers still fetched by Analyse (BUG-25) |
| robots.txt, pacing, size and time limits | Yes | `fetch.py` | — |

## Addendum: UI states

Loading, error and empty states are implemented centrally (`web/src/components/ui.tsx`) and used across 13
components; `ServiceStatus.tsx` says when the API or DB is down. Accessibility has not been tested (BUG-35).
Responsive layout has a mobile screenshot (`docs/screenshots/10_mobile_report.png`) but no automated check.
