# Backend and API Test Report

Test date: 20 Nov 2026 · branch `audit-stabilisation-and-data-warehouse` (commit `ed9f916`). Test-only: no
source code was changed.

## Scope

All 16 FastAPI routes in `src/api/main.py`: health, reference, products (list, detail, prices, alternatives,
compare, search, import-off), analysis (analyze-url, analyze-upload, analyze-manual, product-candidates),
ask, and prices POST.

## Methodology

1. Ran the existing backend suite.
2. Ran **62 boundary cases** through FastAPI's TestClient against an **in-memory SQLite database** seeded
   with the 40 synthetic products. Network access was blocked: shop fetches, Open Food Facts search and AI
   providers were replaced by stubs, and an attempted fetch of a Blinkit URL was intercepted, never sent.
   Pages came from `tests/fixtures/`. Script: session scratchpad `api_boundary.py`.
3. Checked **7 value-handling cases** for manual nutrient entry (what is actually stored).
4. Ran **9 read-only GET checks** with timing against the live API on the real `fdi` database (507
   products).
5. Ran 8 comparison and alternative cases (see END_TO_END_WORKFLOW_TEST_REPORT.md).

## Commands executed

```
PYTHONPATH=src .venv/bin/python -m pytest -q -p no:cacheprovider        # 266 passed in 6.1 s
.venv/bin/python -I <scratchpad>/api_boundary.py                         # 63 cases
.venv/bin/python -I <scratchpad>/api_values.py                           # 7 value cases
uvicorn api.main:app --app-dir src --port 8000  +  curl GETs             # 9 live checks
```

Earlier today the same suite also passed on PostgreSQL 18 (`fdi_test`, 266 passed). It was **not** re-run in
this task, because its fixture drops and recreates the test schema, and this task forbids resetting any
database.

## Results: existing suite

| Suite | Result |
|---|---|
| pytest (24 files) | **266 passed**, 0 failed, 0 skipped |

## Results: boundary cases (in-memory database)

| # | Test case | HTTP | Error code | ms | Result |
|---|---|---:|---|---:|---|
| A01 | health | 200 |  | 18 | PASS |
| A02 | list products | 200 |  | 26 | PASS |
| A03 | product id 1 | 200 |  | 7 | PASS |
| A04 | product id 999999 (missing) | 404 | not_found | 3 | PASS |
| A05 | product id 'abc' | 422 | validation_error | 3 | PASS |
| A06 | product id -1 | 404 | not_found | 2 | PASS |
| A07 | alternatives id 1 | 200 |  | 29 | PASS |
| A08 | alternatives bad preference | 422 | validation_error | 2 | PASS |
| A09 | alternatives missing product | 404 | not_found | 3 | PASS |
| A10 | prices id 1 | 200 |  | 4 | PASS |
| A11 | compare 2 products | 200 |  | 6 | PASS |
| A12 | compare 1 product | 422 | validation_error | 4 | PASS |
| A13 | compare 7 products | 422 | validation_error | 3 | PASS |
| A14 | compare missing ids | 404 | not_found | 3 | PASS |
| A15 | compare malformed JSON | 422 | validation_error | 1 | PASS |
| A16 | search q too short | 422 | validation_error | 5 | PASS |
| A17 | search offline 'Sample' | 200 |  | 12 | PASS |
| A18 | reference categories | 200 |  | 10 | PASS |
| A19 | reference methodology | 200 |  | 2 | PASS |
| A20 | analyze-url empty body | 422 | validation_error | 2 | PASS |
| A21 | analyze-url empty string | 422 | validation_error | 2 | PASS |
| A22 | analyze-url not a URL | 422 | invalid_url | 3 | PASS |
| A23 | analyze-url ftp scheme | 400 | blocked_destination | 4 | PASS |
| A24 | analyze-url javascript: | 400 | blocked_destination | 2 | PASS |
| A25 | analyze-url localhost | 400 | blocked_destination | 2 | PASS |
| A26 | analyze-url 127.0.0.1 | 400 | blocked_destination | 2 | PASS |
| A27 | analyze-url cloud metadata 169.254.169.254 | 400 | blocked_destination | 2 | PASS |
| A28 | analyze-url IPv6 loopback | 400 | blocked_destination | 2 | PASS |
| A29 | analyze-url host resolving to 10.x | 400 | blocked_destination | 2 | PASS |
| A30 | analyze-url credentials in URL | 400 | blocked_destination | 3 | PASS |
| A31 | analyze-url odd port | 400 | blocked_destination | 3 | PASS |
| A32 | analyze-url oversized URL (3000 chars) | 422 | validation_error | 2 | PASS |
| A33 | analyze-url fixture cereal_jsonld | 200 |  | 14 | PASS |
| A34 | analyze-url same again (duplicate) | 200 |  | 11 | PASS |
| A35 | analyze-url Blinkit refused → upload advice | 502 | source_fetch_failed | 4 | PASS |
| A36 | analyze-url invalid category | 422 | validation_error | 2 | PASS |
| A37 | candidate preview unregistered shop blocked | 403 | unsupported_source | 3 | PASS |
| A38 | manual: name only | 200 |  | 6 | PASS |
| A39 | manual: empty name | 422 | validation_error | 3 | PASS |
| A40 | manual: whitespace name | 422 | validation_error | 3 | PASS |
| A41 | manual: missing name | 422 | validation_error | 2 | PASS |
| A42 | manual: null name | 422 | validation_error | 2 | PASS |
| A43 | manual: pack size without unit | 422 | validation_error | 2 | PASS |
| A44 | manual: negative pack size | 422 | validation_error | 2 | PASS |
| A45 | manual: invalid unit 'kg' | 422 | validation_error | 2 | PASS |
| A46 | manual: nutrition without basis | 422 | validation_error | 2 | PASS |
| A47 | manual: unknown nutrient | 422 | validation_error | 3 | PASS |
| A48 | manual: non-numeric nutrient 'abc' | 200 |  | 6 | PASS |
| A49 | manual: negative nutrient '-5' | 200 |  | 6 | PASS |
| A50 | manual: sugar 150 g/100 g (impossible) | 200 |  | 4 | PASS |
| A51 | manual: price 0 | 422 | validation_error | 3 | PASS |
| A52 | upload: empty file | 422 | empty_file | 3 | PASS |
| A53 | upload: .exe | 415 | unsupported_type | 2 | PASS |
| A54 | upload: fake .png (text) | 422 | unreadable_image | 1397 | PASS |
| A55 | upload: oversized 20 MB | 413 | too_large | 4 | PASS |
| A56 | upload: saved page fixture | 200 |  | 14 | PASS |
| A57 | upload: missing file field | 422 | validation_error | 3 | PASS |
| A58 | import-off non-numeric barcode | 422 | validation_error | 3 | PASS |
| A59 | prices POST invalid price 0 | 422 | validation_error | 2 | PASS |
| A60 | prices POST unknown product | 404 | not_found | 4 | PASS |
| A61 | unknown route | 404 |  | 2 | PASS |
| A62 | wrong method | 405 |  | 1 | PASS |

All 62 returned the expected status and error code. No response contained a stack trace, SQL text or a
connection string. Error bodies use one shape: `{"detail": {"code", "message"}}`. The exceptions are the
framework 404/405 routes, which use plain `{"detail": "Not Found"}`.

## Results: what manual entry stores (value handling)

| # | Input `total_sugars` (per 100 g) | Stored value | Expected | Result |
|---|---|---|---|---|
| V1 | `12.5` | 12.5, declared | 12.5 | PASS |
| V2 | `12,5` (decimal comma) | 12.5 | 12.5 | PASS |
| V3 | `12 g` | 12.0 | 12.0 | PASS |
| V4 | `abc` | blank + warning "could not parse" | blank | PASS |
| V5 | `-5` | **5.0, declared** | rejected or blank | **FAIL** (sign dropped) |
| V6 | `150` | **150.0, declared, scored** | flagged as impossible (> 100 g/100 g) | **FAIL** |
| V7 | `<0.5` | **0.5, declared** | kept as "less than 0.5" or flagged | **PARTIAL** |

The root cause was confirmed in `src/normalise/build.py:48-59` (`_nutrient_value`). It uses the regex
`\d+(?:[.,]\d+)?`, which drops a minus sign and a "<", and reads a thousands separator as a decimal point.
Direct calls:

| Call | Returns | Correct |
|---|---|---|
| `_nutrient_value("energy", "1,200 kcal")` | **1.2** | 1200 |
| `_nutrient_value("energy", "1,200")` | **1.2** | 1200 |
| `_nutrient_value("total_sugars", "-5")` | **5.0** | invalid |
| `_nutrient_value("sodium", "400")` | None (unit unknown) | None, correct by design |
| `_nutrient_value("energy", "1720 kJ")` | 411.1 kcal | 411.1, correct |

This parser is shared by URL extraction, uploads and manual entry, so "1,200 mg" sodium on a real label
would be stored as 1.2 mg (QA-03).

## Results: live API on the real database (read-only GET, slowest of 3 runs)

| Endpoint | HTTP | Time |
|---|---:|---:|
| `/api/health` | 200 | — (database ok, 507 products) |
| `/api/products?limit=50` | 200 | 0.27 s |
| `/api/products?limit=200&offset=300` | 200 | 0.31 s |
| `/api/products/250` | 200 | 0.03 s |
| `/api/products/250/alternatives` | 200 | 0.01 s |
| `/api/products/250/alternatives?preference=price` | 200 | 0.02 s |
| `/api/reference/categories` | 200 | **0.52 s** |
| `/api/search?q=parle&online=false` | 200 | 0.23 s |
| `POST /api/products/compare` (3 ids) | 200 | 0.02 s |

## Findings

| ID | Severity | Finding |
|---|---|---|
| QA-02 | High | Minus sign dropped in nutrient parsing (V5) |
| QA-03 | High | Thousands separator read as a decimal ("1,200" → 1.2) |
| QA-04 | High | No plausibility bounds on entered nutrients (V6) |
| QA-05 | Medium | "<0.5" stored as a declared 0.5 (V7) |
| QA-08 | Medium | `GET /alternatives` writes recommendation rows on every view (see DATABASE report) |
| QA-12 | Low | Compare accepts the same id twice; `picks` returns `name`/`brand` as null |
| QA-13 | Low | Some errors include the Python exception class name, e.g. "(TypeError)" |
| QA-15 | Medium | `/api/reference/categories` and `/api/products` scan all rows; 0.5 s at 507 rows, likely several seconds at 25K (projection, not measured) |

## Limitations

The PostgreSQL-backed suite was not re-run (see above). `/api/ask` and `/api/products/import-off` were tested
for validation only, because their success paths call external services. The hosted Vercel API was not
tested.

## Recommended action

Fix `_nutrient_value` to handle signs, "<" or "less than", and thousands separators, and add range checks per
nutrient. Add regression tests for V5 to V7 and for "1,200".
