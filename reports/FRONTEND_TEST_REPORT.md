# Frontend Test Report

Test date: 20 Nov 2026 · Next.js 16.4.0, React 19.3, TypeScript 5.9 · test-only.

**Update during this test run:** `web/package.json` and `web/package-lock.json` were changed to Next.js **16.4.6** at 16:28 IST by a process outside this task (my own install attempt had been refused, and the file still read 16.4.0 afterwards). Re-checked on 16.4.6: Vitest 51/51, TypeScript and ESLint clean, `next build` succeeds with no security halt, and `npm audit` reports **0 critical** (7 moderate, dev-only). These two files are uncommitted.

## Scope

The Next.js app in `web/`: routes `/`, `/analyze`, `/products`, `/products/[id]`,
`/products/[id]/alternatives`, `/compare`, `/alternatives`, `/dashboard`, `/insights`, `/methodology` and
the 404 page. Checked: forms, validation, API integration, loading, empty and error states, the
backend-down case, mobile layout and console errors.

## Methodology

1. Ran the existing frontend checks: Vitest, TypeScript, ESLint and a production build.
2. Ran the **production build** (`next start` on port 3000, API on port 8000 with the real `fdi` database)
   and drove it in a browser: URL form validation, page loads, internal links, the backend-down case, and a
   375 px mobile viewport.
3. Made no live retailer requests. The URL tests used a local-network address, which the app blocks
   before any request is made.

## Commands executed

```
cd web && npx --no-install vitest run       # 8 files, 51 passed
cd web && npx --no-install tsc --noEmit     # clean
cd web && npx --no-install eslint .         # clean
cd web && npx --no-install next build       # see note
cd web && npx --no-install next start -p 3000
```

**Build note:** the first `next build` compiled every route and then stopped with `SecurityFatalError`,
because Next.js 16.4.0 is affected by known security advisories. The retry completed (exit 0) and printed
the same warning. The build also warns that it found a stray `package-lock.json` in the home folder and
inferred the wrong workspace root.

## Test cases

| # | Case | Expected | Actual | Result |
|---|---|---|---|---|
| F01 | Vitest suite | all pass | 51 / 51 | PASS |
| F02 | TypeScript | no errors | clean | PASS |
| F03 | ESLint | no errors | clean | PASS |
| F04 | Production build | builds | builds on retry; first attempt halted by the security advisory | PARTIAL |
| F05 | 10 routes load (HTTP) | 200 | all 200; unknown route `/nope` gives 404 | PASS |
| F06 | Internal links on 5 main pages | none broken | 8 distinct links, 0 broken | PASS |
| F07 | Submit empty URL | inline message | "Enter the address of a product page." | PASS |
| F08 | Submit "not a url" | inline message | "That does not look like a web address. It should start with https://" | PASS |
| F09 | Submit `http://127.0.0.1/admin` | blocked, clear error | "That address points to a private or local network, so it is not fetched. Code: blocked_destination"; progress shows "Validating URL — stopped" | PASS |
| F10 | `/products/999999` | not-found state | "Product not found … Browse stored products" | PASS |
| F11 | Product explorer with data | list, labels, filters | 50 of 507 shown; partial-data and source labels; compare selection | PASS |
| F12 | Product report fields not sent by the API | "Not found" | "Not found" (fixed earlier today, regression test added) | PASS |
| F13 | Dashboard totals | match the database | **"34 synthetic demo records"**; the database has 40. Data composition lists OFF 466 + synthetic 34 = 500 and omits 7 records (6 synthetic, 1 URL), although the page says "Totals use the full count" | **FAIL** (QA-06) |
| F14 | Dashboard "Recent analyses" | real products first | lists six synthetic "Sample Cereal" records first | PARTIAL (QA-20) |
| F15 | Backend down: `/products` | clear error | "Could not load products. The analysis service (API) is not running. Start it … with ./run.sh api" | PASS (wording is developer-oriented, QA-14) |
| F16 | Backend down: `/products/250` | clear error + retry | same message + "Try again" | PASS |
| F17 | Console errors on page loads | none | none apart from the expected 404 for `/products/999999` (and stale dev-server HMR socket errors from an earlier tab) | PASS |
| F18 | Mobile 375 px: `/products`, `/compare`, `/analyze`, `/alternatives`, `/insights` | no horizontal scroll | page width 375 | PASS |
| F19 | Mobile 375 px: `/methodology` | no horizontal scroll | **1,083 px wide** (`table.min-w-[720px]` not contained) | **FAIL** (QA-07) |
| F20 | Mobile 375 px: `/`, `/dashboard`, `/products/250` | no horizontal scroll | **516 / 456 / 459 px**: a decorative element on the landing page, a dashboard card header, the report tab list | **FAIL** (QA-07) |
| F21 | Loading / empty / error components | present | central `LoadingState`, `EmptyState`, `ErrorState` used in 13 components | PASS (inspection) |
| F22 | Accessibility attributes | labels on widgets | 7 components have no `aria-*`/`role` (BUG-35, unchanged) | PARTIAL |

**Totals:** 22 cases: 15 PASS, 4 PARTIAL, 3 FAIL.

## Not tested

Photo upload and manual entry through the browser were not submitted, because they would write records to
the real database. They were tested at the API level instead (BACKEND report A52–A57 and A38–A51). Analysing a
real shop URL was not tested, to avoid live retailer requests. No screen reader or axe audit was run.

## Recommended action

1. Commit the Next.js 16.4.6 upgrade now in the working tree (QA-01, see note).
2. Compute dashboard totals from the API's full count, or add a summary endpoint (QA-06).
3. Wrap wide tables in `overflow-x-auto` and fix the three overflowing headers (QA-07).
