# Uploaded Dataset Quality Audit

Audit date: 20 Nov 2026. Audit only: the files were read in place from `/Users/snehajuyal/Downloads/` and
were not copied, imported, cleaned or changed. Checks were run with the project's own Python (pandas,
rapidfuzz) from the session scratchpad.

| File | Size | SHA-256 (first 16) |
|---|---:|---|
| `packaged_foods_india.csv` | 331,383 B | f64832743d4918c4 |
| `packaged_foods_india-Ieivcg.csv` | 331,383 B | f64832743d4918c4 |
| `daily_food_nutrition_dataset.csv` | 47,526 B | — |
| `Readme.md` | 937 B | — |

## 1. The two packaged-food CSVs are identical

Same size and same SHA-256 (`f64832743d4918c428aab31fb8a3681cd2dee89f3c5f305185ec0edfabe8f303`). **Count
them once.** The `-Ieivcg` suffix is a download-duplicate name.

## 2. Indian packaged foods (852 rows) vs its README

| README says | Observed | Match? |
|---|---|---|
| 852 records | 852 data rows, 853 lines, `S.No` 1–852 unique | yes |
| 25 variables | 25 columns, same names and order | yes |
| CSV UTF-8 | UTF-8, every row has 25 fields, standard parser reads it | yes |
| CC BY 4.0 | stated in README; the README names **no creator**. The Mendeley listing (DOI 10.17632/rhswn9z9xr.1, June 2026) names Duddela Sai Prashanth, Ananya Devadiga and Saathwik Saathwik as contributors; use that DOI for attribution, after checking the licence on the Mendeley page itself | licence unverified at source |

### Content and quality

| Check | Result |
|---|---|
| Unique item names | 843 (9 repeated); 9 repeated name + brand pairs, several with different prices (e.g. "Britannia Milk Bikis Biscuits" ₹55 and ₹90; "Raw Pressery Valencia Orange" ₹399 and ₹150), i.e. probably different pack sizes that the file does not record |
| Full-row duplicates | 0 |
| Brands | 264 |
| Categories | 13: CHOCOLATE 193, SNACKS 138, INSTANT FOOD 133, JUICE 118, BISCUIT 114, ICEREAMES 37 (typo for ice creams), SWEETS 33, CAKE 27, SPREAD 20, SAUCE 19, DAIRY 11, WAFFLE 6, WAFER 3; 198 sub-categories |
| Barcode / GTIN | **none** (no column) |
| Pack size | **none**; only `Serving_Size_g` (2 to 585.77 g) |
| Nutrition basis | **per serving**, not per 100 g: serving size varies by row, so values must be scaled by 100 / serving before comparison with OFF |
| Ingredients | present on all 852 rows |
| Missing values | Calories 1, macros 1, sat fat 3, trans fat 3, sugar 5, sodium 5, fibre 4, cholesterol 13, calcium 6, vitamin 5, iron 7, price 7 |
| Zeros that probably mean "not declared" | trans fat 583, fibre 600, cholesterol 583, calcium 744, iron 787 rows are 0. These cannot be told apart from true zeros; treat as unknown unless the label is checked |
| Non-numeric nutrient values | 21 distinct forms such as `<0.5`, `<1`, `<650`, `7,65`, `9,4` (decimal comma), and corrupt values `4L8`, `5.928.8` |
| `Vitamin` column | free text mixing several vitamins and units in one cell (e.g. "Vitamin B1 (mg) 0.3, Vitamin B2 (mg0 0.3, …"), also `0` |
| Energy check | kcal vs 4/4/9 × carbs/protein/fat: median ratio 1.00; 49 rows outside 0.8–1.2 |
| Internal consistency | sugar > carbohydrate on 18 rows; carbs + protein + fat > serving size on 17 rows |
| Price | `Price_INR` present on 845 rows, but no pack size, retailer, date or location: **not a price observation** and not usable for price per 100 g |
| Provenance | `Source_of_Data` filled on 2 rows (ZEPTO, BLINKIT); `Collection_Date` on 3 rows (23–28 Oct **2025**); `Collected_By` and `Remarks` empty on all rows |

### Overlap with Open Food Facts

No barcodes, so overlap can only be estimated by brand + name. Compared with the 26,305 OFF India products in
`~/Downloads/powerbi_dataset/DimProduct.csv` (OFF snapshot 19 Nov 2026):

* 707 of 852 rows have a brand spelled the same way in OFF.
* Name similarity (token-sort ratio, brand + name) ≥ 95: **34** rows; ≥ 90: **67**; ≥ 85: **138**; ≥ 80: 222.
* A more lenient token-set measure gives 426 at ≥ 90, which overstates matches.

So between about **67 and 138 rows probably duplicate an OFF product**; none can be confirmed as the same
SKU without a barcode or pack size. They must be kept as "probable match, unresolved", not merged.

### Verdict

High relevance (Indian packaged products with ingredients), **unverified** and per-serving. Usable as a
candidate catalogue source and as an independent cross-check of OFF values after per-100 g scaling. Not
usable as verified ground truth or as price observations.

## 3. Daily Food and Nutrition CSV

| Check | Result |
|---|---|
| Lines | 651 data lines + header; 12 columns |
| Malformed rows | **6** with 13 fields: lines 21 ("Milk (2%, 1 cup)"), 50 ("Tea (Green, 1 cup)"), 235 ("Mustard (1 tbsp, yellow)"), 238 ("Spinach (1 cup, raw)"), 378 ("Margarita (1 drink, 4oz)"), 445 ("Sugar (1 tsp, in broth)"). Cause: a comma inside an unquoted food name. A standard parser raises an error. They can be repaired by re-joining the first two fields, in a separate corrected copy; the original must stay as is |
| Parsed well-formed rows | 645 |
| Exact duplicate rows | 54 among the 645 |
| Repeated food names | 58 |
| Missing values | none in the 645 parsed rows |
| Units | per **portion** stated in the name (619 names contain a portion such as "(2 large)"); not per 100 g |
| Categories | 46 (Condiment 120, Vegetable 70, Grain 59, Beverage 54, …); meal type Dinner 224, Snack 180, Lunch 148, Breakfast 92, Side 1 |
| Zeros | water intake 0 on 497 rows; cholesterol 0 on 381 |
| Identity fields | no brand, barcode, ingredients, pack size or price |
| Licence | not stated in the file; the Kaggle page licence could not be confirmed (unverified) |

Verdict: low relevance to packaged-product intelligence; usable only for a separate meal-level analytics
exercise once the licence is confirmed.

## 4. Readme.md

Describes only the packaged-food dataset. No author, version, DOI, collection method or date range.
