# Power BI Readiness Test Report

Test date: 20 Nov 2026 · **Power BI Desktop is not available in this environment (macOS), so no visual was
rendered and no `.pbix` exists.** This is a data-model and import-readiness audit of the master workbook and
of the DAX in `docs/POWER_BI_DATA_MODEL_GUIDE.md`.

## Methodology

The workbook was inspected with openpyxl and pandas (see MASTER_EXCEL_WORKBOOK_TEST_REPORT.md). Each
relationship's cardinality was checked from the data. The DAX measures were checked by reasoning against the
schema, and their intended results were computed with pandas.

## Test cases

| # | Check | Actual | Result |
|---|---|---|---|
| B01 | One structured table per sheet, no merged cells or subtotals | 27 tables, 0 merged cells | PASS |
| B02 | Stable unique keys on dimensions | product_id, brand_id, category_id, source_id, retailer_id, ingredient_id, allergen_id unique | PASS |
| B03 | Consistent data types per column | no mixed types in the large sheets; barcodes are text | PASS |
| B04 | Date columns as dates | `yyyy-mm-dd` Excel dates | PASS |
| B05 | Dimension / fact / bridge separation | yes (see the model guide) | PASS |
| B06 | Relationship cardinality: every FK → dimension is many-to-one | 0 orphans; dimension keys unique, so all are * → 1 | PASS |
| B07 | Many-to-many risk | ingredients, allergens and claims go through bridge tables; nutrition and prices are separate facts | PASS |
| B08 | Duplicate-producing joins | none if the documented relationships are used; joining FactNutrition to FactPriceObservation directly would duplicate rows (documented as "never") | PASS |
| B09 | Null handling | blanks stay blank; 8,328 products without a brand and 12,639 without a category will show as "(Blank)" | PARTIAL |
| B10 | Empty tables | recommendations, food composition and food image have one blank row | PARTIAL (remove blank rows in Power Query) |
| B11 | DimDate | not in the workbook; the guide builds it with `CALENDAR()` | PASS (documented) |
| B12 | DimClaim | derived from distinct `claim_name`; 15,462 of 15,501 claim rows are unassessed OFF labels | PARTIAL |
| B13 | DAX: `Real Products` (synthetic excluded) | intended result 27,184 | PASS (logic) |
| B14 | DAX: `Avg Sugar per 100 g` | filters `confidence <> "outside plausible range"` but would still include Mendeley's implausible per-100 g values (QA-11) | PARTIAL |
| B15 | DAX: `Median Price per 100 g` | mixes 100 g and 100 ml rows only if `price_per_100ml` is ignored; uses `price_per_100g` only | PASS |
| B16 | DAX: `Valid GTIN %` | denominator excludes synthetic; the price-only and Mendeley rows have blank barcodes and are excluded | PASS |
| B17 | Page 1 Executive | data available | READY |
| B18 | Page 2 Nutrition | data available (OFF 105K rows + Mendeley) | READY with filters |
| B19 | Page 3 Ingredients and claims | ingredients ready; only 39 assessed claims | PARTIAL |
| B20 | Page 4 Price and value | 101 rows, 80 unverified, one workbook day, no time series | **BLOCKED** (no real price history) |
| B21 | Page 5 Data quality and AI/ML | data quality ready; no trained-model metrics | PARTIAL |
| B22 | Actual import into Power BI Desktop and rendering | — | **NOT TESTED** (no Power BI Desktop) |

**Totals:** 22 checks: 14 PASS or READY, 6 PARTIAL, 1 BLOCKED, 1 NOT TESTED.

## Recommended action

Open the workbook in Power BI Desktop on Windows, follow the guide, and check each measure against these
expected values. Build pages 1, 2 and 5 first. Do not build page 4 until real dated prices exist.
