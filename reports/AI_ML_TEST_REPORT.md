# AI/ML Test Report

Test date: 20 Nov 2026 · test-only; no model was trained or retrained.

## Scope

Every analysis component: category assignment, ingredient recognition and normalisation, OCR, product
similarity and matching, nutrition scoring (the closest thing to a "classifier" here), recommendation
ranking, and the external AI answer providers.

## Methodology

1. Inspected `src/` and `scripts/` for trained artefacts: `joblib`, `pickle`, `.fit()` on supervised models,
   model folders.
2. **Re-ran evaluation v1 offline** (`src/evaluation/fdi_eval.py`) with all socket connections disabled. Its
   output went to the session scratchpad so the committed `reports/fdi_eval_results.*` were not overwritten.
   It ran in 2 min 38 s with **0 attempted network connections**.
3. Compared the re-run with the committed results.
4. Ran the existing unit tests for scoring, ingredients, claims, OCR, similarity and matching (part of the 266).

## Findings

| # | Component | Implemented | Trained ML? | Evidence | Result |
|---|---|---|---|---|---|
| M01 | Trained model artefacts | — | **none** | no pickle/joblib files, no supervised `.fit()`; README says no model trained | INFO (honestly documented) |
| M02 | Category assignment | keyword rules (`normalise/build.py:categorise`) | no | unit tests pass | PASS as rules / NOT ML |
| M03 | Ingredient recognition and normalisation | dictionary (219 terms, 64 INS codes) | no | 57-phrase gold set: F1 1.0, **in-sample** | PASS with caveat |
| M04 | Additive and allergen identification | INS and keyword tables (`seed_verify`) | no | unit tests pass | PARTIAL (tables unverified) |
| M05 | OCR (Tesseract, pre-trained) | yes | pre-trained engine | re-run: 57 real photos, field accuracy **1 %**, coverage 3 %, same grade as typed values 1.8 % | FAIL (quality) |
| M06 | Shop-page extraction | JSON-LD + HTML rules | no | re-run: 12 pages, nutrient accuracy **0 %**, 5 refused (cached 403s) | FAIL (quality) |
| M07 | Product similarity | TF-IDF + cosine kNN fitted per request | unsupervised | runs; **no relevance evaluation exists** | PARTIAL |
| M08 | Product matching | rapidfuzz cutoff 85 | no | 98.9 % on 90 synthetic queries only | PARTIAL |
| M09 | Nutrition scoring vs Nutri-Score | weighted rules | no | re-run identical: Spearman **0.737** (CI 0.712–0.761), Kendall 0.614, n 1,712; exact grade 60.7 %, within one 86.9 %; **balanced accuracy 42.7 % vs majority baseline 66.4 %**; complete-data subset ρ 0.76 (n 1,350) | PARTIAL |
| M10 | Recommendation ranking | rule-based with reasons | no | Precision@K / NDCG@K **cannot be computed**: no relevance judgements | NOT TESTED (no ground truth) |
| M11 | Reproducibility | deterministic | — | re-run equals the committed results for all three tasks (only timings differ) | PASS |
| M12 | Train/test separation, leakage, unseen brands | — | — | no split exists; scoring thresholds were chosen with the data in view; ingredient and claim gold sets are in-sample | FAIL (not established) |
| M13 | AI answer providers (Gemini, Groq, optional Anthropic) | external APIs | not project models | mocked tests pass; live calls not made | NOT TESTED live |

### Confusion matrix: OFF Nutri-Score (rows) vs app grade (columns), n = 1,712

| Nutri-Score ↓ / app → | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|
| A | 74 | 6 | 0 | 0 | 0 |
| B | 84 | 6 | 2 | 0 | 1 |
| C | 88 | 41 | 10 | 7 | 5 |
| D | 13 | 38 | 73 | 78 | 50 |
| E | 7 | 25 | 48 | 185 | 871 |

Per-grade recall: A 0.925, B 0.065, C 0.066, D 0.31, E 0.767. The app grades B and C products far too
leniently (most become A). Rank agreement is fair, but grade letters are unreliable in the middle.

**Totals:** 13 items: 2 PASS (M02 as rules, M11), 1 PASS with caveat, 4 PARTIAL, 3 FAIL, 2 NOT TESTED, 1 INFO.

## Commands executed

```
grep -rn "joblib|pickle|.fit(|torch|transformers" src scripts      # none for supervised models
.venv/bin/python -I <scratchpad>/rerun_eval.py <scratchpad>         # sockets disabled; 158 s
```

## Limitations

The photo and shop-page caches (`data/eval/cache/`) made the offline re-run possible. Without them, those
two tasks would need network access.

## Recommended action

Train one category classifier with a brand-grouped split and the keyword baseline (roadmap phase 6). Collect
relevance judgements before claiming anything about recommendations. Recalibrate the B/C grade bands on a
validation split only.
