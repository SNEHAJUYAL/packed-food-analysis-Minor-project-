# Product identity and matching research

**Date:** 21 Nov 2026 · **Status:** research only. Builds on the existing `reports/PRODUCT_IDENTITY_MATCHING_PLAN.md` (tiers A–D) rather than replacing it.
Tags: **[FACT]** · **[OBSERVED]** (this repo / live pages) · **[REPO]** · **[INFERENCE]** · **[ASSUMPTION]** · **[RECOMMEND]**.

## 1. The five relationships to distinguish

| # | Relationship | Example | Decision rule (all required) | Use in the app |
|---|---|---|---|---|
| 1 | **Exact same product** (same sellable variant and pack) | Two listings of Brand X Masala Oats 500 g | Valid identical GTIN **and** compatible brand, variant, net quantity, pack count; **or**, without GTIN, label/primary evidence agreeing on brand + variant + quantity + pack count | Merge offers; compare prices directly |
| 2 | **Same product, different pack size** | 500 g vs 1 kg, or 6 × 30 g | Same brand + base name + variant + formulation evidence; quantity or pack count differs | Compare **unit price** only; never present as "same price" |
| 3 | **Same family, different formulation/variant** | Classic vs Masala, regular vs sugar-free, reformulated label | Same brand + base name; variant tokens, claims, ingredients or nutrition differ beyond tolerance | Keep separate; link to a family; show as "variant" |
| 4 | **Probable match** | No GTIN, close title, size missing | Strong similarity but at least one required attribute missing/unverified | Human review queue; not used for price comparison |
| 5 | **Alternative product** | Another brand's oats | Same category/use; different brand or base product | Recommendations (`recommend/alternatives.py`), never price "comparison" |

[FACT, from the existing plan] Never auto-merge on name similarity, brand alone, shared ingredients, image similarity or category.

## 2. Signals evaluated

| Signal | Strength | Failure modes | Verdict |
|---|---|---|---|
| **GTIN / barcode** | Strongest available | Mistyped, invalid check digit, retailer internal codes in a `gtin` field, manufacturer reuse across size changes, GTIN-14 vs GTIN-13 padding | Primary key **after** check-digit validation (`acquisition/validation.py:13` exists) and pack-compatibility check. Normalise to GTIN-14 for comparison; keep original text |
| Retailer listing ID (ASIN, Flipkart pid, BigBasket id…) | Exact **within one retailer** | Meaningless across retailers; sellers relist | Crosswalk key only |
| Brand normalisation | Necessary filter | "Haldiram's"/"Haldirams"/"HALDIRAM", sub-brands, marketer vs manufacturer | Alias table + casefold + punctuation strip; jellyfish phonetic key for suggestions only |
| Product-name similarity | Good for candidate retrieval | Same name across sizes/flavours (the classic hard negative) | RapidFuzz `token_set_ratio` (in use, cutoff 85) for **ranking**, never as proof |
| Variant matching | Decisive for tiers 1 vs 3 | Variant hidden in description, Hindi/English mixes | Curated variant lexicon per category; disagreement ⇒ not tier 1 |
| Pack-size matching | Decisive for tiers 1 vs 2 | "Net wt" vs "Pack of", serving size mistaken for pack | `normalise/units.parse_pack_size` (exists); tolerance ±2% for exact; never convert serving into pack |
| Multipack normalisation | Required | "6 × 30 g" vs "180 g" (equal quantity, **different SKU**) | Store `pack_count`, `unit_quantity`, `total_quantity`; equal total with different count ⇒ tier 2, not 1 |
| Ingredients / nutrition | Corroboration | Reformulation, OCR noise, per-serving vs per-100 g | Agreement raises confidence; large disagreement ⇒ tier 3 (formulation differs) |
| Text embeddings | Recall for tier 4/5 | Semantic closeness ≠ identity | sentence-transformers + pgvector **optional** for alternatives/candidates |
| Image similarity | Weak–medium | Same pack design across sizes/flavours; retailer stock photos | Candidate generation/review aid only |

[FACT, WDC Products benchmark, <https://webdatacommons.org/largescaleproductcorpus/wdc-products>] Even strong learned matchers score far lower on "corner cases" (80% hard pairs: F1 ≈ 82 for R-SupCon, small dev set) than on easy pairs; with unseen products accuracy drops further. This supports keeping humans in the loop for tiers 2–4.

## 3. Recommended architecture [RECOMMEND]

```
candidate record
 → normalise (GTIN-14, brand_norm, base_name_norm, variant_norm, total_qty, pack_count, unit)
 → blocking: same GTIN  OR  same brand_norm + unit (g/ml)  OR  same retailer listing id
 → deterministic rules (hard constraints):
      GTIN valid & equal & pack compatible            → tier 1 candidate
      GTIN valid & different & same brand+base name   → tier 2 or 3 (never 1)
      variant_norm conflict                           → not tier 1
      total_qty or pack_count conflict                → not tier 1
 → explainable score for the rest (Splink-style per-field weights):
      w_gtin, w_brand, w_name (RapidFuzz), w_variant, w_qty, w_ingredients, w_nutrition
 → thresholds: auto-link only tier 1 with GTIN; everything else → review queue
 → persist decision with evidence, reviewer, date, reversible crosswalk
```

Confidence thresholds (starting values, to be calibrated on a labelled set):
- **Auto tier 1**: valid equal GTIN, brand equal after normalisation, quantity within ±2%, pack count equal, no variant conflict.
- **Review** (tiers 2–4): score ≥ 0.6 or name similarity ≥ 85 within the same brand block.
- **Alternative** (tier 5): same category, different brand or base name, handled by the recommender.

Human review: a queue item stores both records side by side, the field-by-field comparison, the proposed tier, and buttons Accept / Different size / Different variant / Not same. Decisions are written as crosswalk rows, never as destructive merges (matches the existing plan's "reversible crosswalk").

Evaluation: build a labelled set of ~300 Indian packaged-food pairs with deliberate hard negatives (same brand, different size; same size, different flavour; multipack vs single). Report precision of auto-links (target: 100% on tier 1 sample) and recall of review routing.

## 4. Mapping to the existing code [OBSERVED]

| Concept | Exists | Gap |
|---|---|---|
| GTIN check digit | `acquisition/validation.py:13` | No GTIN-14 normalisation helper; `ProductRow.barcode` is free text (32 chars) |
| Identity fields | `acquisition/models.ProductIdentity` (gtin, brand, variant, pack_quantity, pack_unit, multipack_count) | Not persisted as separate normalised columns; no `brand_norm`/`variant_norm` |
| Conflict detection | `product_url._identity_conflicts` | Within one page only, not across records |
| Fuzzy OFF match | `normalise/matcher.best_match` (RapidFuzz token_set_ratio ≥ 85) | Returns a single "match" from name similarity; should return ranked candidates with a tier, not an accepted match |
| Duplicate observation key | `acquisition/validation.observation_key` | Falls back to a name tuple; fine for dedup of observations, not identity |
| Alternatives | `recommend/similarity.py`, `ranker.py`, `alternatives.py` | Already the tier-5 path; should exclude tier 1–3 relatives of the source product |
| Canonical variant + crosswalk + review log | **No** | New tables needed (see implementation plan) |

## 5. Unverified assumptions
- [ASSUMPTION] Indian quick-commerce pages expose GTIN rarely; if true, most matches will land in review. Measure on user-submitted pages before tuning.
- [ASSUMPTION] OFF India brand strings are good enough to seed the alias table.

## Sources
GS1 GTIN <https://www.gs1.org/standards/id-keys/gtin> · GS1 check digit <https://www.gs1.org/services/check-digit-calculator> · schema.org Product <https://schema.org/Product> · WDC Products paper <https://arxiv.org/abs/2301.09521> · Splink <https://github.com/moj-analytical-services/splink> · dedupe <https://github.com/dedupeio/dedupe> · RapidFuzz <https://github.com/rapidfuzz/RapidFuzz> · Ditto <https://github.com/megagonlabs/ditto> · existing plan `reports/PRODUCT_IDENTITY_MATCHING_PLAN.md`.
