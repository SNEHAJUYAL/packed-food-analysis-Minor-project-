# FDI evaluation results (generated)

Dataset `data/eval/fdi_eval_v1.jsonl` (sha256 16358226ab616d0f), records {'nutriscore': 1953, 'label_photo': 57, 'shop_page': 12}.
Field tolerance: within 5 % or absolute (energy 5 kcal, sodium 10 mg, others 0.2 g). Re-run: `PYTHONPATH=src .venv/bin/python -m evaluation.fdi_eval`.

## 1. Nutrition score vs Nutri-Score (agreement with a reference scheme, not health truth)

- Compared: 1712 products (funnel {'records': 1953, 'nutrition_score_unknown': 241, 'compared': 1712})
- Spearman ρ = 0.737 (95 % CI [0.712, 0.761]); Kendall τ-b = 0.614 (95 % CI [0.592, 0.635])
- Same A–E grade: 61 %; within one grade: 87 %; balanced accuracy over the five grades: 43 % (always guessing the commonest grade would score 66 % exact)
- Per-grade recall: {'a': 0.925, 'b': 0.065, 'c': 0.066, 'd': 0.31, 'e': 0.767}

| Category | n | Spearman ρ | 95 % CI |
|---|---:|---:|---|
| beverages | 456 | 0.771 | [0.73, 0.809] |
| biscuits_cookies | 596 | 0.498 | [0.435, 0.556] |
| breakfast_cereals | 237 | 0.867 | [0.832, 0.894] |
| instant_noodles | 4 | 0.943 | None |
| namkeen_chips | 419 | 0.711 | [0.658, 0.756] |

## 2. Reading real pack photos (free Tesseract OCR path)

- 57 products, 425 nutrient fields. Accuracy 1 %, precision 36 %, coverage 3 %.
- Failure causes: {'no_nutrient_rows_read': 34, 'panel_read_but_basis_not_found': 19}
- Ingredients (top-level names): {'products': 49, 'gold_ingredients': 416, 'tp': 28, 'fp': 38, 'fn': 388, 'precision': 0.424, 'recall': 0.067, 'f1': 0.116}
- Photo gives the same nutrition grade as the typed values: {'n': 57, 'same': 1, 'rate': 0.018}
- OCR time per product (ms): {'n': 57, 'median': 1143, 'p90': 2236, 'max': 3925}

| Field | n | Accuracy | Precision (when found) | Coverage |
|---|---:|---:|---:|---:|
| energy | 57 | 2 % | 50 % | 4 % |
| protein | 57 | 2 % | 100 % | 2 % |
| carbohydrate | 57 | 0 % | 0 % | 4 % |
| total_sugars | 57 | 2 % | 50 % | 4 % |
| total_fat | 57 | 0 % | 0 % | 4 % |
| saturated_fat | 53 | 2 % | 50 % | 4 % |
| fibre | 33 | 3 % | 50 % | 6 % |
| sodium | 54 | 0 % | 0 % | 2 % |

## 3. Reading real shop pages (deterministic JSON-LD + HTML extractors)

- 12 pages; fetched 7 (58 %); fetch ms {'n': 12, 'median': 1862, 'p90': 2991, 'max': 3058}
- Name correct 42 %, brand correct 8 % (of all pages)
- Nutrient fields: 91; accuracy 0 %, precision n/a, coverage 0 %
- Ingredients: {'products': 11, 'gold_ingredients': 82, 'tp': 2, 'fp': 1, 'fn': 80, 'precision': 0.667, 'recall': 0.024, 'f1': 0.047}

| Page | Fetch | Extractors | Name | Nutrients |
|---|---|---|---|---|
| Amul Salted Butter | ok | html | no | {'missing': 9} |
| Crax Peri Peri Ragi Chips | FetchError: The site answered HTTP 403. | - | no | {'missing': 10} |
| Oreo Original | FetchError: The site answered HTTP 403. | - | no | {'missing': 9} |
| Quaker Oats | FetchError: The site answered HTTP 403. | - | no | {'missing': 10} |
| Bagrrys White Oats | ok | json-ld, html | yes | {'missing': 10} |
| Real Fruit Power Mixed Fruit | ok | json-ld, html | yes | {'missing': 9} |
| Tang Orange Drink Powder | ok | json-ld, html | yes | {'missing': 7} |
| Boost Health Drink | FetchError: The site answered HTTP 403. | - | no | {'missing': 7} |
| Nestle KitKat 4 Fingers | ok | json-ld, html | yes | {'missing': 9} |
| Sweet Karam Coffee Classic Tapioca Chips | ok | json-ld, html | no | {} |
| Modern Kitchen Spicy Murukku | FetchError: The site answered HTTP 403. | - | no | {'missing': 8} |
| RAW Pressery Iced Green Tea Peach | ok | json-ld, html | yes | {'missing': 3} |
