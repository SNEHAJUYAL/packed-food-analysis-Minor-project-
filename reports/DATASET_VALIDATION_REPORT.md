# Dataset Validation Report

Test date: 20 Nov 2026 · read-only. This report re-checks every locally available dataset and builds on the
detailed profiles in `DATASET_50K_FEASIBILITY_REPORT.md` and `UPLOADED_DATASET_QUALITY_AUDIT.md`. Figures
were recomputed today unless marked "from earlier profile (same files, unchanged)".

## Methodology

pandas / csv / json parsing of each file, a GS1 check-digit function, duplicate checks on identifiers and
name + brand, cross-file consistency checks, and comparison of originals with consolidated outputs. Commands:
session scratchpad `profile.py`, `p2.py`, `up.py`, plus inline checks.

## Per-dataset results

| # | Dataset | Records × cols | Unique id | Duplicates | Missing / invalid | Licence | Result |
|---|---|---|---|---|---|---|---|
| S01 | `data/sample/off_india_subset.jsonl` | 466 × 12 keys | `code` unique | 0 | **6 invalid GTINs**; ingredients missing on 117 in the DB | ODbL | PASS with issues |
| S02 | `data/sample/synthetic_products.jsonl` | 40 × 13 | `SYN-…` unique | 0 | all flagged `_synthetic: true` | project | PASS |
| S03 | `data/eval/fdi_eval_v1.jsonl` | 2,022 (1,953 / 57 / 12) | `id` unique | 0 | 71 Nutri-Score rows not India-first | ODbL / CC BY-SA | PASS with issues |
| S04 | `~/Downloads/powerbi_dataset/DimProduct.csv` (OFF snapshot 19 Nov) | 26,332 × 25 | 26,305 OFF barcodes unique | 1,253 flagged identity duplicates | 779 invalid GTINs (3.0 %); 2 pack quantity 0; one 20-digit barcode | ODbL | PASS with issues |
| S05 | `~/Downloads/packaged_foods_india.csv` (Mendeley) | 852 × 25 | `S.No` 1–852 | 9 name + brand pairs | 21 non-numeric forms (`<0.5`, `7,65`, `4L8`); ambiguous zeros; per serving | CC BY 4.0 (README) | PASS with issues |
| S06 | `~/Downloads/packaged_foods_india-Ieivcg.csv` | identical SHA-256 to S05 | — | whole file duplicate | — | — | PASS (counted once) |
| S07 | `~/Downloads/daily_food_nutrition_dataset.csv` | 651 lines × 12 | none | 54 exact duplicates | **6 malformed rows** (unquoted commas) | unknown | FAIL as product data; fine for meal analytics |
| S08 | `Complete_Product_Catalog_With_JSON_Photos.xlsx` | 25 × 22 | submission id | 0 | **6 of 25 barcodes invalid**; pack ranges ("52 g (52–82 g)"); prices "indicative" | team | PASS with issues |
| S09 | Other team workbooks (8 files) | 25–78 rows each | title rows as headers | overlapping products | need the dedicated importer | team | INFO |
| S10 | `data/annotation/imported_candidates/*` | 85 candidates (CSV = JSONL, ids match) | `cand_…` unique | 78 possible_duplicate, 5 unresolved, 2 distinct_variant | 1 malformed record | team | PASS (consistent) |
| S11 | `data/prices/zepto_invoice_items.csv` | 21 × 10 | invoice_ref + line | 2 repeated names | — | team | PASS |
| S12 | `data/prices/workbook_retailer_prices.csv` | 80 × 9 | — | 52 repeated names (same product, many shops) | listing_url 100 % empty; one date | team | PASS with issues |
| S13 | `data/verified/prices/price_entry_sheet.csv` | 300 × 20 | price_id | — | **all price, date, location fields empty** | team | FAIL (no data) |
| S14 | `data/verified/pack_check/pack_check_sheet.csv` | 200 × 57 | check_id | — | **all checker and label fields empty** | team | FAIL (no data) |
| S15 | `data/verified/eval/ingredient_gold.csv` / `claim_gold.csv` | 57 / 22 | — | 0 | small, written by the rule authors | team | PASS with caveat |
| S16 | `data/reference/ingredient_terms.csv` | 219 | term unique | 0 | all classes exist in `ingredient_classes.csv` | team | PASS |
| S17 | `data/reference/ins_codes.csv`, `allergens.csv` | 64 / 9 | unique | 0 | status `seed_verify` (unverified) | team | PARTIAL |
| S18 | `data/reference/fop_warning.csv`, `thresholds.csv` | 6 / 13 | — | — | fop all `todo`; energy `TODO`; red bounds UK placeholders | mixed | PARTIAL |
| S19 | `data/reference/off_category_map.csv` | 10 rows | — | — | covers only the 5 app categories | team | PASS |
| S20 | `data/samples/sample_products.csv` | 121 | — | 0 names | OFF 95, invoice/web 23, page 3 | mixed | PASS |

## Identity and deduplication logic

| # | Check | Result |
|---|---|---|
| I01 | Barcodes keep leading zeros in every output (DB, workbook) | PASS |
| I02 | GTIN check digit validated (DB 6 of 466 invalid; workbook 779 of 26,305 flagged) | PASS |
| I03 | Brand aliases | PARTIAL: normalisation by case and punctuation only (`BR-*`); no alias table (e.g. "Lay's" vs "Lays") |
| I04 | Product name normalisation keeps the original | PASS |
| I05 | Variants and pack sizes kept distinct | PARTIAL: variant mostly blank in sources; multipack parse error in the workbook (QA-10) |
| I06 | Uncertain matches not merged | PASS: 220 Mendeley candidates and 85 team candidates stay separate |
| I07 | Category mapping | PARTIAL: OFF → 5 app categories via 10 tags; 12,639 OFF products have no category |
| I08 | Ingredient normalisation | PASS: dictionary-based with an "uncertain" status; 449 unmatched DB rows kept with NULL ingredient |

**Totals:** 28 checks: 12 PASS, 7 PASS with issues, 5 PARTIAL, 2 FAIL (no data), 1 FAIL as product data,
1 INFO. "PASS with issues" means the file is usable, but the issues listed must be carried as flags.

## Recommended action

Fill S13 and S14 (the critical evidence gap). Add a brand alias table. Map Mendeley categories. Keep the
daily-food file out of the product catalogue.
