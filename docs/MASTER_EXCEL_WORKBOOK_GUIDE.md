# Master Excel Workbook Guide

`data/analytics/MINOR_PROJECT_MASTER_DATA_WAREHOUSE.xlsx` is the project's single analytical workbook for
Power BI, ML experiments, data validation and reporting. It was built on 20 Nov 2026 by
`scripts/build_master_workbook.py` from local files only. Nothing was downloaded or scraped, and no source
file was changed.

Rebuild it with:

```bash
PYTHONPATH=src .venv/bin/python scripts/build_master_workbook.py
```

The default inputs are `~/Downloads/powerbi_dataset` (Open Food Facts India star-schema CSVs, snapshot 19 Nov
2026) and `~/Downloads/packaged_foods_india.csv` (Mendeley, 852 rows). The 80 rule-engine claim
assessments are read from the local database (`DATABASE_URL`, SELECT only). Row counts are written to
`data/analytics/build_stats.json`.

## How the workbook is organised

Every sheet holds exactly one Excel table named `tbl_<SHEET>`, with a frozen header row, no merged cells, no
subtotals and no decorative rows. Blank always means unknown: nothing missing was turned into zero.

| # | Sheet | Rows | Type | What it holds |
|---|---|---:|---|---|
| 1 | README_AND_PROJECT_GUIDE | 54 | guide | purpose, keys, rules, licences, the build log |
| 2 | DATA_DICTIONARY | 357 | guide | every column of every sheet (also in `docs/MASTER_DATA_DICTIONARY.md`) |
| 3 | DATA_SOURCE_REGISTER | 13 | dimension | every source with licence, commercial-reuse status and limits |
| 4 | PRODUCT_MASTER | 27,224 | dimension | 26,305 OFF products, 27 price-only products, 852 Mendeley candidates, 40 synthetic records |
| 5 | BRAND_DIMENSION | 4,957 | dimension | normalised brands across sources |
| 6 | CATEGORY_DIMENSION | 2,783 | dimension | 5 app categories, OFF category tags, 13 Mendeley categories |
| 7 | NUTRITION_FACTS | 115,422 | fact | long format: OFF per 100 g/ml (105,198) and Mendeley per serving with a per-100 g value (10,224) |
| 8 | INGREDIENT_MASTER | 7,382 | dimension | 7,015 ingredient terms and 367 additives |
| 9 | PRODUCT_INGREDIENT_BRIDGE | 82,464 | bridge | ingredients (with order and declared %) and additives per product |
| 10 | ALLERGEN_MASTER | 91 | dimension | OFF allergen tags and the app's allergen list |
| 11 | PRODUCT_ALLERGEN_BRIDGE | 8,935 | bridge | declared allergens (OFF tags) |
| 12 | PRODUCT_CLAIMS | 15,501 | bridge | 39 rule-engine claim assessments and 15,462 OFF label tags (not assessed) |
| 13 | PRODUCT_ANALYSIS | 3,540 | fact | rule-engine scores for the 5 app categories |
| 14 | PRODUCT_PRICE_OBSERVATIONS | 101 | fact | 21 invoice-backed and 80 unverified workbook prices |
| 15 | RETAILER_DIMENSION | 29 | dimension | retailers in the price rows |
| 16 | PRODUCT_MATCHING | 220 | bridge | Mendeley → OFF candidates (68 probable, none exact) |
| 17 | PRODUCT_RECOMMENDATIONS | 0 | fact | empty: no evaluated recommendations exist |
| 18 | IMAGE_OCR_DATA | 106 | fact | 57 real pack photos from evaluation v1 with the OCR outcome |
| 19 | FOOD_COMPOSITION_REFERENCE | 0 | reference | empty: FooDB and INDB were not downloaded |
| 20 | FOOD_IMAGE_ML_REFERENCE | 0 | reference | empty: Nutrition5k was not downloaded |
| 21 | ML_TRAINING_DATA | 4,722 | ML | 3,791 OFF category labels (weak), 852 Mendeley external labels, 57 ingredient and 22 claim gold labels |
| 22 | ML_MODEL_REGISTER | 7 | fact | every analysis component with its true type and only measured metrics |
| 23 | DATA_QUALITY_REPORT | 37 | fact | aggregated quality checks |
| 24 | PROJECT_PROGRESS_TRACKER | 14 | tracker | the 14 roadmap phases for one developer |
| 25 | POWER_BI_KPI_REFERENCE | 17 | reference | KPI definitions and DAX logic |
| 26 | RESEARCH_AND_EVIDENCE_REGISTER | 10 | reference | references behind the methods and sources |
| 27 | VALIDATION_LISTS | 29 | reference | controlled vocabularies used by the Excel drop-downs |

The empty sheets hold one blank row because an Excel table needs one. In Power BI, remove blank rows when
you load them.

## Keys

| Key | Format | Example |
|---|---|---|
| product_id | `P-OFF-<barcode>`, `P-MND-<S.No>`, `P-SYN-<code>`, `P-PRC-<hash>` | `P-OFF-8901058000290` |
| brand_id | `BR-<normalised brand>` | `BR-britannia` |
| category_id | `CAT-PRJ-<app category>`, `CAT-OFF-<n>`, `CAT-MND-<slug>` | `CAT-PRJ-biscuits_cookies` |
| ingredient_id | `ING-<n>`, `ING-ADD-<E code>` | `ING-ADD-E322` |
| allergen_id, retailer_id, source_id | `ALG-…`, `RET-<n>`, `SRC-…` | `SRC-OFF` |

Barcodes are stored as text, so leading zeros are kept (1,999 OFF barcodes start with 0). `gtin` is filled
only when the barcode passes the GS1 check digit; 779 OFF barcodes fail it and keep only `barcode`.

## Rules applied

1. Original source values are kept next to normalised ones (`original_value_text` in NUTRITION_FACTS).
2. Mendeley values are per serving. They are scaled to per 100 g as value × 100 / serving size. There is
   no g↔ml conversion.
3. Mendeley zeros for trans fat, fibre, cholesterol, calcium and iron are flagged "may mean not declared".
4. Product identities are never merged automatically. Mendeley rows with a similar OFF product are listed in
   PRODUCT_MATCHING as "Probable match" or "Unresolved" for review.
5. Synthetic records are labelled `is_synthetic = TRUE`, `exclude_from_ml_eval = TRUE`, and are not in
   ML_TRAINING_DATA.
6. Price rows are kept separate from products. None is a live price.
7. FooDB, INDB, Nutrition5k and the Daily Food dataset are not packaged products. They are not counted, and
   the daily-food file was not imported.

## Using the workbook

* **Power BI:** see `docs/POWER_BI_DATA_MODEL_GUIDE.md`.
* **ML:** use the category rows of ML_TRAINING_DATA with a brand-grouped split (`leakage_group`). Use the
  Mendeley rows as an external test set after mapping their categories. `dataset_split` is blank because no
  legitimate split has been made yet.
* **Data checks:** start with DATA_QUALITY_REPORT and `reports/MASTER_WORKBOOK_DATA_QUALITY_REPORT.md`.

## Licences

Open Food Facts data is ODbL 1.0, so credit Open Food Facts and keep any shared, changed database under
ODbL. The Mendeley dataset is CC BY 4.0 according to its README: cite DOI 10.17632/rhswn9z9xr.1, and confirm
the licence on its page. FooDB is CC BY-NC (not imported). Every licence is listed in DATA_SOURCE_REGISTER.
