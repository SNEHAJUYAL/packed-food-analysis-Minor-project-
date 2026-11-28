# Master Data Dictionary

Generated on 20 Nov 2026 from the `DATA_DICTIONARY` sheet of `data/analytics/MINOR_PROJECT_MASTER_DATA_WAREHOUSE.xlsx`
(built by `scripts/build_master_workbook.py`). One section per worksheet; every column is listed.

Conventions: blank = unknown (never zero); `PK` = primary key; `FK → TABLE` = foreign key; types and nullability are inferred from the first 5,000 rows of each sheet.


## PRODUCT_MASTER

_Central product catalogue: one row per product record, with source, record type and verification status._ Power BI role: DimProduct.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `product_id` | Stable product key: P-OFF-&lt;barcode&gt;, P-MND-&lt;S.No&gt;, P-SYN-&lt;code&gt;, P-PRC-&lt;hash&gt; | text |  | PK | no |  |  |
| `gtin` | Barcode only when it passes the GS1 check digit; leading zeros kept | text |  |  | yes |  |  |
| `barcode` | Barcode exactly as in the source, leading zeros kept | text |  |  | no |  |  |
| `gtin_valid` | TRUE when the barcode passes the GS1 check digit | boolean |  |  | no |  |  |
| `product_name` | Product name exactly as in the source | text |  |  | yes |  |  |
| `normalized_product_name` | Lower-case name without punctuation, used for matching only | text |  |  | yes |  |  |
| `brand_id` | Brand key BR-&lt;normalised brand&gt; | text |  | FK → BRAND_DIMENSION | yes |  |  |
| `brand_name` | Brand as written in the source | text |  |  | yes |  |  |
| `product_family` | Product family | text (empty) |  |  | yes |  |  |
| `product_variant` | Product variant | text (empty) |  |  | yes |  |  |
| `flavour` | Flavour | text (empty) |  |  | yes |  |  |
| `formulation` | Formulation | text (empty) |  |  | yes |  |  |
| `category_id` | Category key (CAT-PRJ/OFF/MND-…) | text |  | FK → CATEGORY_DIMENSION | yes |  |  |
| `category` | Category label: app category when one applies, otherwise the source category | text |  |  | yes |  |  |
| `subcategory` | More specific source category (OFF tag or Mendeley sub-category) | text |  |  | yes |  |  |
| `product_type` | Product type | text |  |  | no |  |  |
| `manufacturer` | Manufacturer | text (empty) |  |  | yes |  |  |
| `pack_quantity` | Net quantity of one pack as declared | number | quantity_unit |  | yes |  |  |
| `quantity_unit` | Unit of pack_quantity (g or ml); no g/ml conversion is made | text |  |  | yes |  |  |
| `multipack_count` | Multipack count | text (empty) |  |  | yes |  |  |
| `total_quantity` | Total quantity | text (empty) |  |  | yes |  |  |
| `serving_size` | Serving size the source values refer to | text (empty) | serving_unit |  | yes |  |  |
| `serving_unit` | Serving unit | text (empty) |  |  | yes |  |  |
| `country` | Country | text |  |  | no |  |  |
| `product_image_url` | Product image url | text (empty) |  |  | yes |  |  |
| `product_image_source` | Product image source | text (empty) |  |  | yes |  |  |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | FK → DATA_SOURCE_REGISTER | no |  |  |
| `source_url` | Source url | text |  |  | no |  |  |
| `first_seen_date` | First seen date | text (empty) |  |  | yes |  |  |
| `last_updated_date` | Last updated date | date |  |  | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |
| `data_quality_score` | Share of key fields present (completeness), not accuracy | number | % of key fields present |  | no |  |  |
| `record_type` | What the row is: OFF product, Mendeley candidate, price-only, synthetic | text |  |  | no |  |  |
| `is_synthetic` | TRUE for made-up demo records | boolean |  |  | no |  |  |
| `exclude_from_ml_eval` | TRUE when the row must not be used for real-world ML evaluation | boolean |  |  | no |  |  |

## BRAND_DIMENSION

_One row per normalised brand name, shared by all sources._ Power BI role: DimBrand.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `brand_id` | Brand key BR-&lt;normalised brand&gt; | text |  | PK | no |  |  |
| `brand_name` | Brand as written in the source | text |  |  | no |  |  |
| `normalized_brand_name` | Lower-case brand without punctuation; the brand_id is built from it | text |  |  | no |  |  |
| `parent_company` | Parent company | text (empty) |  |  | yes |  |  |
| `manufacturer` | Manufacturer | text (empty) |  |  | yes |  |  |
| `country` | Country | text (empty) |  |  | yes |  |  |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | FK → DATA_SOURCE_REGISTER | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |

## CATEGORY_DIMENSION

_App categories, Open Food Facts category tags and Mendeley categories._ Power BI role: DimCategory.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `category_id` | Category key (CAT-PRJ/OFF/MND-…) | text |  | PK | no |  |  |
| `category_name` | Category name | text |  |  | no |  |  |
| `parent_category` | Parent category | text |  |  | yes |  |  |
| `subcategory` | More specific source category (OFF tag or Mendeley sub-category) | text (empty) |  |  | yes |  |  |
| `category_description` | Category description | text |  |  | no |  |  |
| `category_specific_scoring_profile` | Category specific scoring profile | text |  |  | no |  |  |
| `source` | Source | text |  |  | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |

## NUTRITION_FACTS

_Long-format nutrition: one row per product × nutrient, original and normalised values._ Power BI role: FactNutrition.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `nutrition_record_id` | Nutrition record id | text |  | PK | no |  |  |
| `product_id` | Stable product key: P-OFF-&lt;barcode&gt;, P-MND-&lt;S.No&gt;, P-SYN-&lt;code&gt;, P-PRC-&lt;hash&gt; | text |  | FK → PRODUCT_MASTER | no |  |  |
| `nutrient_name` | Nutrient code, e.g. energy_kcal, total_sugars_g, sodium_mg | text |  |  | no |  |  |
| `nutrient_value` | Value as given by the source on its own basis (per 100 g/ml for OFF, per serving for Mendeley) | number | nutrient_unit |  | no |  |  |
| `nutrient_unit` | Nutrient unit | text |  |  | no |  |  |
| `original_value_text` | Source value as text, kept so entries like '&lt;0.5' are not lost | text |  |  | no |  |  |
| `basis_quantity` | Basis quantity | number |  |  | no |  |  |
| `basis_unit` | Basis unit | text |  |  | no |  |  |
| `normalized_per_100g` | Value per 100 g (Mendeley: value x 100 / serving size) | number | per 100 g |  | yes |  |  |
| `normalized_per_100ml` | Value per 100 ml for liquids (OFF only) | number | per 100 ml |  | yes |  |  |
| `serving_size` | Serving size the source values refer to | text (empty) | serving_unit |  | yes |  |  |
| `serving_unit` | Serving unit | text (empty) |  |  | yes |  |  |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | FK → DATA_SOURCE_REGISTER | no |  |  |
| `source_url` | Source url | text |  |  | no |  |  |
| `collection_date` | Collection date | date |  |  | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |
| `confidence` | Plausibility flag or caveat for the value | text |  |  | no |  |  |
| `missing_reason` | Why nutrient_value is blank | text (empty) |  |  | yes |  |  |

## INGREDIENT_MASTER

_Distinct ingredients and additives found in product ingredient lists._ Power BI role: DimIngredient.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `ingredient_id` | Ingredient key ING-&lt;n&gt; or ING-ADD-&lt;code&gt; | text |  | PK | no |  |  |
| `ingredient_name` | Ingredient name | text |  |  | no |  |  |
| `normalized_name` | Normalized name | text |  |  | yes |  |  |
| `ingredient_alias` | Ingredient alias | text (empty) |  |  | yes |  |  |
| `ingredient_category` | Ingredient category | text |  |  | yes |  |  |
| `additive_code` | Additive code | text (empty) |  |  | yes |  |  |
| `INS_number` | INS number | text (empty) |  |  | yes |  |  |
| `functional_class` | Functional class | text |  |  | yes |  |  |
| `allergen_flag` | Allergen flag | boolean |  |  | no |  |  |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | FK → DATA_SOURCE_REGISTER | no |  |  |
| `evidence_source` | Evidence source | text |  |  | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |
| `notes` | Notes | text (empty) |  |  | yes |  |  |

## PRODUCT_INGREDIENT_BRIDGE

_Product × ingredient links with order and declared percentage (never invented)._ Power BI role: BridgeProductIngredient.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `product_ingredient_id` | Product ingredient id | text |  | PK | no |  |  |
| `product_id` | Stable product key: P-OFF-&lt;barcode&gt;, P-MND-&lt;S.No&gt;, P-SYN-&lt;code&gt;, P-PRC-&lt;hash&gt; | text |  | FK → PRODUCT_MASTER | no |  |  |
| `ingredient_id` | Ingredient key ING-&lt;n&gt; or ING-ADD-&lt;code&gt; | text |  | FK → INGREDIENT_MASTER | no |  |  |
| `original_ingredient_text` | Original ingredient text | text (empty) |  |  | yes |  |  |
| `ingredient_order` | Position of the ingredient in the declared list (1 = first) | number |  |  | no |  |  |
| `declared_percentage` | Percentage printed on the label; blank when not declared (never estimated) | number | % |  | yes |  |  |
| `percentage_unit` | Percentage unit | text |  |  | yes |  |  |
| `ingredient_role` | Ingredient role | text |  |  | no |  |  |
| `extraction_method` | Extraction method | text |  |  | no |  |  |
| `OCR_confidence` | OCR confidence | text (empty) |  |  | yes |  |  |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | FK → DATA_SOURCE_REGISTER | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |

## ALLERGEN_MASTER

_Allergens from OFF tags plus the app's own allergen keyword list._ Power BI role: DimAllergen.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `allergen_id` | Allergen key | text |  | PK | no |  |  |
| `allergen_name` | Allergen name | text |  |  | no |  |  |
| `allergen_category` | Allergen category | text |  |  | yes |  |  |
| `known_aliases` | Known aliases | text |  |  | yes |  |  |
| `evidence_reference` | Evidence reference | text |  |  | no |  |  |
| `regulatory_reference` | FSSAI regulation and clause the rule comes from | text |  |  | yes |  |  |
| `notes` | Notes | text |  |  | yes |  |  |

## PRODUCT_ALLERGEN_BRIDGE

_Product × allergen declarations. Products with no row have unknown allergen status, not 'none'._ Power BI role: BridgeProductAllergen.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `product_allergen_id` | Product allergen id | text |  | PK | no |  |  |
| `product_id` | Stable product key: P-OFF-&lt;barcode&gt;, P-MND-&lt;S.No&gt;, P-SYN-&lt;code&gt;, P-PRC-&lt;hash&gt; | text |  | FK → PRODUCT_MASTER | no |  |  |
| `allergen_id` | Allergen key | text |  | FK → ALLERGEN_MASTER | no |  |  |
| `declaration_type` | Declaration type | text |  |  | no |  |  |
| `evidence_text` | Evidence text | text (empty) |  |  | yes |  |  |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | FK → DATA_SOURCE_REGISTER | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |

## PRODUCT_CLAIMS

_Claims: rule-engine assessments (FSSAI rules) and unassessed OFF label tags._ Power BI role: BridgeProductClaim.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `claim_id` | Claim id | text |  | PK | no |  |  |
| `product_id` | Stable product key: P-OFF-&lt;barcode&gt;, P-MND-&lt;S.No&gt;, P-SYN-&lt;code&gt;, P-PRC-&lt;hash&gt; | text |  | FK → PRODUCT_MASTER | no |  |  |
| `claim_name` | Claim name | text |  |  | no |  |  |
| `claim_category` | Claim category | text |  |  | no |  |  |
| `front_of_pack_text` | Front of pack text | text |  |  | no |  |  |
| `claim_type` | Claim type | text |  |  | no |  |  |
| `supporting_evidence` | Supporting evidence | text |  |  | yes |  |  |
| `relevant_nutrient` | Relevant nutrient | text |  |  | yes |  |  |
| `regulatory_reference` | FSSAI regulation and clause the rule comes from | text |  |  | yes |  |  |
| `claim_status` | Supported, requires verification, insufficient information or potentially inconsistent | text |  |  | no | VALIDATION_LISTS.claim_statuses |  |
| `verification_notes` | Verification notes | text |  |  | no |  |  |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | FK → DATA_SOURCE_REGISTER | no |  |  |
| `verification_date` | Verification date | date |  |  | yes |  |  |

## PRODUCT_ANALYSIS

_Rule-engine scores for products in the 5 app categories._ Power BI role: FactAnalysis.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `analysis_id` | Analysis id | text |  | PK | no |  |  |
| `product_id` | Stable product key: P-OFF-&lt;barcode&gt;, P-MND-&lt;S.No&gt;, P-SYN-&lt;code&gt;, P-PRC-&lt;hash&gt; | text |  | FK → PRODUCT_MASTER | no |  |  |
| `analysis_date` | Analysis date | date |  |  | no |  |  |
| `nutrition_score` | Nutrition sub-score 0-100 (rule-based) | number |  |  | yes |  |  |
| `ingredient_intelligence_score` | Ingredient intelligence score | number |  |  | yes |  |  |
| `transparency_score` | Transparency score | number |  |  | no |  |  |
| `claim_verification_score` | Claim verification score | number |  |  | yes |  |  |
| `combined_score` | Overall 0-100 decision-support score from the rule engine (prototype) | number |  |  | yes |  |  |
| `grade` | Grade | text |  |  | yes |  |  |
| `data_status` | Data status | text |  |  | no |  |  |
| `score_coverage` | Score coverage | number |  |  | no |  |  |
| `scoring_method` | Scoring method | text |  |  | no |  |  |
| `category_profile` | Category profile | text |  |  | no |  |  |
| `explanation` | Explanation | text |  |  | no |  |  |
| `limitations` | Limitations | text |  |  | no |  |  |
| `model_version` | Model version | text |  |  | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |

## RETAILER_DIMENSION

_Retailers that appear in real price observations._ Power BI role: DimRetailer.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `retailer_id` | Retailer key RET-&lt;n&gt; | text |  | PK | no |  |  |
| `retailer_name` | Retailer name | text |  |  | no |  |  |
| `retailer_website` | Retailer website | text (empty) |  |  | yes |  |  |
| `country` | Country | text |  |  | no |  |  |
| `source_authorization_status` | Source authorization status | text |  |  | no |  |  |
| `acquisition_method` | Acquisition method | text |  |  | no |  |  |
| `supported_status` | Supported status | text |  |  | no |  |  |
| `notes` | Notes | text (empty) |  |  | yes |  |  |

## PRODUCT_PRICE_OBSERVATIONS

_Real price rows only: 21 invoice-backed purchases and 80 unverified workbook rows (one day). Not live prices._ Power BI role: FactPriceObservation.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `price_observation_id` | Price observation id | text |  | PK | no |  |  |
| `product_id` | Stable product key: P-OFF-&lt;barcode&gt;, P-MND-&lt;S.No&gt;, P-SYN-&lt;code&gt;, P-PRC-&lt;hash&gt; | text |  | FK → PRODUCT_MASTER | no |  |  |
| `retailer_id` | Retailer key RET-&lt;n&gt; | text |  | FK → RETAILER_DIMENSION | no |  |  |
| `retailer_name` | Retailer name | text |  |  | no |  |  |
| `retailer_product_id` | Retailer product id | text (empty) |  |  | yes |  |  |
| `retailer_listing_url` | Retailer listing url | text (empty) |  |  | yes |  |  |
| `original_product_url` | Original product url | text (empty) |  |  | yes |  |  |
| `canonical_product_url` | Canonical product url | text (empty) |  |  | yes |  |  |
| `listed_product_name` | Listed product name | text |  |  | no |  |  |
| `listed_variant` | Listed variant | text (empty) |  |  | yes |  |  |
| `listed_pack_quantity` | Total quantity of the observed pack (a multipack such as 5 x 40 ml gives 200) | number |  |  | yes |  |  |
| `listed_quantity_unit` | Listed quantity unit | text |  |  | yes |  |  |
| `listed_multipack_count` | Number of units in a multipack (5 for '5 x 40 ml'); blank for a single pack | number |  |  | yes |  |  |
| `selling_price` | Price paid or listed, INR | number | INR |  | no |  |  |
| `mrp` | Maximum retail price printed or listed, INR | number | INR |  | yes |  |  |
| `currency` | Currency | text |  |  | no |  |  |
| `price_per_100g` | Selling_price per 100 g of the observed pack | number | INR per 100 g |  | yes |  |  |
| `price_per_100ml` | Price per 100ml | number | INR per 100 ml |  | yes |  |  |
| `availability` | Availability | text (empty) |  |  | yes |  |  |
| `location` | Location | text |  |  | no |  |  |
| `postal_code` | Postal code | text (empty) |  |  | yes |  |  |
| `observation_timestamp` | Date the price was observed or invoiced | date |  |  | no |  |  |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | FK → DATA_SOURCE_REGISTER | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |
| `matching_confidence` | Matching confidence | text |  |  | no |  |  |
| `evidence_ref` | Evidence ref | text |  |  | no |  |  |

## PRODUCT_MATCHING

_Candidate identity matches between sources. Similarity alone is never an exact match._ Power BI role: BridgeProductMatching.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `matching_id` | Matching id | text |  | PK | no |  |  |
| `source_product_id` | Source product id | text |  | FK → PRODUCT_MASTER | no |  |  |
| `candidate_product_id` | Candidate product id | text |  | FK → PRODUCT_MASTER | no |  |  |
| `barcode_match` | Barcode match | text |  |  | no |  |  |
| `brand_match` | Brand match | boolean |  |  | no |  |  |
| `name_similarity` | Token-sort similarity of brand + name, 0-1; not proof of identity | number |  |  | no |  |  |
| `variant_match` | Variant match | text |  |  | no |  |  |
| `pack_size_match` | Pack size match | text |  |  | no |  |  |
| `quantity_match` | Quantity match | text |  |  | no |  |  |
| `matching_method` | Matching method | text |  |  | no |  |  |
| `matching_confidence` | Matching confidence | text |  |  | no |  |  |
| `match_classification` | Exact, probable, different variant, alternative product or unresolved | text |  |  | no | VALIDATION_LISTS.matching_classifications |  |
| `review_status` | Review status | text |  |  | no |  |  |
| `reviewer_notes` | Reviewer notes | text (empty) |  |  | yes |  |  |

## PRODUCT_RECOMMENDATIONS

_Empty on purpose: the app computes alternatives on request and none have been evaluated or stored._ Power BI role: reference only.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `recommendation_id` | Recommendation id | text (empty) |  | PK | yes |  |  |
| `original_product_id` | Original product id | text (empty) |  | FK → PRODUCT_MASTER | yes |  |  |
| `recommended_product_id` | Recommended product id | text (empty) |  | FK → PRODUCT_MASTER | yes |  |  |
| `category_match` | Category match | text (empty) |  |  | yes |  |  |
| `nutrition_comparison` | Nutrition comparison | text (empty) |  |  | yes |  |  |
| `ingredient_comparison` | Ingredient comparison | text (empty) |  |  | yes |  |  |
| `price_comparison` | Price comparison | text (empty) |  |  | yes |  |  |
| `recommendation_score` | Recommendation score | text (empty) |  |  | yes |  |  |
| `ranking` | Ranking | text (empty) |  |  | yes |  |  |
| `explanation` | Explanation | text (empty) |  |  | yes |  |  |
| `recommendation_type` | Recommendation type | text (empty) |  |  | yes |  |  |
| `model_version` | Model version | text (empty) |  |  | yes |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text (empty) |  |  | yes |  |  |

## IMAGE_OCR_DATA

_Real pack photos used in evaluation v1, with the measured OCR outcome._ Power BI role: reference only.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `image_id` | Image id | text |  | PK | no |  |  |
| `product_id` | Stable product key: P-OFF-&lt;barcode&gt;, P-MND-&lt;S.No&gt;, P-SYN-&lt;code&gt;, P-PRC-&lt;hash&gt; | text |  | FK → PRODUCT_MASTER | no |  |  |
| `image_type` | Image type | text |  |  | no |  |  |
| `image_url_or_path` | Image url or path | text |  |  | no |  |  |
| `image_source` | Image source | text |  |  | no |  |  |
| `image_rights_status` | Image rights status | text |  |  | no |  |  |
| `image_collection_date` | Image collection date | date |  |  | no |  |  |
| `OCR_engine` | OCR engine | text |  |  | no |  |  |
| `OCR_text` | OCR text | text (empty) |  |  | yes |  |  |
| `extracted_ingredients` | Extracted ingredients | text (empty) |  |  | yes |  |  |
| `extracted_nutrition` | Extracted nutrition | text |  |  | yes |  |  |
| `extraction_confidence` | Extraction confidence | text (empty) |  |  | yes |  |  |
| `correction_status` | Correction status | text |  |  | no |  |  |
| `reviewer_notes` | Reviewer notes | text |  |  | no |  |  |

## FOOD_COMPOSITION_REFERENCE

_Empty: no FooDB or INDB file is available locally; nothing was downloaded._ Power BI role: reference only.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `reference_id` | Reference id | text (empty) |  | PK | yes |  |  |
| `food_name` | Food name | text (empty) |  |  | yes |  |  |
| `compound_name` | Compound name | text (empty) |  |  | yes |  |  |
| `nutrient_name` | Nutrient code, e.g. energy_kcal, total_sugars_g, sodium_mg | text (empty) |  |  | yes |  |  |
| `nutrient_value` | Value as given by the source on its own basis (per 100 g/ml for OFF, per serving for Mendeley) | text (empty) | nutrient_unit |  | yes |  |  |
| `unit` | Unit | text (empty) |  |  | yes |  |  |
| `food_category` | Food category | text (empty) |  |  | yes |  |  |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text (empty) |  | FK → DATA_SOURCE_REGISTER | yes |  |  |
| `source_record_id` | Source record id | text (empty) |  |  | yes |  |  |
| `license` | Licence under which the source may be used | text (empty) |  |  | yes |  |  |
| `evidence_reference` | Evidence reference | text (empty) |  |  | yes |  |  |
| `applicability` | Applicability | text (empty) |  |  | yes |  |  |
| `limitations` | Limitations | text (empty) |  |  | yes |  |  |

## FOOD_IMAGE_ML_REFERENCE

_Empty: Nutrition5k was not downloaded (181 GB archive; task restriction)._ Power BI role: reference only.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `image_record_id` | Image record id | text (empty) |  | PK | yes |  |  |
| `dataset_name` | Dataset name | text (empty) |  |  | yes |  |  |
| `source_record_id` | Source record id | text (empty) |  |  | yes |  |  |
| `food_description` | Food description | text (empty) |  |  | yes |  |  |
| `image_type` | Image type | text (empty) |  |  | yes |  |  |
| `modality` | Modality | text (empty) |  |  | yes |  |  |
| `annotation_type` | Annotation type | text (empty) |  |  | yes |  |  |
| `energy_kcal` | Energy kcal | text (empty) |  |  | yes |  |  |
| `protein_g` | Protein g | text (empty) |  |  | yes |  |  |
| `carbohydrate_g` | Carbohydrate g | text (empty) |  |  | yes |  |  |
| `fat_g` | Fat g | text (empty) |  |  | yes |  |  |
| `dataset_split` | Train / validation / test / external_test; blank until a legitimate split exists | text (empty) |  |  | yes |  |  |
| `license` | Licence under which the source may be used | text (empty) |  |  | yes |  |  |
| `applicability` | Applicability | text (empty) |  |  | yes |  |  |
| `limitations` | Limitations | text (empty) |  |  | yes |  |  |

## ML_TRAINING_DATA

_Labelled examples that exist today. No split is assigned yet (no legitimate split has been made); synthetic records excluded._ Power BI role: reference only.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `sample_id` | Sample id | text |  | PK | no |  |  |
| `product_id` | Stable product key: P-OFF-&lt;barcode&gt;, P-MND-&lt;S.No&gt;, P-SYN-&lt;code&gt;, P-PRC-&lt;hash&gt; | text |  | FK → PRODUCT_MASTER | yes |  |  |
| `sample_type` | Sample type | text |  |  | no |  |  |
| `input_text` | Input text | text |  |  | no |  |  |
| `input_image_reference` | Input image reference | text (empty) |  |  | yes |  |  |
| `category_label` | Category label; weak label unless annotation_status says reviewed | text |  |  | yes |  | label/target |
| `ingredient_label` | Ingredient label | text |  |  | yes |  | label/target |
| `claim_label` | Claim label | text |  |  | yes |  | label/target |
| `target_variable` | Target variable | text |  |  | no |  | label/target |
| `annotation_source` | Annotation source | text |  |  | no |  |  |
| `annotation_status` | Annotation status | text |  |  | no |  |  |
| `dataset_split` | Train / validation / test / external_test; blank until a legitimate split exists | text (empty) |  |  | yes |  |  |
| `leakage_group` | Group key (brand) that must stay within one split | text |  |  | yes |  | group key for leakage-safe splits |
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | FK → DATA_SOURCE_REGISTER | no |  |  |

## ML_MODEL_REGISTER

_Every analysis component, its true type and only measured metrics._ Power BI role: FactModelEvaluation.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `model_id` | Model id | text |  | PK | no |  |  |
| `model_name` | Model name | text |  |  | no |  |  |
| `task` | Task | text |  |  | no |  |  |
| `algorithm` | Algorithm | text |  |  | no |  |  |
| `training_dataset` | Training dataset | text |  |  | yes |  |  |
| `dataset_version` | Dataset version | text |  |  | yes |  |  |
| `training_date` | Training date | text (empty) |  |  | yes |  |  |
| `feature_set` | Feature set | text |  |  | no |  |  |
| `target_label` | Target label | text |  |  | no |  | label/target |
| `precision` | Precision | number |  |  | yes |  |  |
| `recall` | Recall | number |  |  | yes |  |  |
| `f1_score` | F1 score | number |  |  | yes |  |  |
| `macro_f1` | Macro f1 | text (empty) |  |  | yes |  |  |
| `accuracy` | Accuracy | number |  |  | yes |  |  |
| `evaluation_method` | Evaluation method | text |  |  | no |  |  |
| `test_population` | Test population | text |  |  | yes |  |  |
| `unseen_brand_evaluation` | Unseen brand evaluation | text |  |  | no |  |  |
| `limitations` | Limitations | text |  |  | no |  |  |
| `model_status` | Model status | text |  |  | no |  |  |

## DATA_QUALITY_REPORT

_Aggregated quality checks per table and field._ Power BI role: FactDataQuality.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `quality_check_id` | Quality check id | text |  | PK | no |  |  |
| `table_name` | Table name | text |  |  | no |  |  |
| `field_name` | Field name | text |  |  | no |  |  |
| `check_type` | Check type | text |  |  | no |  |  |
| `total_records` | Total records | number |  |  | no |  |  |
| `valid_records` | Valid records | number |  |  | yes |  |  |
| `invalid_records` | Invalid records | number |  |  | yes |  |  |
| `missing_records` | Missing records | number |  |  | yes |  |  |
| `duplicate_records` | Duplicate records | number |  |  | yes |  |  |
| `completeness_percentage` | Share of records with a value in the field | number | % |  | no |  |  |
| `quality_status` | Quality status | text |  |  | no |  |  |
| `issue_description` | Issue description | text |  |  | no |  |  |
| `recommended_action` | Recommended action | text |  |  | no |  |  |
| `audit_date` | Audit date | date |  |  | no |  |  |

## PROJECT_PROGRESS_TRACKER

_Sole-developer tracker of the 14 roadmap phases (effort in days)._ Power BI role: reference only.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `task_id` | Task id | text |  | PK | no |  |  |
| `workstream` | Workstream | text |  |  | no |  |  |
| `task_name` | Task name | text |  |  | no |  |  |
| `description` | Description | text |  |  | no |  |  |
| `priority` | Priority | text |  |  | no | VALIDATION_LISTS.priority_levels |  |
| `status` | Status | text |  |  | no | VALIDATION_LISTS.task_statuses |  |
| `dependency` | Dependency | text |  |  | yes |  |  |
| `planned_start` | Planned start | text (empty) |  |  | yes |  |  |
| `planned_end` | Planned end | text (empty) |  |  | yes |  |  |
| `actual_start` | Actual start | date |  |  | yes |  |  |
| `actual_end` | Actual end | date |  |  | yes |  |  |
| `estimated_effort` | Estimated effort | number | days |  | no |  |  |
| `actual_effort` | Actual effort | number | days |  | yes |  |  |
| `completion_percentage` | Completion percentage | number |  |  | no |  |  |
| `evidence_or_file_reference` | Evidence or file reference | text |  |  | yes |  |  |
| `pending_issue` | Pending issue | text |  |  | yes |  |  |
| `next_action` | Next action | text |  |  | no |  |  |

## POWER_BI_KPI_REFERENCE

_KPI definitions for the Power BI pages._ Power BI role: reference only.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `kpi_id` | Kpi id | text |  | PK | no |  |  |
| `kpi_name` | Kpi name | text |  |  | no |  |  |
| `business_question` | Business question | text |  |  | no |  |  |
| `definition` | Definition | text |  |  | no |  |  |
| `calculation_logic` | Calculation logic | text |  |  | no |  |  |
| `source_table` | Source table | text |  |  | no |  |  |
| `source_column` | Source column | text |  |  | no |  |  |
| `unit` | Unit | text |  |  | no |  |  |
| `aggregation_method` | Aggregation method | text |  |  | no |  |  |
| `interpretation` | Interpretation | text |  |  | no |  |  |
| `limitations` | Limitations | text |  |  | no |  |  |

## RESEARCH_AND_EVIDENCE_REGISTER

_References behind the methodology and data sources._ Power BI role: reference only.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `evidence_id` | Evidence id | text |  | PK | no |  |  |
| `research_question` | Research question | text |  |  | no |  |  |
| `reference_title` | Reference title | text |  |  | no |  |  |
| `author` | Author | text |  |  | no |  |  |
| `publication_year` | Publication year | number |  |  | no |  |  |
| `publication_or_source` | Publication or source | text |  |  | no |  |  |
| `DOI_or_URL` | DOI or URL | text |  |  | yes |  |  |
| `methodology` | Methodology | text |  |  | no |  |  |
| `relevant_finding` | Relevant finding | text |  |  | no |  |  |
| `project_application` | Project application | text |  |  | no |  |  |
| `limitations` | Limitations | text |  |  | no |  |  |
| `evidence_strength` | Evidence strength | text |  |  | no |  |  |
| `license` | Licence under which the source may be used | text |  |  | no |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |

## DATA_SOURCE_REGISTER

_Every source with licence, reuse status and limitations._ Power BI role: DimSource.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `source_id` | Source key (DATA_SOURCE_REGISTER) | text |  | PK | no |  |  |
| `source_name` | Source name | text |  |  | no |  |  |
| `source_type` | Source type | text |  |  | no |  |  |
| `source_url` | Source url | text |  |  | yes |  |  |
| `dataset_name` | Dataset name | text |  |  | yes |  |  |
| `license` | Licence under which the source may be used | text |  |  | no |  |  |
| `permitted_usage` | Permitted usage | text |  |  | no |  |  |
| `commercial_reuse_status` | Whether commercial reuse is allowed | text |  |  | no |  |  |
| `acquisition_method` | Acquisition method | text |  |  | no |  |  |
| `collection_date` | Collection date | date |  |  | yes |  |  |
| `update_frequency` | Update frequency | text |  |  | yes |  |  |
| `record_count` | Record count | number |  |  | yes |  |  |
| `field_coverage` | Field coverage | text |  |  | yes |  |  |
| `quality_rating` | Quality rating | text |  |  | yes |  |  |
| `verification_status` | Evidence level of the row (none verified against a pack yet) | text |  |  | no |  |  |
| `limitations` | Limitations | text |  |  | no |  |  |
| `provenance_notes` | Provenance notes | text |  |  | yes |  |  |

## VALIDATION_LISTS

_Controlled vocabularies used by the Excel data validations._ Power BI role: reference only.

| Column | Description | Type | Unit | Keys | Nullable | Allowed values | ML usage |
|---|---|---|---|---|---|---|---|
| `product_categories` | Product categories | text |  |  | yes |  |  |
| `nutrient_units` | Nutrient units | text |  |  | yes |  |  |
| `quantity_units` | Quantity units | text |  |  | yes |  |  |
| `verification_statuses` | Verification statuses | text |  |  | yes |  |  |
| `claim_statuses` | Claim statuses | text |  |  | yes |  |  |
| `matching_classifications` | Matching classifications | text |  |  | yes |  |  |
| `dataset_split_names` | Dataset split names | text |  |  | yes |  |  |
| `source_types` | Source types | text |  |  | yes |  |  |
| `retailers` | Retailers | text |  |  | no |  |  |
| `task_statuses` | Task statuses | text |  |  | yes |  |  |
| `priority_levels` | Priority levels | text |  |  | yes |  |  |
