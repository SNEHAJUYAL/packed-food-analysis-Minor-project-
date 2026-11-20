# Prioritized Implementation Roadmap (sole developer)

Audit date: 20 Nov 2026. Sneha is the only developer, so phases run one after another, apart from manual
evidence collection (pack checks and prices), which runs in the background from day one because it has the
longest lead time. Issue IDs refer to `reports/BUG_AND_ERROR_REGISTER.md`. Effort is in working days for
one person and is an estimate.

## Critical path

Phase 1 → (evidence collection in background) → 3 → 4 → 5 → 6 → 11 → 12 → 13 → 14.
The verified subset (Phase 3 background work) gates honest validation in Phases 5–7, and real prices gate
the price page in Phase 11.

## Phases

| # | Phase | Objective | Prerequisites | Tasks | Output | Acceptance criteria | Risks | Effort | Priority |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Repository stabilisation | Reliable base and honest numbers | none | Commit the open evaluation/image work on a branch; run DB tests on a separate PostgreSQL test DB; fix hosted Gemini (BUG-06); hosted photo-upload message; `trust_env=False` (BUG-27); one Nutri-Score figure in docs (BUG-07, BUG-21); live demo run (BUG-23) | Stable branch, test logs | All tests pass on SQLite and PostgreSQL; demo recorded; no conflicting figures | parallel helpers editing the same files | 2 | Critical |
| 2 | URL acquisition and extraction | Safe, predictable URL handling | 1 | Decide BUG-25 (retailer policy); `canonicalize_url()` (BUG-28); DNS pinning (BUG-26); retailer-ID extraction where public | Updated fetch pipeline + tests | Tests for tracking params, rebinding, blocked retailers | over-engineering | 2 | High |
| 3 | Dataset cleaning and consolidation | Clean in-scope set | 1 | GTIN check-digit flag (BUG-11); duplicate review (BUG-13); ranges and multipacks (BUG-14); out-of-scope flag (BUG-15); **start pack-check and price entry (BUG-01, BUG-02)** | Data-quality report | Report per field and category; no zero-filled nutrients | manual work slips | 3 (+ background) | Critical |
| 4 | Legitimate expansion | ~3.5K in-scope, ~25K catalogue | 3 | Reproducible OFF export build; PackSense as cross-check only; Mendeley 852 after licence check and de-duplication | Versioned dataset + manifest | Rebuild script reproduces counts; overlap report | licence unclear (Mendeley) | 3 | High |
| 5 | Product identity resolution | Exact vs probable vs different vs alternative | 3 | Match classes using barcode, brand, variant, pack size (BUG-29); evaluate on the pack-check set | Matcher + evaluation | Precision of "exact" ≥ 0.95 on verified pairs | few verified pairs | 2 | High |
| 6 | ML dataset and model | One properly evaluated model | 4 | Category classifier: labels, brand-grouped split, keyword baseline, macro-F1, confusion matrix (BUG-03) | Model artefact + report | Test macro-F1 vs baseline reported once | label noise from OFF | 4 | Critical |
| 7 | Nutrition and ingredient intelligence | Defensible scoring | 4 | Held-out Nutri-Score validation (BUG-08); placeholder labelling (BUG-33); whole wheat / multigrain claims (BUG-34); blind gold sets (BUG-16) | Validation report | Category ρ with CIs on the test split | tuning on test data | 3 | High |
| 8 | Recommendation system | Measured alternatives | 5, 7 | Relevance judgements for ~30 products; Precision@3, NDCG@5 (BUG-17); pack-size compatibility tests | Evaluation report | Metrics with n | single judge bias | 2 | Medium |
| 9 | Frontend and backend integration | Whole journey works | 2, 5, 7 | Wire match classes and model outputs into reports; accessibility pass (BUG-35) | Updated UI | No serious axe issues; e2e journey passes | regressions | 3 | High |
| 10 | PostgreSQL integration | Scale to 25K | 4 | Migration 0003: catalogue category, barcode/name indexes, price uniqueness, retailer/location (BUG-10, BUG-30, BUG-31) | Migration + perf check | Search < 300 ms at 25K rows; migration tested on a copy | data migration mistakes | 2 | High |
| 11 | Power BI | 5 pages | 3, 6, 10 | Export views per star schema; DAX measures checked against SQL; price page only with real data | `.pbix` + exports | Every measure has a matching SQL check | missing price data | 4 | High |
| 12 | End-to-end testing | Acceptance evidence | 9, 11 | Acceptance run from one real URL to a dashboard insight; failure-path tests | Test report | All acceptance cases pass | — | 2 | High |
| 13 | Documentation and research report | One consistent account | 12 | Consolidate docs; limitations and licences | Final report | No conflicting numbers | — | 3 | Medium |
| 14 | Demonstration | Rehearsed demo | 13 | Script, screenshots, fallback paths | Demo | Two dry runs | live sites blocking | 1 | Medium |

Total ≈ 36 working days plus the background evidence collection.

## What not to do

* Do not reach 50K by adding PackSense on top of OFF or by mixing in synthetic rows.
* Do not scrape retailer sites or buy scraped datasets.
* Do not call the rule-based scoring ML.
* Do not tune scoring on the products used to report agreement.

## Single most important next task

**Phase 1: repository stabilisation.** Approved by Sneha on 20 Nov 2026 and started the same day.
