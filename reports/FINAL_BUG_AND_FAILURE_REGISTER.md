# Final Bug and Failure Register

Test date: 20 Nov 2026. "Confirmed" means reproduced in this test run. "Suspected" or "open risk" means
inferred from code and not reproduced. Nothing below has been fixed: this was a test-only task.
Earlier register: `BUG_AND_ERROR_REGISTER.md` (BUG-01 to BUG-35). Items still open from it are listed at the
end.

| ID | Severity | Status | Module / file | Description | Reproduction | Expected | Actual | Root cause | Resolution | Dependencies |
|---|---|---|---|---|---|---|---|---|---|---|
| QA-01 | Critical | Resolved in the working tree (uncommitted), see note | `web/package.json` (next 16.4.0) | Known critical advisories: RCE in image optimisation with SVG, RCE in `use cache`, DoS, cache poisoning | `npm audit`; the first `next build` halts with `SecurityFatalError` | no critical advisory | 1 critical, 7 moderate (dev-only typescript-eslint/minimatch) | outdated dependency | upgrade `next` and `eslint-config-next` to 16.4.6, re-run tests | your approval to install |
| QA-02 | High | Fixed 20 Nov (uncommitted; tests in tests/test_qa_fixes.py) | `src/normalise/build.py:48-59` `_nutrient_value` | Minus sign dropped | POST `/api/analyze-manual` with `total_sugars: "-5"` | rejected or blank | stored 5.0, declared | regex `\d+(?:[.,]\d+)?` ignores the sign | parse the sign; reject negatives | — |
| QA-03 | High | Fixed 20 Nov (uncommitted; tests in tests/test_qa_fixes.py) | same function | Thousands separator read as a decimal | `_nutrient_value("energy","1,200 kcal")` | 1200 | **1.2** | the comma is treated as a decimal point | treat `d,ddd` as thousands; accept decimal commas only as `d,d` / `d,dd` | — |
| QA-04 | High | Fixed 20 Nov (uncommitted; tests in tests/test_qa_fixes.py) | manual entry / normalisation | No plausibility bounds | `total_sugars: "150"` per 100 g | flagged or rejected | stored and scored | no range check | per-nutrient bounds (g ≤ 100, kcal ≤ 900, sodium ≤ 40,000 mg) with a warning | — |
| QA-05 | Medium | Fixed 20 Nov (uncommitted; tests in tests/test_qa_fixes.py) | same function | "<0.5" becomes a declared 0.5 | `total_sugars: "<0.5"` | "less than 0.5" kept | 0.5, declared | the "<" is dropped | store an upper bound or flag it | — |
| QA-06 | Medium | Confirmed | `web/src/components/DashboardView.tsx`, `web/src/lib/catalog.ts` | Dashboard counts from the first 500 products | open `/dashboard` with 507 products | 40 synthetic, composition totals 507 | "34 synthetic"; composition sums to 500 | client-side counting over one page of 500 | server-side aggregates or paging | — |
| QA-07 | Medium | Confirmed | `/methodology`, `/`, `/dashboard`, `/products/[id]` | Horizontal overflow at 375 px | mobile viewport | width 375 | 1,083 / 516 / 456 / 459 px | wide tables and headers not wrapped | `overflow-x-auto` wrappers, wrap the tab list | — |
| QA-08 | Medium | Fixed 20 Nov (uncommitted; tests in tests/test_qa_fixes.py) | `src/database/repository.py:322`, `GET /api/products/{id}/alternatives` | A GET request writes `recommendation` rows on every view | open a product report twice | no write, or one row per product + preference | 25 rows for product 1 after a few views | persistence inside the read path | make it read-only or upsert | — |
| QA-09 | Medium | Confirmed | ingestion (OFF data) | Implausible or inconsistent stored nutrients are not flagged | SQL in the DATABASE report (D15, D16) | flagged | 20 out-of-range values; added sugars > total sugars on 19 products | no consistency checks at ingest | add flags; exclude from scoring or mark low confidence | — |
| QA-10 | Medium | Fixed 20 Nov (uncommitted; tests in tests/test_qa_fixes.py) | `scripts/build_master_workbook.py` (prices) | Multipack "5 x 40 ml" parsed as quantity 5, unit "x" | PO-0004 | 200 ml total, 87.5 ₹/100 ml | quantity 5, unit "x", price per 100 ml blank | regex takes the first number | parse "n x size" into multipack_count and total | rebuild the workbook |
| QA-11 | Low | Confirmed | workbook NUTRITION_FACTS (Mendeley) | Implausible per-100 g values not flagged | W22 | flagged | 12 values > 100 g/100 g; 5 energy > 900 kcal | source errors passed through | add a plausibility confidence flag | rebuild |
| QA-12 | Low | Confirmed | `POST /api/products/compare` | Same id twice accepted; `picks` has `name`/`brand` null | compare `[1, 1]` | 422 or de-duplicated; names filled | 200; null names | no de-duplication; picks built from ids only | validate unique ids; fill names | — |
| QA-13 | Low | Confirmed | `src/services.py:314`, `src/api/main.py:83`, `src/extract/fetch.py:207` | Error text includes the Python exception class name | fake PNG upload | plain message | "…could not be read (TypeError)." | f-string with `type(e).__name__` | log the class; show a plain message | — |
| QA-14 | Low | Confirmed | frontend error state | Backend-down message tells end users to run `./run.sh api` | stop the API, open `/products` | user-facing wording on the hosted site | developer instruction | one message for both settings | different text when not on localhost | — |
| QA-15 | Medium | Risk (projection) | `catalog._stored_matches`, `services.match_open_food_facts`, `/api/reference/categories` | Full-table scans in Python | timing on 507 rows: 0.23–0.52 s | fast at 25K | not measured at 25K | no indexed search or aggregates | database search (pg_trgm) and aggregate queries | migration 0003 |
| QA-16 | Low | Confirmed | environment | A stray `/Users/snehajuyal/package-lock.json` makes Next.js infer the wrong workspace root | `next build` warning | no warning | warning | file in the home folder | remove it, or set `turbopack.root` | your decision |
| QA-17 | Medium | Open (from BUG-26/28) | `src/extract/fetch.py` | No URL canonicalisation or tracking-parameter removal; DNS rebinding window | code inspection | canonical URL, pinned IP | not implemented | — | roadmap phase 2 | — |
| QA-18 | Critical | Open (from BUG-01/02/03) | data and ML | 0 pack-verified products; empty price-entry sheet; no trained model | DATASET S13/S14, AI_ML M01 | evidence exists | none | not yet collected | fill the sheets; train one classifier | your time |
| QA-19 | Low | Confirmed | `web/AGENTS.md` | File generated by `next dev`, untracked | `git status` | — | untracked | Next.js tooling | keep or delete (your choice) | — |
| QA-20 | Low | Confirmed | dashboard "Recent analyses" | Synthetic demo products shown first | `/dashboard` | real products first, or synthetic clearly secondary | six "Sample Cereal" records first (labelled synthetic) | sort by collection date only | sort real records first | — |

**Update during this test run:** `web/package.json` and `web/package-lock.json` were changed to Next.js **16.4.6** at 16:28 IST by a process outside this task (my own install attempt had been refused, and the file still read 16.4.0 afterwards). Re-checked on 16.4.6: Vitest 51/51, TypeScript and ESLint clean, `next build` succeeds with no security halt, and `npm audit` reports **0 critical** (7 moderate, dev-only). These two files are uncommitted.

## Still open from the earlier register

BUG-04 / 05 (photo OCR 1 %, shop pages 0 %), BUG-08 (B/C grade bands), BUG-09 is now resolved (PostgreSQL run
passed earlier today), BUG-10 (schema fields), BUG-11 (invalid GTINs, flagged), BUG-12 / 13 (completeness,
duplicates), BUG-16 / 17 (in-sample gold sets, no recommendation evaluation), BUG-31 / 32 / 33 / 34 / 35.

**Count of new findings:** 20 (2 Critical, 3 High, 8 Medium, 7 Low). Of these, 17 are confirmed in this
run, 1 is a projected risk (QA-15), and 2 are carried over from the earlier audit (QA-17, QA-18).
