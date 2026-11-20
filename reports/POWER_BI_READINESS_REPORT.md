# Power BI Readiness Report

Audit date: 20 Nov 2026. No Power BI file was created and no observation was fabricated.

## 1. Readiness verdict

**Not ready, but the database is a good starting point.** Nothing Power BI-specific exists (no `.pbix`, no
export script, no views; a search of `src/`, `scripts/`, `docs/`, `reports/` finds no mention). The
PostgreSQL schema is already normalised (product, nutrient_value, product_ingredient, product_claim,
price_observation, analysis_result, product_source), which maps well onto a star schema. The blockers are
data, not modelling: no real dated prices (BUG-02), no verified records (BUG-01), no trained model to
report (BUG-03).

| Dashboard | Data available now | Ready? |
|---|---|---|
| 1. Executive product intelligence | 466 OFF + 40 synthetic products, categories, brands, sources, completeness | **Yes** with current DB (exclude synthetic) |
| 2. Nutritional intelligence | 455 products with nutrient rows; 20 complete, 423 partial | **Yes**, with missing-data filters |
| 3. Ingredient and claim intelligence | 2,718 product-ingredient links, 262 ingredients, 80 claims | **Partly**: ingredients yes; claim evidence status needs claim results exported |
| 4. Price and value | 21 invoice lines + 80 unverified workbook rows (one date) in files; 34 synthetic + 1 real in DB | **No**: needs real dated observations |
| 5. Data quality and AI/ML | completeness and GTIN validity computable; Nutri-Score agreement, OCR and page metrics in `reports/fdi_eval_results.json` | **Partly**: data quality yes; model metrics only after a model is trained |

## 2. Proposed star schema

Grain is stated for every fact table. Keys are the existing DB ids where possible.

**Dimensions**

| Table | Key | Columns | Built from |
|---|---|---|---|
| DimProduct | product_id | barcode, gtin_valid, name, brand_id, category_id, variant, pack_size, pack_unit, net_weight_g_or_ml, nutrition_basis, is_synthetic, verification_status, has_ingredients | `product`, `product_source` |
| DimBrand | brand_id | brand_name (normalised), brand_name_raw | distinct `product.brand` |
| DimCategory | category_id | category_name, in_scope flag | `category_keywords.csv` + "other" |
| DimSource | source_id | source_type, source_name, licence, reliability | `product_source` + a static licence map (OFF → ODbL, synthetic → n/a, team → team) |
| DimRetailer | retailer_id | retailer_name, retailer_type (quick commerce, marketplace, brand site) | price files / `price_observation.source` |
| DimDate | date | day, month, quarter, year | generated |
| DimNutrient | nutrient_id | nutrient_name, unit, direction (lower/higher is better) | `nutrient_value.nutrient_name` |
| DimIngredient | ingredient_id | canonical_name, class, functional_category, ins_code | `ingredient`, `ingredient_classes.csv`, `ins_codes.csv` |
| DimClaim | claim_id | claim_label, nutrient, regulation, clause | `fssai_claims.csv` |
| DimModel | model_version | model name, training date, split id | future |

**Facts**

| Table | Grain | Measures/columns | From |
|---|---|---|---|
| FactNutrition | one product × one nutrient × basis | value_normalised, original_value, original_unit, evidence_status (keep nulls, never 0) | `nutrient_value` |
| FactAnalysis | one product × one methodology version | overall, nutrition, ingredient, transparency, claim, value scores; grade; status | `analysis_result` |
| FactPriceObservation | one listing price at one retailer, location and date | price_inr, mrp_inr, pack_size observed, price_per_100, evidence_status, listing_url | `price_observation` + manual sheet + invoices |
| BridgeProductIngredient | product × ingredient | position, percent if declared | `product_ingredient` |
| BridgeProductClaim | product × claim | claim text, assessment status | `product_claim` |
| FactDataQuality | product × field | is_missing, is_conflict, gtin_valid | computed from `product.field_evidence`, `conflicts` |
| FactProductMatching | query/candidate pair | match score, decision, verified | matcher logs / pack-check sheet |
| FactModelEvaluation | model × class × split | precision, recall, F1, support | future evaluation script |

Relationships: all dimensions one-to-many into facts on their key, single direction. Ingredients and
claims go through bridge tables so that products are not duplicated when nutrition and ingredients are
shown together. Never join FactNutrition and FactPriceObservation directly; relate both through
DimProduct.

## 3. Required exports

A read-only export step (CSV or PostgreSQL views, decided in the implementation task) producing one file per
table above. Rules:

* exclude `is_synthetic = true` from every business visual, or show it only on the data-quality page;
* nulls stay blank; no zero-fill;
* price per 100 g only when the observed pack size equals the product's pack size and units are g/ml;
* each export carries `exported_at`, methodology version and source licence.

## 4. Measures to validate against SQL

Each DAX measure must be checked against an equivalent SQL query on the same export.

| Measure | DAX intent | SQL check |
|---|---|---|
| Total Products | `DISTINCTCOUNT(DimProduct[product_id])` excluding synthetic | `select count(*) from product p join product_source s … where source_type <> 'synthetic_sample'` → 467 today |
| Nutrition Coverage % | products with energy ÷ total | 454 / 507 including synthetic today |
| Average Sugar per 100 g | `AVERAGE(FactNutrition[value])` filtered to total_sugars and non-blank | `avg(normalized_value) where nutrient_name='total_sugars'` |
| Verified Share % | verified ÷ total | 0 % today |
| Price per 100 g (median) | over valid observations only | `percentile_cont(0.5)` on `price_per_100g_or_ml` with the same filters |
| Grade distribution | count by grade | `analysis_result` group by grade |

Note: the sample DAX in the brief uses `DimProduct[Sugar100g]`; with the proposed model, nutrients live in
FactNutrition, so measures should filter by DimNutrient instead.

## 5. Bias and honesty checks per visual

* Show n and missing share on every nutrient visual (fibre is known for 238 of 455, trans fat 147).
* OFF is skewed to national brands and to Nutri-Score E (`data/eval/README.md`): label as "products in
  Open Food Facts", not "the Indian market".
* Claim frequency is not evidence of harm; additive frequency is not a health signal.
* Price page must state date range and retailers; one-day data cannot show trends.

## 6. Owner

Sneha (sole developer) builds the exports, the model and the report pages, and checks every measure against SQL.

## 7. Addendum: schema facts that shape the model

* Category CHECK limits `product.category` to the 5 scored categories; a broad catalogue needs migration
  0003 or a separate catalogue table (BUG-31).
* `price_observation` has no retailer id or location; DimRetailer must be derived from `source` text until
  the schema is extended (BUG-10).
* `analysis_result` can hold several rows per product and methodology version (index is not unique);
  FactAnalysis must take the latest row per product and version.
