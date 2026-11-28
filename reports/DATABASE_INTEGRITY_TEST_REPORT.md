# Database Integrity Test Report

Test date: 20 Nov 2026 · PostgreSQL 18 (EDB) on localhost:5432, database `fdi`, role `fdi` · read-only.

## Scope

The 11 tables (product, product_source, nutrient_value, ingredient, product_ingredient, price_observation,
analysis_result, product_claim, regulatory_rule, recommendation, alembic_version): keys, constraints,
relationships, data validity, and whether the schema fits the intended catalogue, price and analytics use.

## Methodology

`SELECT` queries only, through `psql -U fdi -d fdi`, plus `alembic check`. No DDL, no writes, no resets.
The PostgreSQL test suite was not re-run, because its fixture resets `fdi_test` (see the BACKEND report).

## Test cases

| # | Check | Expected | Actual | Result |
|---|---|---|---|---|
| D01 | Connectivity | connects | connects; health endpoint reports `database: ok`, 507 products | PASS |
| D02 | Migration head / model drift | head 0002, no drift | `alembic check`: "No new upgrade operations detected" | PASS |
| D03 | Primary keys | every table has a PK | yes; `nutrient_value` (product_id, nutrient_name), `product_ingredient` (product_id, sequence) | PASS |
| D04 | Orphans: product_source, nutrient_value, price_observation, analysis_result, product_claim, product_ingredient → product | 0 | 0 each | PASS |
| D05 | product_ingredient → ingredient | 0 orphans | 0 orphans; 449 rows have NULL `ingredient_id` (unmatched ingredients, by design) | PASS |
| D06 | product_claim → regulatory_rule | 0 orphans | 0 | PASS |
| D07 | Every product has a source and an analysis | yes | 0 missing; no product has two sources | PASS |
| D08 | Duplicate analysis per product + version | 0 | 0 | PASS |
| D09 | Duplicate barcodes | 0 | 0 (41 NULL: synthetic and URL records) | PASS |
| D10 | Unknown nutrient stored with a value | 0 | 0 (CHECK `ck_nutrient_unknown_is_null` enforced) | PASS |
| D11 | Missing nutrients kept as NULL, not 0 | NULLs present | 702 NULL values; 557 zeros are declared zeros from the source | PASS |
| D12 | Basis consistency (product vs nutrient rows; g with per_100ml) | 0 mismatches | 0 | PASS |
| D13 | Units per nutrient | one unit each | energy kcal, sodium mg, all others g | PASS |
| D14 | Price per 100 recomputation (price × 100 / pack) | matches | 0 mismatches | PASS |
| D15 | Plausibility: g-nutrients > 100 g/100 g, energy > 900 kcal, sodium > 40 g | 0 | **20 values** (sodium 9, carbohydrate 3, sugars 2, fat 2, and 1 each for energy, saturated fat, added sugars, protein) | **FAIL** (QA-09) |
| D16 | Internal consistency | none | **added sugars > total sugars on 19 products**; sugars > carbohydrate 1; saturated > total fat 1 | **FAIL** (QA-09) |
| D17 | CHECK constraints present | evidence, units, grade, score range, basis, positive price | all present (see `pg_constraint`) | PASS |
| D18 | Indexes for lookups | barcode, category, product_id | category and FK indexes exist; **no index on barcode, name or brand** | PARTIAL (BUG-31) |
| D19 | Recommendation table | written only when intended | **25 rows for product 1, created 15:40–15:41 IST today** by opening that product's alternatives in the browser during the stabilisation check: `GET /alternatives` persists rows on every view | **FAIL** (QA-08) |
| D20 | Transaction isolation | default | `read committed`; max_connections 100 | INFO |
| D21 | Supports 25K–50K catalogue | yes | `ck_product_category` allows only 5 categories; no retailer or location on prices; no licence or verification columns | PARTIAL (BUG-10, BUG-31) |
| D22 | Historical prices | many dated rows per product | supported by the schema (observed_at per row); data has 35 rows, 34 synthetic | PARTIAL |

**Totals:** 22 checks: 15 PASS, 3 PARTIAL, 3 FAIL, 1 INFO.

## Evidence

Queries and outputs were recorded in this session. Examples:
`select count(*) from product_ingredient where ingredient_id is null` → 449;
`select source_product_id, count(*), min(created_at) from recommendation group by 1` → `1 | 25 | 2026-11-20 15:40:30+05:30`.

## Side effect disclosed

The 25 recommendation rows (D19) were created by my own browser check earlier today, through the app's normal
behaviour. They were **not** removed, because deleting rows needs your approval. They are harmless and
reference product 1.

## Limitations

Query performance was measured only through the API (BACKEND report). Concurrency and locking were not
tested.

## Recommended action

Make `GET /alternatives` read-only, or upsert one row per product and preference. Add plausibility and
consistency flags at ingestion (D15, D16). Plan migration 0003 for scale (indexes, category, retailer,
licence).
