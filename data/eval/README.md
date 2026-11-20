# FDI evaluation dataset v1 (`fdi_eval_v1.jsonl`)

One file, one JSON record per line, built on 18 Nov 2026 by `scripts/build_eval_set.py`. It is the single
dataset the measurement script `src/evaluation/fdi_eval.py` reads. Free sources only.

| Task | Records | Input (what the app sees) | Ground truth / reference | Source and licence |
|---|---:|---|---|---|
| `nutriscore` | 1,953 | The Open Food Facts record (nutrients per 100 g/ml, quantity, ingredients) | OFF's Nutri-Score grade A–E | OFF CSV export on AWS Open Data, 18 Nov 2026, India + the five categories (3,540 records, 1,953 with a grade). ODbL |
| `label_photo` | 57 | The real nutrition-panel photo, plus the ingredients photo when OFF has one (`*.full.jpg`) | Per-100 g values and ingredient text typed by OFF volunteers from the same pack | OFF product API and image server. Photos CC BY-SA, data ODbL. 12 per category (9 for instant noodles), seeded random pick from `data/sample/off_india_subset.jsonl` |
| `shop_page` | 12 | The shop product page HTML, saved at build time with the app's own robots-aware fetcher | Label values hand-copied from the same page on 16 Nov 2026 (`data/prices/web_sourced_labels.csv`) | Zepto, BigBasket, Blinkit, Instamart, Shopsy, two brand/shop sites |

Record fields: `id`, `task`, `category`, `source`, `source_url`, `retrieved_on`, `input`, `truth`,
`truth_source`. Images and page snapshots live in `data/eval/cache/` (git-ignored, named by a hash of the URL).

## Known limits of the ground truth

* **Nutri-Score is a reference, not health truth.** OFF computes it from the same nutrient values the app
  scores, so input errors are shared by both sides.
* **Photo truth is crowd-typed.** OFF volunteers typed the values; we did not re-check each pack. A
  volunteer typo would count against the app. At the error rates measured (see the report) this does not
  change any conclusion.
* **Shop truth was copied by hand** by the team from the page; 1 page (Sweet Karam) has no nutrition panel,
  so it only counts for name, brand and ingredients.
* **Not a random sample of Indian food.** It is what OFF contributors entered, skewed to national brands and
  to Nutri-Score grade E.
* The photo set is small (57). It is enough to show the size of the photo problem, not to rank fine changes.

## Rebuild and re-run

Rebuild (needs the internet; about 15 minutes, mostly streaming the OFF export):

```bash
curl -sS https://openfoodfacts-ds.s3.eu-west-3.amazonaws.com/en.openfoodfacts.org.products.csv.gz | gunzip | .venv/bin/python scripts/off_export_to_jsonl.py > data/raw/off_india.jsonl
```

```bash
PYTHONPATH=src .venv/bin/python scripts/build_eval_set.py --off-export data/raw/off_india.jsonl
```

Re-measure (offline, about 2 minutes):

```bash
PYTHONPATH=src .venv/bin/python -m evaluation.fdi_eval
```

A rebuild picks up whatever OFF and the shops serve that day, so its numbers can differ. To compare two
versions of the app, keep this file and its cache fixed and only re-run the measurement.
