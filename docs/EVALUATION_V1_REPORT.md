# Evaluation v1: where the app stands, measured

18 Nov 2026 · methodology v0.1.0 · dataset `data/eval/fdi_eval_v1.jsonl` (data card: `data/eval/README.md`)
· numbers from `reports/fdi_eval_results.json` (`PYTHONPATH=src .venv/bin/python -m evaluation.fdi_eval`).

This replaces the scattered figures in earlier docs with one dataset, one script and one set of numbers. The
scoring is rule-based; there is no trained model. Everything here uses free sources and runs offline once the
dataset is built.

## Headline numbers

| What was measured | n | Result |
|---|---:|---|
| Nutrition score vs Nutri-Score, rank agreement | 1,712 products | Spearman ρ = 0.74 (95 % CI 0.71–0.76); Kendall τ-b = 0.61 |
| Same A–E grade as Nutri-Score | 1,712 | 61 % exact, 87 % within one grade; balanced over the five grades 43 % |
| Reading real pack photos (free Tesseract path): nutrient values right | 57 photos, 425 fields | **1 %** (values given for only 3 % of fields) |
| Reading real pack photos: ingredients found | 49 products, 416 ingredients | recall 7 %, precision 42 % |
| Reading real shop pages: page obtained | 12 pages | 7 of 12 (58 %); all 5 BigBasket pages refused (HTTP 403) |
| Reading real shop pages: nutrient values right | 91 fields | **0 %** |
| Speed | | scoring 3 ms per product; OCR median 1.1 s (p90 2.2 s) per photo; shop fetch median 1.9 s |

**Method in one line each.** Nutri-Score: our nutrition score N (0–100) against OFF's grade, rank
correlation with a 2,000-resample bootstrap, and N put into the A–E bands (85/70/55/40). Photos and pages: each
nutrient is *correct* if within 5 % of the truth or an absolute margin (energy 5 kcal, sodium 10 mg, grams
0.2 g), *wrong* if outside, *missing* if the app gave no usable value. Accuracy = correct ÷ all truth fields.
Ingredients: top-level names matched one-to-one at fuzzy ratio ≥ 85.

## Where it lags, in priority order

1. **Pack-photo reading does not work on real photos.** On 57 real nutrition-panel photos the free OCR path got
   1 % of values right. Tesseract returns mostly noise from curved, glossy, small or angled panels (34 photos gave
   no nutrient rows at all). When rows were read, 19 times the "per 100 g" header was not found, so the values
   were thrown away by design. Turning on Tesseract's block mode (`--psm 6`) did not help (1.4 %). The earlier
   0.81 % character error rate came from one computer-rendered image and says nothing about real packs.
   *Fix options:* crop and deskew the panel before OCR, let the user confirm the basis, or treat photos as
   "prefill the manual form" instead of an automatic result.
2. **Shop links mostly give nothing.** 5 of 12 pages refused the app (BigBasket, HTTP 403); Zepto returned an empty
   page that needs JavaScript. Across all 12 pages the extractor found 0 of 91 values. At least 4 of the pages that
   arrived have the nutrition text right there in the HTML, in forms the parser does not handle:
   `Protein (g)- 12.6` (Shopsy), `<li><strong>Protein:</strong> 0 g</li>` (Blinkit) and `Protein (g) 6.4,` in one
   comma-separated line (Instamart). Brand was right on 1 of 12 pages. *This is the cheapest real gain:* a few parsing rules for these patterns, tested against the saved
   pages in the dataset.
3. **The score orders products well but grades them loosely.** Rank agreement is decent (ρ 0.74; cereals 0.87,
   drinks 0.77, namkeen 0.71) but biscuits are weak (0.50). At grade level the score almost never says B or C when
   Nutri-Score does (recall 6–7 %): 84 of 93 B products and 88 of 151 C products get an A band. 128 products sit at
   N = 100. The cause is known: energy is never scored (no sourced threshold yet) and drinks are scored on sugar alone.
   Exact grade agreement (61 %) is below the 66 % you would get by always saying "E", so do not quote it as accuracy.
4. **Data coverage is thin outside Open Food Facts.** 241 of 1,953 graded products (12 %) cannot be scored because too
   few nutrients are recorded. Instant noodles have only 4 comparable products. Real prices: 21 invoice-backed Zepto
   items plus 80 unverified shop prices. The pack-check sheet (200 rows) for checking OFF values against real packs is
   still empty.
5. **Speed is not the bottleneck.** Scoring takes milliseconds. A photo costs 1–4 s of OCR and a shop link about 2 s of
   fetching plus a 1 s per-site pause; acceptable for a demo.
6. **Some written claims are not supported.**
   * `docs/nutriscore_comparison.md` says the 339-product result came from a 2,692-record full export. Running the same
     code on the committed 466-record subset gives exactly 339 products and ρ = 0.763, so that is where the number came
     from. The new full-export figure is ρ = 0.74 on 1,712 products.
   * `docs/PITCH_DOCUMENTATION.md` and `docs/ACCURACY_EVALUATION_REPORT.md` lead with 100 % extraction precision and
     98.89 % matching. Those are synthetic fixtures; on real pages and photos the measured rates are 0 % and 1 %.
   * Any wording that presents "analyse a shop link" or "read a pack photo" as working features should say they are
     experimental and that manual entry or Open Food Facts search is the reliable path.
7. **UX was not measured.** What the numbers mean for users: most photo uploads and shop links will end in "not enough
   data", so the screens that let the user type or confirm values carry the app today.

## What this does and does not show

* Shows: real-world performance of the free, deterministic paths, on real data, with n stated.
* Does not show: health validity of the score (Nutri-Score is a reference scheme), paid vision-model accuracy (not run;
  free APIs only), or performance on shops not in the 12-page set.
* Ground-truth limits (crowd-typed photo values, hand-copied shop labels) are listed in `data/eval/README.md`.

## How to say it

"On 1,712 Indian products from Open Food Facts our rule-based nutrition score ranks products in line with Nutri-Score
(Spearman 0.74), but it is too lenient at the top and does not score energy yet. The automatic readers are the weak part:
on 57 real pack photos the free OCR read 1 % of nutrient values correctly, and on 12 real shop pages the extractor read
none, mainly because of blocked sites and unhandled page formats. Those are the next things to fix."
