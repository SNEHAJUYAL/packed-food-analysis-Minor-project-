# Dataset Integration and Usage Matrix

Audit date: 20 Nov 2026. Recommendation only; nothing was imported or merged.

## 1. Entity types are not interchangeable

| Entity | Example source | Counts toward the packaged-product target? |
|---|---|---|
| Physical packaged product (SKU: brand + variant + pack size) | OFF India, Mendeley 852, team workbooks | **Yes**, once each after de-duplication |
| Product variant | a column on the product | no (not a new product unless pack size or formulation differs) |
| Retailer listing | a shop page for one SKU | no |
| Price observation | Zepto invoices, price entry sheet | no |
| Nutrition record | one nutrient value of one product | no |
| Ingredient / claim annotation | gold label sets | no |
| Food-composition record | FooDB, INDB | **no** |
| Prepared-dish plate | Nutrition5k | **no** |
| Meal record | Daily Food and Nutrition | **no** |
| ML training example | rows in a split manifest | no |

## 2. Separate analytical datasets

| Dataset | Sources | Purpose | Licence obligations | Status |
|---|---|---|---|---|
| `packaged_product_master` | OFF India (snapshot 19 Nov 2026, 26,305 rows in `~/Downloads/powerbi_dataset`), Mendeley 852 (unverified candidates), team workbooks (~85) | catalogue | ODbL share-alike (OFF); CC BY (Mendeley, attribution via DOI); team-owned | OFF built; others not integrated |
| `ingredient_knowledge_base` | project dictionaries (`data/reference/`), FooDB | ingredient and compound knowledge | FooDB **CC BY-NC**: non-commercial only | not built |
| `nutrition_reference_data` | INDB / Anuvaad, FSSAI / ICMR-NIN thresholds | plausibility and thresholds | INDB licence unverified | thresholds only |
| `food_image_dataset` | Nutrition5k (subset only), OFF pack photos (CC BY-SA) | vision experiments | CC BY / CC BY-SA | 57 OFF photos used in evaluation |
| `daily_nutrition_dataset` | Kaggle Daily Food | meal analytics | **unverified** | original file only |
| `price_observations` | Zepto invoices (21), workbook (80, unverified), price entry sheet (empty) | value analysis | team-owned | 101 rows |
| `product_annotations` | pack-check sheet, gold sets | supervised labels | team-owned | pack-check empty |

## 3. Usage matrix

| Source | Catalogue | ML training | ML validation | Computer vision | Ingredient intelligence | Power BI |
|---|---|---|---|---|---|---|
| OFF India | ✔ main | ✔ weak labels (category, Nutri-Score) | reference only | pack photos (CC BY-SA) | ✔ ingredient texts | ✔ |
| PackSense India | cross-check only (same data as OFF) | ✖ | ✖ | ✖ | ✖ (no ingredients) | coverage page only |
| Mendeley 852 | ✔ candidates, flagged unverified, per-100 g scaled | ✔ category classifier (independent of OFF brands) | ✔ independent check of OFF values on probable matches | ✖ | ✔ ingredient texts | ✔ with its own source key |
| FooDB | ✖ | ✖ | ✖ | ✖ | ✔ non-commercial | optional reference table |
| INDB | ✖ | ✖ | plausibility | ✖ | ✔ | ✖ |
| Nutrition5k | ✖ | separate experiment only | its own test split | ✔ | ✖ | model page only |
| Daily Food | ✖ | ✖ | ✖ | ✖ | ✖ | optional exploratory page |
| Team workbooks / invoices | ✔ (~85) | ✖ | pack-check later | ✖ | ✔ claims | ✔ prices |

## 4. Overlap and duplicate-counting rules

1. OFF and PackSense: count OFF only.
2. Mendeley vs OFF: no barcodes; 67–138 probable matches by brand + name. Keep a `probable_match_off`
   link, do not merge, count the Mendeley row as a separate unverified candidate until a barcode or pack
   size resolves it.
3. The two identical packaged-food CSV uploads: count once (same SHA-256).
4. Within Mendeley: 9 repeated name + brand pairs; keep both rows (likely different pack sizes) and flag.
5. Daily Food: 54 duplicate rows; analyse the de-duplicated copy only, keep the original.

## 5. Honest count

About 26,300 OFF India products + up to 852 Mendeley candidates (of which up to ~138 may be OFF duplicates)
+ ~85 team candidates ≈ **26,900–27,200 packaged-product records, all unverified**. FooDB compounds,
Nutrition5k plates and meal records add **zero** to this count.

## 6. Recommendations

* Build the category classifier on OFF with brand-held-out splits and use Mendeley as an **external test
  set** (different collectors, Indian brands): the strongest available evidence of generalisation.
* Keep FooDB out of anything that may become commercial.
* Use Nutrition5k only if a visual-estimation experiment is explicitly in scope.
* Confirm the Mendeley, Kaggle, INDB and Nutrition5k licences on their own pages before redistribution.
