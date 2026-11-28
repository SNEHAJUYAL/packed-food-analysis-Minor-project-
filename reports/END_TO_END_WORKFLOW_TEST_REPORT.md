# End-to-End Workflow Test Report

Test date: 20 Nov 2026 · test-only. Workflows that write data were run against an in-memory database with
stub network access. Read-only parts were run against the live API and the production web build.

| Workflow | Test inputs | Expected | Actual | Failure points | Unavailable | Result |
|---|---|---|---|---|---|---|
| **A. Product URL** | `tests/fixtures/cereal_jsonld.html` served as `https://shop.example/…`; `http://127.0.0.1/admin` in the browser; a Blinkit URL with the fetch stubbed to a 403 | validate → authorise → fetch → extract → candidate/analysis | fixture analysed and stored with a traceable log (status complete); local address blocked at validation in the UI; the Blinkit refusal returns "upload a saved page or screenshots"; unregistered shop blocked in Preview candidate (403) | real shop pages give 0 % nutrients (evaluation v1); no URL canonicalisation | live retailer pages (not requested by design) | **PARTIAL** |
| **B. Packaging image** | a text file named `.png`; an empty file; `.exe`; a saved-page HTML | upload → OCR → text → correction → structured data | type and size checks correct; saved-page path works (status complete); the OCR path was not exercised with a real photo in this task; evaluation v1 re-run: OCR field accuracy 1 % on 57 real photos | OCR quality | — | **PARTIAL** |
| **C. Manual entry** | name only; invalid units; nutrition without basis; "abc", "-5", "150", "<0.5", "12,5" | validated, saved, analysed | validation messages correct; record saved and analysed; **"-5" stored as 5, "150" g/100 g accepted, "<0.5" stored as 0.5**; parser reads "1,200" as 1.2 | `normalise/build.py:_nutrient_value` | — | **PARTIAL (FAIL on value handling)** |
| **D. Nutrition intelligence** | stored OFF product 250 and synthetic products | per-100 normalisation, ingredient analysis, explained scores | reports show per-100 values with evidence labels, "Not found" for missing, explanations per dimension; no g/ml mixing found in the database | 20 implausible stored values and 19 added > total sugar pass unflagged | — | **PARTIAL** |
| **E. Product comparison** | synthetic cereals 1–4; a biscuit + a cereal; the same id twice | identity check, unit price, comparison | same-category rule enforced (422 across categories); "lowest_price_per_100" pick uses the unit price, so the cheapest pack is not assumed to be best value; **same id twice accepted**; `picks` name/brand null | QA-12 | — | **PASS with minor issues** |
| **F. Alternatives** | product 1 with balanced, nutrition, price and transparency preferences | same category, nutritional comparison, explanation | 4 / 2 / 0 / 0 alternatives, all same category, rationale text ("less sugar (1.5 g vs 2.6 g)"); empty result explained ("No stored product … does better on price per unit"); **each view writes recommendation rows** | QA-08 | relevance ground truth | **PASS with issue** |
| **G. Power BI** | master workbook | import → relationships → measures → dashboards | workbook structurally import-ready (keys, types, bridges); measures documented; price page blocked by data | — | Power BI Desktop | **BLOCKED** (rendering) / PARTIAL (data model ready) |

**Totals:** 7 workflows: 0 full PASS, 2 PASS with issues (E, F), 4 PARTIAL (A, B, C, D), 1 BLOCKED (G).

## Evidence

API cases A33–A37 and A52–A57 (BACKEND report), value cases V1–V7, browser cases F07–F16 (FRONTEND report),
compare and alternative script output (session scratchpad `compare_tests.py`, `alt_tests.py`), and the
evaluation v1 re-run (AI_ML report).

## Recommended action

Fix the value parser (C) first, because it silently changes data that flows into every other workflow. Then
make alternatives read-only (F) and add plausibility flags (D).
