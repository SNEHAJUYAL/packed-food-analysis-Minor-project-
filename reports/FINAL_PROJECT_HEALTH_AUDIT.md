# Final Project Health Audit

Project: AI-Based Multimodal Packaged Food Analysis and Consumer Decision Support System.
Folder: `/Users/snehajuyal/Downloads/minor project` (remote `github.com/SNEHAJUYAL/packed-food-analysis-Minor-project-`),
commit `96f15c9` plus uncommitted changes. Audit date: 20 Nov 2026.

Method: read-only. Code, tests, database and datasets were inspected; existing tests, type check and lint
were run; the local database was queried with SELECTs and `alembic check`. Nothing was installed, migrated,
trained, scraped, committed or deployed. The PackSense India dataset card was read; no data was downloaded.
`.env` values were not read into this report (only whether each key is set).

Companion reports: `PROJECT_GAP_ANALYSIS.md`, `DATASET_50K_FEASIBILITY_REPORT.md`,
`AI_ML_IMPLEMENTATION_AUDIT.md`, `POWER_BI_READINESS_REPORT.md`, `BUG_AND_ERROR_REGISTER.md`,
`PRIORITIZED_IMPLEMENTATION_ROADMAP.md`.

## 1. Overall readiness

**The software is in good shape; the evidence behind it is not.** The code base is clean (all tests pass,
type check and lint clean, migrations consistent with models, no import errors) and the design is careful
about provenance and missing data. What is missing is real-world validation: no product is pack-verified,
there are almost no real prices, no model is trained, and real-world photo and shop-page extraction perform
very poorly when measured.

| Dimension | Rating | Basis |
|---|---|---|
| Code health | Good | 257 Python + 50 web tests pass; tsc/ESLint clean; 0 import failures; `alembic check` clean |
| Runtime integration | Unverified | API and web were not running; DB tests ran on SQLite only |
| Data foundation | Weak | 466 real (unverified) + 40 synthetic products; 0 verified |
| AI/ML | Not started (as ML) | Rule-based throughout; no trained model |
| Real-world extraction | Poor | Photos 1 % accuracy; shop pages 0 % nutrients |
| Price intelligence | Blocked | 21 invoice lines; price entry sheet empty |
| Power BI | Not started | No artefacts; DB schema maps well to a star schema |
| Documentation | Plentiful but inconsistent | conflicting Nutri-Score figures; stale counts |

## 2. Repository inventory

| Area | What exists |
|---|---|
| Frontend | Next.js 16.4 / React 19.3 / TypeScript 5.9; routes `/`, `analyze`, `products`, `compare`, `alternatives`, `dashboard`, `insights`, `methodology`; 35 components; API client `web/src/lib/api.ts` |
| Backend | FastAPI `src/api/main.py`, 16 routes; services `src/services.py`, `src/catalog.py`, `src/answer.py` |
| Database | SQLAlchemy models `src/database/models.py`; Alembic `0001_normalised_schema`, `0002_site_and_upload_sources` |
| Acquisition | `src/acquisition/` (registry, provenance models, validation, URL candidates, workbook importer); `src/extract/` (SSRF-safe fetch, JSON-LD, HTML, OCR, LLM fallback) |
| Normalisation | `src/normalise/` (units, ingredients, product builder, OFF matcher) |
| Analysis and scoring | `src/analyse/` (nutrition, ingredients, transparency, claims, value, FOP warning), `src/score/`, `config/scoring.json`, `data/reference/*.csv` |
| Recommendations | `src/recommend/` (TF-IDF kNN similarity, ranker, alternatives, explanations) |
| Evaluation | `src/evaluation/` incl. untracked `fdi_eval.py`; results in `reports/fdi_eval_results.md/json`, `reports/evaluation_results.json` |
| Tests | 24 Python test files, 8 web test files |
| Deployment | Dockerfile, docker-compose, Vercel (web + API projects), Render, Neon |
| Docs | 31 files in `docs/`, ~40 earlier reports in `reports/` |

## 3. Runtime checks

| Check | Result |
|---|---|
| Python 3.13.9 venv, key packages (FastAPI 0.163, Pydantic 2.14, SQLAlchemy 2.1, scikit-learn 1.9, pandas 3.1, google-genai 3.4) | present; `pyproject.toml` requires ≥ 3.11 |
| Node 24.7.0 | satisfies `engines` |
| `pytest` | 257 passed, 0 skipped |
| `vitest` | 50 passed |
| `tsc --noEmit`, `eslint .` | clean |
| PostgreSQL connectivity (`fdi` role, `localhost:5432`) | OK, migration head 0002 |
| `/api/health`, `localhost:3000` | not running at audit time |
| Environment variables | `.env` has `DATABASE_URL`, `GROQ_API_KEY`, `GEMINI_API_KEY` set; `ANTHROPIC_API_KEY` empty; `.env` is git-ignored. `.env.example` lists `GEMINI_MODEL`, which `.env` lacks (falls back to the code default) |
| Frontend/backend contract | every path called by `web/src/lib/api.ts` has a FastAPI route |
| Hosted API bundle | `api/requirements.txt` lacks `google-genai` and `pytesseract` (BUG-06) |

## 4. Critical errors and blockers

1. **BUG-01** No pack-verified products.
2. **BUG-02** No authorised, timestamped retailer prices (price sheet empty; workbook prices one day,
   unverified; DB prices synthetic).
3. **BUG-03** No trained ML model.

High: photo OCR 1 % (BUG-04), shop-page nutrients 0 % (BUG-05), hosted Gemini broken (BUG-06),
conflicting Nutri-Score figures (BUG-07), weak middle-grade agreement (BUG-08), no PostgreSQL test run
(BUG-09), schema lacks licence/verification/retailer fields (BUG-10).

## 5. Implemented vs planned

See `PROJECT_GAP_ANALYSIS.md`. In short: the consumer app, API, database, rule-based scoring, claim
checks, provenance labels and alternatives are implemented. Trained ML, verified data, real prices,
recommendation evaluation and Power BI are not.

## 6. Dataset

466 real OFF-India products (6 invalid GTINs), 40 synthetic, ~85 team candidates, 0 verified. PackSense
India (25,209 rows) is a copy of OFF data without ingredients, so it is a cross-check, not new data. 50K
independent records is not feasible; a ~3.5K in-scope scoring set plus a 150–200 verified subset is.
Details: `DATASET_50K_FEASIBILITY_REPORT.md`.

## 7. AI/ML

All components are rules, unsupervised similarity, fuzzy matching, pre-trained OCR or external LLMs. The
smallest credible addition is one category classifier trained on a brand-grouped split with the keyword
rules as baseline. Details: `AI_ML_IMPLEMENTATION_AUDIT.md`.

## 8. Power BI

Dashboards 1, 2 and 5 (data-quality part) can be built from today's database once an export layer exists;
dashboard 3 partly; dashboard 4 needs real prices. Details: `POWER_BI_READINESS_REPORT.md`.

## 9. Next task

Task 2: application stabilisation and integration evidence, with manual pack-check and price collection
starting in parallel. Details: `PRIORITIZED_IMPLEMENTATION_ROADMAP.md`.

## 10. Addendum (expanded brief, sole developer)

All owners are now Sneha. New findings BUG-25 to BUG-35 (URL policy for unregistered retailers, DNS
rebinding risk, proxy setting, no URL canonicalisation, no exact/probable match classes, full-table scans,
5-category CHECK and missing indexes for 50K scale, in-memory rate limit, prototype thresholds, missing
whole-wheat/multigrain claim rules, accessibility). The dataset report now covers Mendeley (852 products),
INDB and the label-variant set; Shelfpedia and OpenMRP could not be found.

### Implementation status summary

| Status | Items |
|---|---|
| Functional (tested) | URL fetch with SSRF checks, robots and limits; JSON-LD/HTML extraction; manual entry; saved-page upload; unit normalisation with evidence labels; rule-based nutrition, ingredient, transparency, claim and value scores; alternatives; compare; API; DB with migrations; web UI with loading/error/empty states |
| Partial | Photo OCR (works, 1 % accurate); OFF matching (fuzzy only); price comparison (code yes, data no); category-specific scoring (weights only) |
| Prototype | thresholds (UK FSA placeholders, energy TODO), FOP warnings (all TODO), allergen and INS tables (seed_verify) |
| Planned, not implemented | trained ML model, URL canonicalisation, purchase links, exact-match classes, Power BI, recommendation evaluation |
| Broken | hosted Gemini (missing library) |

### Commands executed (all read-only)

`git status`, `git log`, `git diff --stat`; `pytest -q -p no:cacheprovider` (257 passed); `vitest run`
(50 passed); `tsc --noEmit` (clean); `eslint .` (clean); module import sweep (0 failures); `alembic check`
(no drift); `psql` SELECTs on counts, schema, indexes and constraints; `curl` to `localhost:8000/api/health`
and `localhost:3000` (both down); pandas profiling of every dataset file; GTIN check-digit script (in the
session scratchpad, not the repo); `curl` of the PackSense dataset card and metadata. Not executed:
`next build` (would overwrite `web/.next`), PostgreSQL-backed tests (needs a separate test DB).

### Files changed by the audit

Only the seven reports in `reports/`. No code, data, schema or configuration changed.
