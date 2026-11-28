# Master Excel Workbook Test Report

Test date: 20 Nov 2026 · file `data/analytics/MINOR_PROJECT_MASTER_DATA_WAREHOUSE.xlsx` (15.4 MB, SHA-256
prefix `a375b2a80cd42b0a`, unchanged by this test) · read-only.

## Scope

Structure, integrity, numerical recalculation, cross-sheet references and data authenticity of all 27 sheets.

## Methodology

The workbook was reopened with openpyxl (full mode, to read tables, validations, merged cells and number
formats) and pandas. Every metric below was **recomputed independently** from the sheet values or from the
upstream source files (`~/Downloads/powerbi_dataset/*.csv`, `~/Downloads/packaged_foods_india.csv`), not
read from workbook formulas (the workbook has none). Scripts: session scratchpad `validate_wb.py`,
`wb_recalc.py`.

## Test cases

| # | Check | Expected | Actual | Result |
|---|---|---|---|---|
| W01 | All 27 sheets, in order, correct names | 27 | 27, names as specified | PASS |
| W02 | One Excel table per sheet, filters | 27 tables | 27 `tbl_*` tables (filter buttons on) | PASS |
| W03 | Unique, non-blank headers | yes | yes on all sheets | PASS |
| W04 | Merged cells | 0 | 0 on all sheets | PASS |
| W05 | Frozen header | A2 | A2 on all sheets | PASS |
| W06 | Date format | one format | `yyyy-mm-dd` on observation_timestamp, last_updated_date, collection_date | PASS |
| W07 | Primary keys unique and non-null (21 keyed sheets) | all unique | all unique | PASS |
| W08 | Foreign keys (17 relationships incl. product, brand, category, source, ingredient, allergen, retailer, matching) | 0 orphans | 0 orphans | PASS |
| W09 | KPI reference → source tables exist | all | all 17 KPIs reference existing sheets | PASS |
| W10 | Mixed types within a column (4 large sheets) | none | none | PASS |
| W11 | Barcodes as text with leading zeros | text | all text; 1,999 start with 0 | PASS |
| W12 | `gtin_valid` recomputed with GS1 check digit | matches | 0 mismatches; no invalid code placed in `gtin` | PASS |
| W13 | Duplicate product ids / OFF barcodes | 0 | 0 / 0 | PASS |
| W14 | Price per 100 g/ml recomputed (96 rows with pack size; kg/l converted) | matches | 0 mismatches where a unit was parsed | PASS |
| W15 | Multipack quantity | parsed correctly | **"5 x 40 ml" stored as quantity 5, unit "x"**, so `price_per_100ml` is blank although the source gives 87.5 | **FAIL** (QA-10) |
| W16 | Price per kg | if required | no per-kg column (per 100 g / 100 ml only) | INFO |
| W17 | Mendeley per-100 g = value × 100 / serving (≈10,100 numeric rows) | matches | max difference 4.9e-05 | PASS |
| W18 | g ↔ ml conversions | none | 0 rows with ml values on a g basis or the reverse | PASS |
| W19 | Missing values not turned into zero | 0 | 0 blank values with a zero normalised value; OFF zeros: 16,131 in source = 16,131 in workbook | PASS |
| W20 | OFF nutrition rows source vs workbook | equal | 105,198 = 105,198 | PASS |
| W21 | Completeness % recomputed from FactDataQuality | matches | 0 mismatches (12 fields) | PASS |
| W22 | Plausibility of Mendeley per-100 g values | flagged | **12 values > 100 g/100 g and 5 energy values > 900 kcal/100 g** pass through without a confidence flag | **PARTIAL** (QA-11) |
| W23 | Synthetic labelled; not in ML data | yes | 40 labelled `is_synthetic = TRUE`; 0 in ML_TRAINING_DATA | PASS |
| W24 | Unverified not marked verified | 0 verified | 0 rows `verified` | PASS |
| W25 | Prices not presented as live | none "live" | 0; evidence level on every row | PASS |
| W26 | Food composition / plate / meal records not counted as products | 0 | 0 FooDB, Nutrition5k, Daily Food or INDB rows in PRODUCT_MASTER | PASS |
| W27 | Duplicate Mendeley upload not double counted | 852 rows | 852 | PASS |
| W28 | Unverified claims not shown as proven | assessed vs unassessed separated | 15,475 "Requires verification", 15 supported, 6 potentially inconsistent, 5 insufficient | PASS |
| W29 | No "Exact match" from similarity | 0 | 0 | PASS |
| W30 | ML split / planned-model metrics | blank | 0 split values; 0 metrics on the planned model | PASS |
| W31 | Licences visible | all sources | 13 sources with a licence or "unknown/unverified" | PASS |
| W32 | Pack size validity | > 0 | 2 OFF records with pack quantity 0 (source values, kept) | PARTIAL |
| W33 | Variant / multipack columns | filled where known | `product_variant` 0 filled (OFF variant blank in source); `multipack_count` 0 filled | PARTIAL |

**Totals:** 33 checks: 28 PASS, 3 PARTIAL (W22, W32, W33), 1 FAIL (W15), 1 INFO (W16).

## Limitations

The workbook was not opened in Excel or Power BI Desktop (not available here). Excel-specific rendering
(table styles, drop-downs) was checked through openpyxl only.

## Recommended action

Fix multipack parsing in `scripts/build_master_workbook.py` (take the total and keep the multipack count).
Add a plausibility flag for Mendeley per-100 g values. Rebuild.
