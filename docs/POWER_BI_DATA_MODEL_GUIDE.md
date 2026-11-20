# Power BI Data Model Guide

This guide covers `data/analytics/MINOR_PROJECT_MASTER_DATA_WAREHOUSE.xlsx`. The workbook is the data source
only; no `.pbix` file has been made yet.

## 1. Import

1. Power BI Desktop → Get Data → Excel workbook → pick the file.
2. In the Navigator, tick the **tables** (`tbl_PRODUCT_MASTER`, …), not the sheets.
3. In Power Query, set types: ids, `barcode` and `gtin` as **Text** (keeps leading zeros); scores, values and
   prices as Decimal; `*_date` and `observation_timestamp` as Date; `is_synthetic`, `gtin_valid` as
   True/False.
4. For the empty tables (recommendations, food composition, food image), remove blank rows.
5. Add a filter step on `tbl_PRODUCT_MASTER`: `is_synthetic = FALSE` for every business page.

## 2. Star schema

| Power BI table | Workbook table | Role | Key |
|---|---|---|---|
| DimProduct | PRODUCT_MASTER | dimension | product_id |
| DimBrand | BRAND_DIMENSION | dimension | brand_id |
| DimCategory | CATEGORY_DIMENSION | dimension | category_id |
| DimSource | DATA_SOURCE_REGISTER | dimension | source_id |
| DimRetailer | RETAILER_DIMENSION | dimension | retailer_id |
| DimIngredient | INGREDIENT_MASTER | dimension | ingredient_id |
| DimAllergen | ALLERGEN_MASTER | dimension | allergen_id |
| DimClaim | built in Power Query: distinct `claim_name` of PRODUCT_CLAIMS | dimension | claim_name |
| DimDate | Power Query calendar (`CALENDAR(DATE(2015,1,1), DATE(2026,12,31))`) | dimension | Date |
| FactNutrition | NUTRITION_FACTS | fact, grain product × nutrient × source basis | nutrition_record_id |
| FactPriceObservation | PRODUCT_PRICE_OBSERVATIONS | fact, grain one observed price | price_observation_id |
| FactAnalysis | PRODUCT_ANALYSIS | fact, grain product × methodology version | analysis_id |
| FactDataQuality | DATA_QUALITY_REPORT | fact, grain table × field × check | quality_check_id |
| FactModelEvaluation | ML_MODEL_REGISTER | fact, grain model | model_id |
| BridgeProductIngredient | PRODUCT_INGREDIENT_BRIDGE | bridge | product_ingredient_id |
| BridgeProductAllergen | PRODUCT_ALLERGEN_BRIDGE | bridge | product_allergen_id |
| BridgeProductClaim | PRODUCT_CLAIMS | bridge | claim_id |
| BridgeProductMatching | PRODUCT_MATCHING | bridge | matching_id |

## 3. Relationships

All are many-to-one (`*` → `1`), **single direction** from the dimension to the fact, active unless noted.

| From (many) | To (one) |
|---|---|
| DimProduct[brand_id] | DimBrand[brand_id] |
| DimProduct[category_id] | DimCategory[category_id] |
| DimProduct[source_id] | DimSource[source_id] |
| FactNutrition[product_id] | DimProduct[product_id] |
| FactNutrition[source_id] | DimSource[source_id] (inactive; use USERELATIONSHIP) |
| FactPriceObservation[product_id] | DimProduct[product_id] |
| FactPriceObservation[retailer_id] | DimRetailer[retailer_id] |
| FactPriceObservation[observation_timestamp] | DimDate[Date] |
| FactAnalysis[product_id] | DimProduct[product_id] |
| BridgeProductIngredient[product_id] | DimProduct[product_id] |
| BridgeProductIngredient[ingredient_id] | DimIngredient[ingredient_id] |
| BridgeProductAllergen[product_id] | DimProduct[product_id] |
| BridgeProductAllergen[allergen_id] | DimAllergen[allergen_id] |
| BridgeProductClaim[product_id] | DimProduct[product_id] |
| BridgeProductClaim[claim_name] | DimClaim[claim_name] |
| BridgeProductMatching[source_product_id] | DimProduct[product_id] |
| BridgeProductMatching[candidate_product_id] | DimProduct[product_id] (inactive) |

Never relate FactNutrition to FactPriceObservation, or a fact to a bridge, directly. Ingredient, allergen
and claim visuals filter products **through** the bridge. For "products containing X", set the bridge →
DimProduct filter to both directions on that one relationship only, or use a measure with
`CALCULATETABLE`/`TREATAS`.

## 4. DAX measures

```DAX
Real Products = CALCULATE(DISTINCTCOUNT(DimProduct[product_id]), DimProduct[is_synthetic] = FALSE())

Verified Products = CALCULATE([Real Products], DimProduct[verification_status] = "verified")

Brands = CALCULATE(DISTINCTCOUNT(DimProduct[brand_id]), DimProduct[is_synthetic] = FALSE())

Products With Nutrition =
CALCULATE(DISTINCTCOUNT(FactNutrition[product_id]), FactNutrition[nutrient_name] = "energy_kcal")

Nutrition Coverage % = DIVIDE([Products With Nutrition], [Real Products])

Avg Sugar per 100 g =
CALCULATE(AVERAGE(FactNutrition[normalized_per_100g]),
          FactNutrition[nutrient_name] = "total_sugars_g",
          FactNutrition[confidence] <> "outside plausible range")

Avg Protein per 100 g =
CALCULATE(AVERAGE(FactNutrition[normalized_per_100g]),
          FactNutrition[nutrient_name] = "protein_g", FactNutrition[confidence] <> "outside plausible range")

Avg Sodium mg per 100 g =
CALCULATE(AVERAGE(FactNutrition[normalized_per_100g]),
          FactNutrition[nutrient_name] = "sodium_mg", FactNutrition[confidence] <> "outside plausible range")

Products With Ingredients = DISTINCTCOUNT(BridgeProductIngredient[product_id])

Distinct Ingredients = DISTINCTCOUNT(BridgeProductIngredient[ingredient_id])

Price Observations = COUNTROWS(FactPriceObservation)

Invoice-backed Prices =
CALCULATE([Price Observations], FactPriceObservation[verification_status] = "invoice-backed purchase")

Median Price per 100 g = MEDIAN(FactPriceObservation[price_per_100g])

Valid GTIN % =
DIVIDE(CALCULATE(COUNTROWS(DimProduct), DimProduct[gtin_valid] = TRUE()),
       CALCULATE(COUNTROWS(DimProduct), NOT ISBLANK(DimProduct[barcode]), DimProduct[is_synthetic] = FALSE()))

Assessed Claims = CALCULATE(COUNTROWS(BridgeProductClaim), LEFT(BridgeProductClaim[claim_id], 6) = "CL-ENG")

Claims Needing Review =
CALCULATE([Assessed Claims], BridgeProductClaim[claim_status] <> "Supported by available information")

Avg Completeness % = AVERAGE(FactDataQuality[completeness_percentage])
```

These were written against this schema. Check each one against a SQL or Python count on the same data
before you publish a visual (see `reports/POWER_BI_READINESS_REPORT.md`, section 4).

## 5. Pages and what they may show

| Page | Use | Do not |
|---|---|---|
| 1 Executive product intelligence | Real Products, Brands, categories, Nutrition Coverage %, records by source (DimSource) | add synthetic rows; call OFF "the Indian market" |
| 2 Nutrition intelligence | averages per category on plausible values; distributions | treat blanks as zero; mix OFF per 100 g with raw Mendeley per-serving `nutrient_value` (use `normalized_per_100g`) |
| 3 Ingredient and claim intelligence | top ingredients, additives, allergens, assessed claims by status | present ingredient frequency as harm; treat OFF label tags as assessed claims |
| 4 Price and value | only after real dated prices exist; today 101 rows, one workbook day | show trends or "lowest price" claims |
| 5 Data quality and AI/ML | DATA_QUALITY_REPORT, Valid GTIN %, ML_MODEL_REGISTER measured values | show F1 for models that are not trained (M-007 is planned) |

## 6. Refresh

Re-run the builder script when sources change, then Refresh in Power BI. The keys are stable across rebuilds
as long as the barcode, Mendeley `S.No` and synthetic codes stay the same.
