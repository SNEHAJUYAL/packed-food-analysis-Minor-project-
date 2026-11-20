# Additional Dataset Source Assessment

Audit date: 20 Nov 2026. Desk research only: public pages and search results were read, nothing was
downloaded. Items marked **unverified** could not be confirmed from a primary page in this audit.

## Summary

| Source | Entity it describes | Counts toward packaged-product target? | Best use |
|---|---|---|---|
| FooDB | food compounds and nutrients of generic foods | **No** | ingredient / compound knowledge, non-commercial only |
| Nutrition5k | photographed prepared dishes (plates) | **No** | separate computer-vision experiment |
| Daily Food and Nutrition (Kaggle) | meal-level food items with portions | **No** | supplementary meal analytics |
| Indian Packaged Foods (Mendeley, 852) | Indian packaged products | Yes, as **unverified candidates**, after de-duplication against OFF | catalogue + cross-check of OFF values |

## 1. FooDB

| Aspect | Finding |
|---|---|
| Publisher | The Metabolomics Innovation Centre (Wishart group), foodb.ca, version 1.0 |
| Content | Foods, food constituents and chemical compounds with concentrations; nutrient and compound records, not products. Published analyses cite about 70,900 compounds (70,926 / 70,855 depending on version) |
| Licence | **CC BY-NC 4.0** for all data and metadata (foodb.ca compliance page). **Commercial reuse is not permitted without permission from the authors.** An academic minor project is non-commercial; any commercial follow-on (app store, paid service) needs written permission |
| Fit | Ingredient intelligence: link normalised ingredient names (e.g. "cocoa", "turmeric") to compound and nutrient knowledge. Not Indian, not packaged, no brands or barcodes |
| Training | not a labelled training source for the project's tasks |
| Validation | can support plausibility checks of ingredient classes; weak |
| Power BI | possible as a separate reference table; must carry the NC licence |
| Update frequency | infrequent (version 1.0) |
| Overlap | none with product catalogues |

## 2. Nutrition5k (Google Research)

| Aspect | Finding |
|---|---|
| Content | Real cafeteria dishes with overhead RGB-D images, side-angle videos, ingredient-level weights and nutrition (kcal, fat, carbohydrate, protein); official train/test split |
| Size | The CVPR 2021 paper lists **5,066** unique dishes; the brief quotes 5,006. The difference is **unverified**; check the repository README. The full archive size (~181 GB in the brief) was not confirmed in this audit |
| Geography | Google cafeterias in California, USA: Western prepared meals, **no Indian packaged-food labels** |
| Licence | CC BY 4.0 per mirrors and Papers with Code; confirm in the official GitHub repository (**unverified at source**) |
| Fit | A clearly separated visual nutrition-estimation experiment only. It does not help read pack labels (the project's OCR problem) |
| Training / validation | yes for dish-level image models, with its official split; not for packaged-product tasks |
| Power BI | not useful beyond a model-evaluation page |
| Constraint | Do not download the full archive (task restriction); if ever used, use a documented subset |

## 3. Daily Food and Nutrition Dataset (Kaggle `adilshamim8/daily-food-and-nutrition-dataset`)

| Aspect | Finding |
|---|---|
| Content | Food items with category, kcal, protein, carbohydrate, fat, fibre, sugar, sodium, cholesterol, meal type, water intake (local copy: 651 lines, see UPLOADED_DATASET_QUALITY_AUDIT.md) |
| Licence | **Unverified**: not in the file and not found in search. Check the Kaggle "License" field before any reuse or redistribution |
| Provenance | unknown collection method; portions written into names; values look like generic reference values, not measured |
| Fit | meal-level analytics only; no brand, barcode, ingredients, pack size or price |
| Training / validation | not suitable for the project's models |
| Power BI | an optional, clearly separate exploratory page |

## 4. Indian Packaged Foods Nutritional Composition Dataset (Mendeley)

| Aspect | Finding |
|---|---|
| Identity | Mendeley Data, DOI 10.17632/rhswn9z9xr.1, version 1, June 2026; contributors listed on Mendeley: Duddela Sai Prashanth, Ananya Devadiga, Saathwik Saathwik |
| Content | 852 Indian packaged products, 25 columns, per-serving nutrients, ingredients, price without pack size |
| Licence | CC BY 4.0 per the README; confirm on the Mendeley page (**unverified at source**) |
| Quality | see UPLOADED_DATASET_QUALITY_AUDIT.md: no barcodes, per-serving basis, ambiguous zeros, provenance on 2–3 rows only, collected Oct 2025 |
| Overlap | ~67–138 rows probably also in OFF India (brand + name), none confirmable |

## 5. Recap of earlier sources (from DATASET_50K_FEASIBILITY_REPORT.md)

Open Food Facts and PackSense India are the same underlying data (PackSense is an OFF copy). INDB / Anuvaad
is food-composition reference data. Shelfpedia and OpenMRP could not be found.

Sources: [FooDB compliance](https://foodb.ca/compliance), [FooDB compound counts](https://pmc.ncbi.nlm.nih.gov/articles/PMC10900296/), [Nutrition5k paper](https://arxiv.org/abs/2103.03375), [Nutrition5k CVPR](https://openaccess.thecvf.com/content/CVPR2021/html/Thames_Nutrition5k_Towards_Automatic_Nutritional_Understanding_of_Generic_Food_CVPR_2021_paper.html), [Papers with Code](https://cs.paperswithcode.com/dataset/nutrition5k), [Mendeley dataset](https://data.mendeley.com/datasets/rhswn9z9xr/1), [Kaggle Daily Food](https://www.kaggle.com/datasets/adilshamim8/daily-food-and-nutrition-dataset).
