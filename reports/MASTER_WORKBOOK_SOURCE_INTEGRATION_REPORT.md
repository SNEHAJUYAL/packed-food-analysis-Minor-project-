# Master Workbook Source Integration Report

Built 20 Nov 2026 by `scripts/build_master_workbook.py`. Only files already on this Mac were used. Nothing
was downloaded or scraped, and no source file or database row was changed. The script reads the local
database with SELECT only.

## 1. Inputs and what happened to each

| Source | Local file(s) | Records read | Integrated as | Not integrated / unmapped |
|---|---|---:|---|---|
| Open Food Facts India (snapshot 19 Nov 2026) | `~/Downloads/powerbi_dataset/*.csv` (built earlier from the official OFF export) | 26,305 products | PRODUCT_MASTER (`P-OFF-*`), NUTRITION_FACTS (105,198), ingredient/additive/allergen/label bridges, PRODUCT_ANALYSIS (3,540) | none |
| Team price evidence | same folder: FactPriceObservation (from `data/prices/zepto_invoice_items.csv` and `workbook_retailer_prices.csv`) | 101 prices, 27 products not in OFF | PRODUCT_PRICE_OBSERVATIONS, 27 `P-PRC-*` price-only products, RETAILER_DIMENSION (29) | none |
| Mendeley Indian Packaged Foods (852) | `~/Downloads/packaged_foods_india.csv` (identical to `-Ieivcg.csv`, counted once) | 852 rows | PRODUCT_MASTER (`P-MND-*`, unverified candidates), NUTRITION_FACTS (10,224), PRODUCT_MATCHING (220), ML_TRAINING_DATA external rows | Vitamin free text (not parsed); Price_INR (no pack size, retailer or date, so not a price observation) |
| Synthetic demo records | `data/sample/synthetic_products.jsonl` | 40 | PRODUCT_MASTER (`P-SYN-*`, labelled, excluded from ML) | their made-up prices are left out |
| Rule-engine claim assessments | local PostgreSQL `fdi` (product_claim) | 40 on OFF products | PRODUCT_CLAIMS (`CL-ENG-*`, 39) | 1 claim on a product missing from the 19 Nov OFF snapshot; the other 40 claims (on synthetic or URL-sourced products) are left out |
| Evaluation photos | `data/eval/fdi_eval_v1.jsonl`, `reports/fdi_eval_results.json` | 57 products | IMAGE_OCR_DATA (106 images) | OCR text was not stored by the evaluation |
| Gold labels | `data/verified/eval/ingredient_gold.csv`, `claim_gold.csv` | 57 + 22 | ML_TRAINING_DATA | none |
| Reference tables | `data/reference/ins_codes.csv`, `allergens.csv`, `fssai_claims.csv` | 64 / 9 / 18 | additive classes, allergen aliases, claim regulatory references | none |
| Daily Food and Nutrition | `~/Downloads/daily_food_nutrition_dataset.csv` | 651 lines | **not imported** (meal records, not packaged products; licence unknown) | all |
| FooDB, INDB, Nutrition5k, PackSense | none local | 0 | DATA_SOURCE_REGISTER entries only | not downloaded (task restriction) |
| Shelfpedia, OpenMRP | none | 0 | DATA_SOURCE_REGISTER entries marked "not found" | could not be located |
| Team workbooks (`*.xlsx` in the project root) and `data/annotation/imported_candidates/` | local | about 85 candidates | **not imported this time**: their prices already arrive through the price CSVs, and the candidate records have no stable identity key yet | about 85 candidate records stay in their staging folder for review |

## 2. Source-wise record counts in PRODUCT_MASTER

| Source | Records | Record type | Verification |
|---|---:|---|---|
| SRC-OFF | 26,305 | OFF product record | unverified (crowdsourced) |
| SRC-MENDELEY | 852 | Candidate product (Mendeley, per serving) | unverified (third-party dataset) |
| SRC-WORKBOOK / SRC-INVOICE | 27 | price-only product | unverified |
| SRC-SYNTHETIC | 40 | Synthetic demo record | synthetic |
| **Total** | **27,224** | | **0 verified** |

## 3. Transformations applied

1. Stable ids from source keys (barcode, Mendeley `S.No`, synthetic code, or a hash of the price-only name,
   brand and size).
2. Barcodes kept as text. GS1 check digit computed. `gtin` filled only when valid.
3. Names and brands normalised into new columns. The originals are kept.
4. Brands from all sources are merged on the normalised name into `BR-*` ids.
5. Categories: app category when the OFF tag maps to one, otherwise the OFF tag. Mendeley categories are kept
   as published. No product was forced into a category (12,639 are blank).
6. Mendeley nutrients: the original text is kept, numbers are parsed only when clean, and per-100 g is
   computed as value × 100 / serving size. Non-numeric entries such as `<0.5` stay blank with a reason.
7. Mendeley → OFF matching: same normalised brand and token-sort similarity ≥ 0.80. "Probable match" at
   ≥ 0.90, otherwise "Unresolved". No match is called exact, because the source has no barcodes or pack sizes.
8. Claim statuses mapped to the four required labels: consistent → Supported by available information;
   requires context → Requires verification; cannot be verified → Insufficient information; potential
   inconsistency → Potentially inconsistent. OFF label tags are marked "Requires verification" and "not
   assessed".
9. No value was imputed. No record was merged or deleted.

## 4. Duplicate and overlap handling

| Overlap | Count | Treatment |
|---|---:|---|
| Two identical Mendeley uploads | 1 file pair | counted once (same SHA-256) |
| Mendeley rows with the same name and brand | 18 rows (9 pairs) | kept; flagged in DATA_QUALITY_REPORT |
| Mendeley ↔ OFF similar products | 220 candidates, 68 probable | kept as separate records; listed in PRODUCT_MATCHING for review |
| OFF possible identity duplicates | 1,253 flagged | kept; flagged |
| PackSense vs OFF | whole dataset | PackSense not integrated (same data) |

## 5. Power BI relationship structure

Dimensions: DimProduct, DimBrand, DimCategory, DimSource, DimRetailer, DimIngredient, DimAllergen, DimClaim
(derived), DimDate (generated). Facts: FactNutrition, FactPriceObservation, FactAnalysis, FactDataQuality,
FactModelEvaluation. Bridges: BridgeProductIngredient, BridgeProductAllergen, BridgeProductClaim,
BridgeProductMatching. All relationships are many-to-one and single-direction. See
`docs/POWER_BI_DATA_MODEL_GUIDE.md`.

## 6. Licensing kept visible

DATA_SOURCE_REGISTER shows the licence and commercial-reuse status of every source: OFF under ODbL
(share-alike), Mendeley under CC BY 4.0 (to confirm, citing DOI 10.17632/rhswn9z9xr.1), FooDB under CC BY-NC
(commercial reuse not permitted), and Nutrition5k, Daily Food and INDB as unverified.
