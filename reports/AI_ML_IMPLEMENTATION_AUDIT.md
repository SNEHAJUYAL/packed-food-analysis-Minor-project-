# AI/ML Implementation Audit

Audit date: 20 Nov 2026. Read-only; no model was trained.

## 1. Summary

**No component of the system is a trained machine-learning model.** Every analysis result comes from
deterministic, explainable rules over reference tables, plus three non-trained techniques: TF-IDF + kNN
similarity fitted on the fly, fuzzy string matching, and Tesseract OCR. Optional large-language-model calls
(Anthropic, Gemini, Groq) are external services used for extraction fallback and for "AI estimate" answers;
they are not models the team trained.

This is consistent with the README ("No machine-learning model has been trained") and should stay stated
that plainly in the final report.

## 2. Component-by-component

| Component | File(s) | Implemented? | Trained? | Input → Output | Model stored | Evaluation data | Reproducible metrics | Leakage risk | Actually ML? |
|---|---|---|---|---|---|---|---|---|---|
| Category assignment | `src/normalise/build.py:62` `categorise()`, `data/reference/category_keywords.csv`, `off_category_map.csv` | yes | no | name/category text → one of 5 categories | none (CSV rules) | none dedicated | none | n/a | **No**, keyword rules |
| Ingredient parsing and classing | `src/normalise/ingredients.py`, `ingredient_terms.csv` (219 terms), `ingredient_classes.csv`, `ins_codes.csv` | yes | no | ingredient text → items, INS codes, classes, uncertainty | none | `ingredient_gold.csv`, 57 phrases | yes (`reports/evaluation_results.json`: F1 1.0) | **high**: gold written by the rule authors | **No**, dictionary rules |
| Allergen detection | `src/analyse/ingredients.py`, `allergens.csv` | yes | no | text → allergens | none | none | none | n/a | No |
| Nutrition scoring | `src/analyse/nutrition.py`, `src/score/*`, `config/scoring.json`, `thresholds.csv`, `category_weights.csv` | yes | no | per-100 g nutrients → 0–100 score, A–E grade | none | 1,953 OFF products vs Nutri-Score | yes: `reports/fdi_eval_results.md` ρ 0.737 (n 1,712), balanced acc. 43 % | moderate: thresholds were chosen with the 339-product pilot in view; no held-out split | **No**, weighted rules |
| Claim assessment | `src/analyse/claims.py`, `fssai_claims.csv` (18 rules) | yes | no | claim text + nutrients → supported / not / cannot verify | none | `claim_gold.csv`, 22 cases | yes: accuracy 1.0 | **high**: cases derived from the same rules | No |
| Transparency, value, FOP warning | `src/analyse/transparency.py`, `value.py`, `fop_warning.py` | yes | no | fields, prices → sub-scores | none | none | none | n/a | No (FOP thresholds TODO) |
| Product similarity | `src/recommend/similarity.py:23-35` | yes | **fitted per request** (unsupervised TF-IDF, cosine kNN) | product text → top-k similar | none | none | none | n/a | Classical IR; unsupervised, not trained/evaluated |
| Alternatives ranking | `src/recommend/alternatives.py`, `ranker.py`, `explain.py` | yes | no | target + pool → ranked alternatives with reasons | none | **none** (`evaluation_results.json` → `recommendations: not run`) | none | n/a | No, rule-based ranking |
| Product matching (to OFF) | `src/normalise/matcher.py` (rapidfuzz, cutoff 85), `src/answer.py` `_score` | yes | no | name/brand → OFF record | none | 40 synthetic records, 90 queries (98.9 %) | yes, but synthetic only | high (synthetic perturbations) | No, fuzzy matching |
| HTML / JSON-LD extraction | `src/extract/jsonld.py`, `html_parser.py` | yes | no | page → fields | none | 4 synthetic fixtures (P 1.0, R 0.81); 12 real pages (nutrient accuracy 0 %) | yes | fixtures written for the parser | No |
| Photo OCR | `src/extract/label_ocr.py`, `label_image.py` (Tesseract) | yes | no (pre-trained OCR engine) | photo → text → fields | system Tesseract | 57 real OFF photos: accuracy 1 %, coverage 3 % | yes | low | Pre-trained OCR, not team-trained |
| LLM extraction fallback | `src/extract/llm_fallback.py` (Anthropic) | yes, off unless key set | no | page text → values found verbatim | external | none | none | n/a | External LLM |
| AI answer / estimate | `src/answer.py:254-335` (Anthropic → Gemini → Groq) | yes | no | question → stored answer or labelled AI estimate with web sources | external | `tests/test_gemini_answer.py` (mocked) | n/a | n/a | External LLM; not ML contribution |
| Grouped splits tooling | `scripts/create_grouped_splits.py` | yes | n/a | annotation records → family/brand-held-out split manifests | `data/annotation/splits/` (empty) | — | — | designed to reduce leakage | Tooling, ready for use |

## 3. Honest gaps

1. **No supervised model, no training data with labels beyond 57 + 22 hand cases.** OFF categories and
   Nutri-Score grades are weak labels available at scale.
2. **No held-out evaluation discipline**: there is no train/validation/test split of the 1,953 Nutri-Score
   products; the scoring thresholds were set by looking at the data.
3. **Real-data extraction is poor** (photo 1 %, shop pages 0 % for nutrients). Strong fixture numbers
   should not be reported as system accuracy.
4. **Recommendations are unevaluated.**
5. The hosted API cannot run Gemini (missing `google-genai`, BUG-06) and has no OCR.

## 4. Smallest credible set of models

Train **one** model properly, optionally a second.

**Model 1 (recommended): product category classifier.**
* Input: product name + brand + ingredients text. Output: one of the 5 categories plus "other".
* Labels: OFF `categories_tags` mapped through `off_category_map.csv` on the ~3.5K in-scope India rows
  plus a sample of out-of-scope rows for "other"; check 200 labels by hand.
* Baseline: the existing keyword rules (`categorise()`), which is a fair, already-implemented comparison.
* Model: TF-IDF (word + char n-grams) + logistic regression or linear SVM. Small, explainable, fast.
* Split: by brand (`scripts/create_grouped_splits.py` supports brand-held-out), train/validation/test.
* Metrics: macro-F1 and per-class precision/recall/F1, confusion matrix, unseen-brand performance.
* Why: it fixes a real weakness (keyword categorisation of retailer pages and workbook rows that include
  out-of-scope items) and feeds directly into scoring and Power BI.

**Model 2 (optional): ingredient entity tagging / normalisation**, only if a fresh blind-labelled set of
≥ 200 real ingredient lists is created first. Baseline: the current dictionary. Metrics: token-level
precision, recall, F1; normalisation accuracy.

Do **not** relabel the nutrition score as ML. It should stay a documented rule-based method, evaluated
against Nutri-Score as agreement, not accuracy.

## 5. Evaluation protocol to adopt

Labelled set → brand-grouped split → train only on train → tune on validation → report once on test →
class-wise metrics → compare with keyword baseline → error log and limitations.

## 6. Addendum: food intelligence specifics

* **Category-specific logic** exists only through weights (`category_weights.csv`); thresholds are shared by
  all foods or all drinks (`thresholds.csv`). Dairy and sauces are not supported categories at all.
* **Added vs total sugar** are separate nutrients in the schema; added sugars are often absent from OFF.
* **Sodium and salt**: thresholds are given for salt and converted from sodium (×2.5).
* **Serving size** is kept as text and converted to per 100 g/ml with an evidence label.
* **Claim outcomes** map to the four requested classes: "consistent with available evidence" = supported;
  "requires context" = requires verification; "cannot be verified from available information" =
  insufficient information; "potential inconsistency for review" = potentially inconsistent
  (`src/analyse/claims.py`, DB constraint `ck_claim_status`). FSSAI references are on every rule
  (`fssai_claims.csv`, 18 rules, all `verified_official_text` or `derived_from_official_text`).
* The five assessments are separate sub-scores in `analysis_result` (nutrition, ingredient,
  transparency, claim, value) and in the report JSON.
* **Strongest feasible academic contribution:** a measured, explainable, India-specific product-intelligence
  pipeline: (1) a trained category classifier vs keyword baseline on unseen brands, (2) rule-based scoring
  evaluated against Nutri-Score on 1.7K products with honest grade-level results, and (3) a measured study
  of how far real Indian retail pages and pack photos can be read automatically (today 0 % and 1 %).
