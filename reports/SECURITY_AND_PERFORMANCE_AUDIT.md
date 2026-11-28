# Security and Performance Audit

Test date: 20 Nov 2026 · non-destructive checks only; no external system was probed.

**Update during this test run:** `web/package.json` and `web/package-lock.json` were changed to Next.js **16.4.6** at 16:28 IST by a process outside this task (my own install attempt had been refused, and the file still read 16.4.0 afterwards). Re-checked on 16.4.6: Vitest 51/51, TypeScript and ESLint clean, `next build` succeeds with no security halt, and `npm audit` reports **0 critical** (7 moderate, dev-only). These two files are uncommitted.

## Methodology

Code inspection; API boundary tests on an in-memory database (BACKEND report); `npm audit` (registry
metadata only, nothing installed); grep for secrets in tracked files; timing of GET endpoints on the real
database.

## Security

| # | Check | Evidence | Result |
|---|---|---|---|
| X01 | SSRF: private, loopback, link-local (cloud metadata 169.254.169.254), IPv6 loopback, a host resolving to 10.x | all blocked with 400 `blocked_destination` (cases A25–A29) | PASS |
| X02 | Unsupported schemes (ftp, javascript:) | blocked (A23, A24) | PASS |
| X03 | Credentials in URL, non-standard ports | blocked (A30, A31) | PASS |
| X04 | Redirects re-validated per hop, loop limit | `safe_get` re-validates every hop; "Too many redirects" test passes | PASS |
| X05 | DNS rebinding | host resolved in `validate_url` and again on connect; no IP pinning | **OPEN RISK** (BUG-26) |
| X06 | Proxy environment | fetch client now `trust_env=False` (fixed today) | PASS |
| X07 | robots.txt honoured; refusals not bypassed or retried | code and tests; Blinkit refusal gives upload advice (A35) | PASS |
| X08 | Upload type checks | `.exe` → 415, fake PNG → 422, empty → 422 (A52–A54) | PASS |
| X09 | Upload size limit | 20 MB → 413 at the middleware before reading (A55) | PASS |
| X10 | Uploads written to disk / path traversal | the file name is only used to detect the type; nothing is saved by name | PASS |
| X11 | SQL injection | ORM only; no f-string SQL found | PASS |
| X12 | Secrets in tracked files | no API keys in the repository; `.env` git-ignored; only the documented local placeholder password `change_me_locally` appears in examples and docs | PASS |
| X13 | Secrets in logs | no key or URL logging; DB errors log only the exception class | PASS |
| X14 | Error responses leaking internals | no traces or SQL; some messages include the exception class name | PASS (minor, QA-13) |
| X15 | CORS | allowlist from `CORS_ORIGINS`, GET and POST only | PASS |
| X16 | Rate limiting | in-memory per process; weak on serverless | PARTIAL (BUG-32) |
| X17 | Dependencies (npm) | `npm audit`: **1 critical (next 16.4.0: RCE in image optimisation, cache poisoning, DoS …; fixed in 16.4.6)**, 7 moderate (typescript-eslint / minimatch, dev only) | **FAIL** at test time (QA-01); 0 critical after the 16.4.6 upgrade, see note |
| X18 | Dependencies (Python) | `pip-audit` not installed; not run | NOT TESTED |

## Performance (real database, 507 products, slowest of 3 runs)

| # | Endpoint | Time | Assessment |
|---|---|---:|---|
| P01 | `/api/products/{id}`, alternatives, compare | 0.01–0.03 s | PASS |
| P02 | `/api/products?limit=50` | 0.27 s | PASS now; full scan |
| P03 | `/api/search` (stored) | 0.23 s | PASS now; Python loop over every product (`catalog._stored_matches`) |
| P04 | `/api/reference/categories` | 0.52 s | PARTIAL: slowest; computes over all products |
| P05 | Scale to 25K products | not measured; these endpoints scan every row, so they are expected to grow roughly linearly (about 50 times more rows) | **RISK** (QA-15) |
| P06 | Upload of an unreadable image | 1.4 s before rejection | PASS |
| P07 | Frontend production build | compiles in about 2 s; 10 routes static | PASS |
| P08 | Dashboard fetches at most 500 products and computes charts client-side | wrong totals (QA-06); will not scale | PARTIAL |

**Totals:** 26 checks: 19 PASS, 3 PARTIAL, 1 FAIL, 1 OPEN RISK, 1 RISK, 1 NOT TESTED.

## Recommended action

1. Upgrade Next.js to 16.4.6 (awaiting approval).
2. Pin the validated IP when connecting (BUG-26).
3. Add database-side search and aggregate endpoints before loading 25K products.
