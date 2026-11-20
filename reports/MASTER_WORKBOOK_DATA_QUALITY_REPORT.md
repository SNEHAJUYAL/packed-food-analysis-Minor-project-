# Master Workbook Data Quality Report

Workbook: `data/analytics/MINOR_PROJECT_MASTER_DATA_WAREHOUSE.xlsx`, built and validated 20 Nov 2026 by
`scripts/build_master_workbook.py`. All figures below come from the workbook itself (sheet
`DATA_QUALITY_REPORT`) and from a separate validation script that reopened the file.

## 1. Headline

* **27,224 product records, none verified against a physical pack.** 26,305 are crowdsourced OFF records,
  852 are third-party Mendeley candidates, 27 are price-only products and 40 are synthetic demo records.
* **Unique packaged products: 27,184 real records (excluding the 40 synthetic ones), but not 27,184 distinct
  SKUs.** 1,253 OFF records are flagged as possible identity duplicates. Of the Mendeley rows, 220 have a
  similar OFF product and 68 are probable matches. Until those are reviewed, the number of distinct
  real products lies between about **25,700** (if every flagged record is a duplicate) and **27,184**.
* OFF completeness is low for nutrition (energy 43 %, fibre 23 %), ingredients (34 %) and pack size (40 %).
* 779 OFF barcodes (3.0 %) fail the GS1 check digit. They are kept, with `gtin` left blank.
* Mendeley values are per serving, provenance is filled on only 2 or 3 rows, and its zeros for trans fat, fibre,
  cholesterol, calcium and iron (583 to 787 rows each) may mean "not declared".
* Prices: 101 rows. 80 are unverified workbook rows from one day (16 Nov 2026), so there is no time series.

## 2. Checks in the workbook

| table_name | field_name | check_type | total_records | missing_records | invalid_records | duplicate_records | completeness_percentage | quality_status | issue_description |
|---|---|---|---|---|---|---|---|---|---|
| PRODUCT_MASTER (OFF) | allergens_declared | completeness | 26305 | 26020 |  |  | 1.1 | fail | 26020 OFF products lack allergens_declared |
| PRODUCT_MASTER (OFF) | brand | completeness | 26305 | 8312 |  |  | 68.4 | warning | 8312 OFF products lack brand |
| PRODUCT_MASTER (OFF) | category | completeness | 26305 | 12572 |  |  | 52.2 | warning | 12572 OFF products lack category |
| PRODUCT_MASTER (OFF) | energy_kcal | completeness | 26305 | 14962 |  |  | 43.1 | fail | 14962 OFF products lack energy_kcal |
| PRODUCT_MASTER (OFF) | fibre_g | completeness | 26305 | 20189 |  |  | 23.3 | fail | 20189 OFF products lack fibre_g |
| PRODUCT_MASTER (OFF) | ingredients_text | completeness | 26305 | 17454 |  |  | 33.6 | fail | 17454 OFF products lack ingredients_text |
| PRODUCT_MASTER (OFF) | pack_quantity | completeness | 26305 | 15875 |  |  | 39.7 | fail | 15875 OFF products lack pack_quantity |
| PRODUCT_MASTER (OFF) | product_name | completeness | 26305 | 3360 |  |  | 87.2 | warning | 3360 OFF products lack product_name |
| PRODUCT_MASTER (OFF) | protein_g | completeness | 26305 | 15011 |  |  | 42.9 | fail | 15011 OFF products lack protein_g |
| PRODUCT_MASTER (OFF) | sodium | completeness | 26305 | 16537 |  |  | 37.1 | fail | 16537 OFF products lack sodium |
| PRODUCT_MASTER (OFF) | total_fat_g | completeness | 26305 | 15039 |  |  | 42.8 | fail | 15039 OFF products lack total_fat_g |
| PRODUCT_MASTER (OFF) | total_sugars_g | completeness | 26305 | 16028 |  |  | 39.1 | fail | 16028 OFF products lack total_sugars_g |
| PRODUCT_MASTER (OFF) | barcode | validity: barcode | 26305 |  | 779 |  | 100.0 | warning | 779 products flagged (barcode) |
| PRODUCT_MASTER (OFF) | identity | validity: identity | 26305 |  |  | 1253 | 100.0 | warning | 1253 products flagged (identity) |
| PRODUCT_MASTER (OFF) | pack_quantity | validity: pack_quantity | 26305 |  | 1282 |  | 100.0 | warning | 1282 products flagged (pack_quantity) |
| PRODUCT_MASTER (OFF) | barcode | GTIN check digit | 26305 | 0 | 779 |  | 100.0 | warning | 779 barcodes fail the GS1 check digit (kept, gtin column left blank) |
| PRODUCT_MASTER (Mendeley) | barcode | completeness | 852 | 852 |  |  | 0.0 | fail | source has no barcode column |
| PRODUCT_MASTER (Mendeley) | product_name + brand | duplicates | 852 |  |  | 18 | 100.0 | warning | 18 rows share a name + brand (9 pairs, often different prices → probably different pack sizes) |
| NUTRITION_FACTS (Mendeley) | energy_kcal | completeness and type | 852 | 1 | 0 |  | 99.9 | warning | 3 zeros |
| NUTRITION_FACTS (Mendeley) | carbohydrate_g | completeness and type | 852 | 1 | 0 |  | 99.9 | warning | 7 zeros |
| NUTRITION_FACTS (Mendeley) | protein_g | completeness and type | 852 | 1 | 3 |  | 99.9 | warning | 3 non-numeric values (e.g. '<0.5', '7,65'); 108 zeros |
| NUTRITION_FACTS (Mendeley) | total_fat_g | completeness and type | 852 | 1 | 6 |  | 99.9 | warning | 6 non-numeric values (e.g. '<0.5', '7,65'); 140 zeros |
| NUTRITION_FACTS (Mendeley) | saturated_fat_g | completeness and type | 852 | 3 | 7 |  | 99.6 | warning | 7 non-numeric values (e.g. '<0.5', '7,65'); 204 zeros |
| NUTRITION_FACTS (Mendeley) | trans_fat_g | completeness and type | 852 | 3 | 17 |  | 99.6 | warning | 17 non-numeric values (e.g. '<0.5', '7,65'); 583 zeros that may mean 'not declared' |
| NUTRITION_FACTS (Mendeley) | total_sugars_g | completeness and type | 852 | 5 | 3 |  | 99.4 | warning | 3 non-numeric values (e.g. '<0.5', '7,65'); 67 zeros |
| NUTRITION_FACTS (Mendeley) | sodium_mg | completeness and type | 852 | 5 | 2 |  | 99.4 | warning | 2 non-numeric values (e.g. '<0.5', '7,65'); 133 zeros |
| NUTRITION_FACTS (Mendeley) | fibre_g | completeness and type | 852 | 4 | 6 |  | 99.5 | warning | 6 non-numeric values (e.g. '<0.5', '7,65'); 600 zeros that may mean 'not declared' |
| NUTRITION_FACTS (Mendeley) | cholesterol_mg | completeness and type | 852 | 13 | 12 |  | 98.5 | warning | 12 non-numeric values (e.g. '<0.5', '7,65'); 583 zeros that may mean 'not declared' |
| NUTRITION_FACTS (Mendeley) | calcium_mg | completeness and type | 852 | 6 | 0 |  | 99.3 | warning | 744 zeros that may mean 'not declared' |
| NUTRITION_FACTS (Mendeley) | iron_mg | completeness and type | 852 | 7 | 0 |  | 99.2 | warning | 787 zeros that may mean 'not declared' |
| PRODUCT_MASTER (Mendeley) | Source_of_Data | provenance completeness | 852 | 850 |  |  | 0.2 | fail | 850 of 852 rows have no Source_of_Data |
| PRODUCT_MASTER (Mendeley) | Collection_Date | provenance completeness | 852 | 849 |  |  | 0.4 | fail | 849 of 852 rows have no Collection_Date |
| PRODUCT_MASTER (Mendeley) | Collected_By | provenance completeness | 852 | 852 |  |  | 0.0 | fail | 852 of 852 rows have no Collected_By |
| PRODUCT_MASTER (Mendeley) | Remarks | provenance completeness | 852 | 852 |  |  | 0.0 | fail | 852 of 852 rows have no Remarks |
| PRODUCT_PRICE_OBSERVATIONS | observation_timestamp | freshness | 101 | 0 |  |  | 100.0 | warning | workbook rows all dated 2026-11-16; invoices Oct 2026; no time series |
| PRODUCT_PRICE_OBSERVATIONS | verification_status | evidence | 101 |  | 80 |  | 100.0 | warning | 80 of 101 rows are unverified workbook observations |
| PRODUCT_MASTER (all) | verification_status | verification coverage | 27224 |  |  |  | 100.0 | fail | 0 records verified against a physical pack |

The OFF completeness and validity rows come from the upstream Power BI build's per-product checks
(`FactDataQuality.csv`, 318,974 checks). They are aggregated here, one row per field. Its
`allergens_declared` field counts the OFF *allergens* field, which few contributors fill (285 products).
Allergen *tags*, often inferred by OFF from the ingredients, exist for 4,976 products (PRODUCT_ALLERGEN_BRIDGE).

## 3. Validation of the generated file

| Check | Result |
|---|---|
| All 27 worksheets present, in the specified order | pass |
| One Excel table per sheet, unique non-blank headers | pass (27 tables `tbl_*`) |
| Frozen header row on every sheet | pass |
| Primary keys unique and non-null (21 keyed tables) | pass |
| Foreign keys (17 relationships checked) | pass: 0 orphans. Nulls are allowed where the source has no value (brand_id null on 8,328 products, category_id null on 12,639) |
| Mixed data types within a column | none found in PRODUCT_MASTER, NUTRITION_FACTS, INGREDIENT_MASTER, PRODUCT_CLAIMS |
| Barcode as text with leading zeros | pass (1,999 barcodes start with 0) |
| Dates stored as Excel dates (`yyyy-mm-dd`) | pass |
| Excel data validations | claim_status, match_classification, dataset_split, task status and priority use drop-downs from VALIDATION_LISTS |
| Conditional formatting | claim_status, quality_status, is_synthetic and completeness_percentage are highlighted |
| Formulas | none used (values only, so Power BI imports them cleanly) |
| Missing values not turned into zero | pass: 106 blank Mendeley nutrient values each carry a `missing_reason`. OFF blanks stay blank |
| Synthetic data labelled | pass: all 40 have `is_synthetic = TRUE` and none are in ML_TRAINING_DATA |
| Price rows not presented as live | pass: every row carries its evidence level (21 invoice-backed, 80 "workbook observation, unverified") |
| Every worksheet documented | pass: README lists every sheet, and DATA_DICTIONARY lists all 357 columns |

## 4. Remaining limitations

* No pack-verified records, so nothing in the workbook is ground truth.
* Data types in DATA_DICTIONARY are inferred from the first 5,000 rows of each sheet.
* Mendeley categories use a different taxonomy and have not been mapped to the 5 app categories.
* ML_TRAINING_DATA has no split yet. The OFF category labels are weak and have not been reviewed.
* PRODUCT_RECOMMENDATIONS, FOOD_COMPOSITION_REFERENCE and FOOD_IMAGE_ML_REFERENCE are empty by design.
* The OFF snapshot is from 19 Nov 2026. Products edited later are not reflected.
