# Food Decision Intelligence: complete project guide

**AI-Based Multimodal Packaged Food Analysis and Consumer Decision Support System**
Minor project, MSIT (GGSIPU), New Delhi. Team: Sneha Juyal (idea and lead), Radhika, Shinjini.
Guides: Dr. Sudesh Pahal, Dr. Neeru Rathee. Guide written 1 December 2026.

This guide explains everything in the repository in plain language: what the app does, how it is built,
where each part lives, how it is hosted, what it costs, and what is not finished. Each section points to the
detailed documents in `docs/` and `reports/` if you want more depth.

---

## 1. What the app does

You give the app a packaged food product, and it tells you how good it is and what to buy instead.

You can give it a product in five ways:

1. **Type a name** (for example "Maggi masala noodles"). The app finds it in its own database or on Open Food
   Facts and answers like a search engine that gives an answer instead of links.
2. **Paste a product page link** (a brand site, Open Food Facts, or a shop page).
3. **Upload a photo** of the pack or a screenshot from a shopping app. The text is read with OCR.
4. **Upload a page saved from the browser** (useful for shops that block automatic fetching).
5. **Type the details by hand.**

For each product it then:

* converts every nutrition value to **per 100 g or 100 ml**, and records where each value came from;
* gives a **score from 0 to 100 and a grade (A to E)** built from five parts:

| Part | Weight | What it looks at |
| --- | --- | --- |
| Nutrition | 40 % | sugar, salt, saturated fat, energy, fibre, protein |
| Ingredients | 25 % | additives (INS codes), refined ingredients, ingredient order |
| Transparency | 15 % | how much of the label information is actually available |
| Claims | 10 % | whether claims such as "high protein" or "low fat" meet FSSAI conditions |
| Value | 10 % | price per 100 g/ml against similar products |

* explains every score in words, so you can see why a product got its grade;
* checks **front-of-pack claims** against FSSAI rules;
* suggests **healthier or cheaper alternatives**, only from products it has stored (from the same shop when
  it knows the shop);
* shows **prices** recorded from different shops;
* optionally adds an **AI explanation** and **AI ideas for local alternatives in your state**. These are
  clearly labelled "AI, not verified". The AI never changes the score.

It is a consumer decision aid, not a medical or clinical tool.

---

## 2. The pages of the website

| Page | Address | What you see |
| --- | --- | --- |
| Home | `/` | Search box, quick actions, recently viewed products (mobile-first design) |
| Analyse | `/analyze` | Paste a link, upload a photo or saved page, or enter details by hand |
| Products | `/products` | Browse every stored product with filters |
| Product report | `/products/{id}` | Score, grade, explanations, nutrition table with traffic lights, ingredients, claims, prices, AI insights, alternatives |
| Alternatives | `/alternatives`, `/products/{id}/alternatives` | Better choices by balance, nutrition, price or transparency |
| Compare | `/compare` | 2 to 6 products side by side |
| Dashboard | `/dashboard` | Charts across the whole database |
| Insights | `/insights` | Category-level findings |
| Methodology | `/methodology` | Every weight, threshold and rule with its source |
| Profile | `/profile` | Your region (for local alternatives) and preferences, stored only in your browser |

---

## 3. How it is built

```
Browser ──► Web app (Next.js, TypeScript)  ──/api/* forwarded──►  API (FastAPI, Python)  ──►  PostgreSQL
                                                                      │
                                                                      ├─ Open Food Facts (product data)
                                                                      └─ Gemini / Groq / OpenRouter / Mistral (optional AI)
```

* **Frontend:** Next.js 16 with React 19 and Tailwind CSS, in `web/`. The browser only ever calls
  `/api/...` on the same website address. Next.js forwards those calls to the API behind the scenes
  (`web/next.config.ts`). So users see **one address**, and no API key ever reaches the browser.
* **Backend:** FastAPI (Python 3.11+) in `src/`. It does all fetching, reading, scoring and database work.
* **Database:** PostgreSQL. The schema is managed by Alembic migrations in `migrations/versions/`.
* **No user accounts.** There is no login and no personal data. The profile is kept in the browser only.

### Backend folders (`src/`)

| Folder / file | What it does |
| --- | --- |
| `api/main.py` | All web API routes (listed in section 4), rate limits, size limits, error handling |
| `services.py`, `pipeline.py` | Joins the steps: fetch → extract → normalise → store → score → recommend |
| `extract/` | Safe page fetching (blocks private addresses, respects robots.txt, size and time limits), reading structured data (JSON-LD) and HTML, photo OCR with Tesseract, URL cleaning, optional AI fallback |
| `normalise/` | Units and per-100 g conversion, ingredient parsing, product matching and match classes |
| `analyse/` | Nutrition, ingredients, claims, front-of-pack warnings, transparency and value checks |
| `score/` | The scoring engine, category rules and grades |
| `recommend/` | Alternatives, similarity (TF-IDF + nearest neighbours) and explanations |
| `database/` | Table models, saving and reading data, data loading (`ingest.py`), prices |
| `catalog.py` | Search on Open Food Facts, import by product code, price summaries |
| `answer.py` | The "type a name, get an answer" feature |
| `ai_insights.py` | AI explanation and local alternatives, with numbers checked against the report |
| `extension_intake.py` | Receives products sent from the browser extension |
| `acquisition/` | Which product sources are allowed (source authorization registry) |
| `evaluation/` | Accuracy measurement scripts (Nutri-Score agreement, OCR, shop pages) |
| `core/` | Settings and shared data shapes |

### Database tables

`product`, `product_source`, `nutrient_value`, `ingredient`, `product_ingredient`, `regulatory_rule`,
`product_claim`, `price_observation`, `analysis_result`, `recommendation` and `ai_insight` (the cache of
AI answers, so a product viewed again uses no AI quota). Details are in `docs/DATABASE_AND_API.md` and
`docs/MASTER_DATA_DICTIONARY.md`.

---

## 4. API routes

All routes start with `/api`. Interactive documentation is at `/docs` when the API runs locally.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Is the API up, is the database connected, how many products |
| GET | `/api/search?q=` | Search stored products and Open Food Facts |
| POST | `/api/ask` | Type a product name, get a direct answer |
| POST | `/api/analyze-url` | Analyse a product page link |
| POST | `/api/product-candidates/from-url` | Preview a link without saving |
| POST | `/api/analyze-upload` | Analyse a photo, screenshot or saved page |
| POST | `/api/analyze-manual` | Save a product typed by hand |
| POST | `/api/products/import-off` | Import an Open Food Facts product |
| GET | `/api/products`, `/api/products/{id}` | List products, get one full report |
| POST | `/api/products/compare` | Compare products |
| GET | `/api/products/{id}/alternatives` | Better alternatives |
| GET / POST | `/api/products/{id}/prices` | Read or add price records |
| GET | `/api/products/{id}/ai-explanation` | AI explanation (labelled, cached) |
| GET | `/api/products/{id}/local-alternatives` | AI local alternatives for a region (labelled, cached) |
| GET | `/api/reference/regions`, `/categories`, `/methodology` | Reference lists |
| GET / POST | `/api/extension/site-policy`, `/api/extension/observations` | Browser extension |

---

## 5. Data in the repository

| Location | What it is |
| --- | --- |
| `data/sample/off_india_subset.jsonl` | 466 **real** Open Food Facts India products, loaded into a new database |
| `data/sample/synthetic_products.jsonl` | 40 **made-up** demo products (labelled synthetic everywhere) to show value-for-money |
| `data/prices/` | Real prices from 6 Zepto invoices (21 items, no personal data) and 80 unverified shop prices |
| `data/reference/` | FSSAI rules, INS additive list and other reference tables |
| `data/eval/fdi_eval_v1.jsonl` | Evaluation set: 1,953 Nutri-Score records, 57 pack photos, 12 shop pages |
| `data/annotation/` | Annotation candidates and guidelines |
| `data/analytics/build_stats.json` | Statistics of the master Excel workbook (the 15 MB workbook itself is rebuilt by a script, not stored) |
| `config/scoring.json` | Scoring weights and thresholds |
| `config/extension_sites.json` | What the browser extension may do on each website |
| `*.xlsx` in the root | The original datasets collected during the project |

Licences: Open Food Facts data is ODbL. Third-party product photos are not published in the repository.

---

## 6. AI in the project (and what it costs)

The core app **does not need any AI**. Scoring, grades, explanations and alternatives are rule-based and
work with no key at all. **No machine-learning model has been trained**; this is stated honestly in
`docs/AI_ML_METHODOLOGY.md`.

Optional AI features, each switched on only when its key is set on the server:

| Key | Used for | Cost |
| --- | --- | --- |
| `GEMINI_API_KEY` | AI explanation, local alternatives (with Google Search sources), answers for products not found anywhere | Free tier from Google AI Studio |
| `GROQ_API_KEY` | First fallback when Gemini fails or hits its limit | Free tier |
| `OPENROUTER_API_KEY` | Second fallback (free models) | Free, no card |
| `MISTRAL_API_KEY` | Third fallback | Free "Experiment" plan, no card |
| `ANTHROPIC_API_KEY` | Better photo reading and page reading fallback | **Paid API billing, separate from Claude Pro.** Not set, not needed |

**Claude Pro is not used by the app.** The website does not depend on Claude Pro, Claude Code, Claude
Desktop or your laptop, and keeps working after the subscription ends. Claude was only the tool used to
help write the code.

Safety rules for AI output: it is always labelled "AI, not verified"; it never changes a score; any number
in an AI explanation that is not in the stored report is removed; local suggestions without web sources
are discarded; AI never supplies prices or stock status.

---

## 7. Hosting

| Part | Where | Plan |
| --- | --- | --- |
| Website (Next.js) | Vercel project `packed-food-analysis-minor-project`, root folder `web` | Hobby (free) |
| API (FastAPI) | Second Vercel project, repository root, entry `api/index.py`, config `vercel.json` | Hobby (free) |
| Database | Neon PostgreSQL, connected through Vercel Storage | Free |

Public address: **https://packed-food-analysis-minor-project.vercel.app** (frontend at `/`, API at `/api/...`).

How the single address works: the website project forwards every `/api/*` request to the API project
(setting `API_BASE_URL` in the website project, fixed at build time). Users only ever use the one address.

On first start the API applies database migrations up to `DB_MIGRATE_TARGET` (`head` applies all of them,
including the `ai_insight` table) and loads the sample data only if the database is empty. It never deletes
data.

**Environment variables** (values are kept in Vercel, never in the code):

* API project: `DATABASE_URL`, `DATABASE_URL_UNPOOLED` (both set by Neon), `DB_MIGRATE_TARGET`,
  `GEMINI_API_KEY`, `GROQ_API_KEY`, optionally `OPENROUTER_API_KEY`, `MISTRAL_API_KEY`, and
  `RATE_LIMIT_PER_MINUTE`, `LOG_LEVEL`.
* Website project: `API_BASE_URL` (the API project's address).

**Free-tier limits to know about**

* Vercel Hobby is for non-commercial use. Functions stop after 60 seconds; uploads are limited to 4.5 MB.
* Vercel has no Tesseract program, so **photo reading does not work on the hosted site** unless a paid
  Anthropic key is added. Links, saved pages, search and manual entry work. (`render.yaml` and the
  `Dockerfile` are an alternative API host with Tesseract, on Render's free plan, which sleeps after 15
  minutes idle.)
* The first request after a quiet period is slower (cold start). Neon's free database also pauses when idle
  and wakes on the next request.
* AI free tiers have daily limits; when all are used up the AI panels say so and the rest of the app works.
* Shops such as Blinkit, Zepto or BigBasket often refuse automatic fetches from servers. Uploading a saved
  page is the dependable route for them.
* Free plans can change. Nothing here is guaranteed to stay free forever.

---

## 8. Browser extension (`extension/`)

A Chrome/Edge extension. On a product page, click it, check the details, and send them to the API; the
popup shows the grade, price per 100 g/ml, other shops' prices and alternatives. It only runs when clicked,
and on shop sites it does not read the page (you type what you see) because their terms forbid automated
collection. Its default API address is your own computer (`http://localhost:8000`); in its Options page
you can enter the hosted address instead. Install steps: `extension/README.md`.

---

## 9. Running it on your own computer

Easiest (needs Docker):

```bash
cp .env.example .env
docker compose up --build
```

Then open <http://localhost:3000>. Without Docker, use `./run.sh setup`, `./run.sh migrate`,
`./run.sh seed`, `./run.sh api` and `./run.sh web`. Full steps: `docs/deployment.md` and
`docs/INSTALLATION_AND_EXECUTION.md`.

Useful `run.sh` commands: `test` (Python tests), `test-web` (web tests), `off` / `off-export` (load more
Open Food Facts data), `market-prices` (load price files), `rescore` (recalculate all scores),
`demo-pages` (offline demo pages).

---

## 10. Tests

* `tests/`: 344 Python tests (scoring, extraction, OCR, database, API, AI insights, extension, URL cleaning).
* `web/src/__tests__/`: 55 frontend tests.
* `extension/tests/`: extension tests.

Last run on 1 December 2026: **344 Python and 55 web tests passed**, TypeScript check, ESLint and the
production build passed. Run them with `./run.sh test` and `./run.sh test-web`.

Measured accuracy (see `docs/EVALUATION_V1_REPORT.md`): agreement with official Nutri-Score has Spearman
ρ 0.74 on 1,712 products; exact grade match 61 %. Photo OCR reads about 1 % of nutrient fields correctly,
and shop pages are rarely readable automatically. These are honest weak points, not hidden.

---

## 11. Security and secrets

* Keys live only in `.env` on your computer (ignored by git) and in Vercel's environment settings.
* `.env.example` contains only empty placeholders.
* No key appears in the code, the git history or the built website (checked 28 Nov and 1 Dec 2026).
* The fetcher blocks private network addresses, limits size and time, and is rate-limited.
* **To do:** the Groq and Gemini keys were once pasted into a chat, so create new keys and replace them in
  `.env` and in Vercel.

---

## 12. Other documents

| Document | Topic |
| --- | --- |
| `README.md` | Short overview and quick start |
| `docs/SYSTEM_ARCHITECTURE.md`, `docs/architecture.md` | Architecture in depth |
| `docs/FOOD_INTELLIGENCE_AND_SCORING.md`, `docs/methodology.md`, `docs/regulatory_rules.md` | Scoring and FSSAI rules |
| `docs/AI_ML_METHODOLOGY.md` | What is and is not AI/ML |
| `docs/DATABASE_AND_API.md`, `docs/api.md` | Database and API |
| `docs/DATASET_AND_DATA_ENGINEERING.md`, `docs/data_sources.md` | Datasets and sources |
| `docs/deployment.md` | Every way to run and host the app |
| `docs/USER_INTERFACE_AND_USER_GUIDE.md` | Using the website |
| `docs/TESTING_AND_TROUBLESHOOTING.md` | Tests and common problems |
| `docs/EVALUATION_V1_REPORT.md` | Accuracy measurement |
| `docs/PROJECT_STATUS_AND_FUTURE_SCOPE.md` | Status and future work |
| `docs/POWER_BI_DATA_MODEL_GUIDE.md`, `docs/MASTER_EXCEL_WORKBOOK_GUIDE.md` | Power BI and Excel workbook |
| `reports/` | Test reports, security audit, compliance register, research reports |
| `DESIGN.md` | Visual design of the website |

---

## 13. Not done yet / future work

* Photo reading on the hosted site (needs Tesseract on another host, or a paid key).
* Barcode scanning, personalisation, basket optimisation and lab-tested evidence.
* A trained machine-learning model (scoring is rule-based today).
* Automatic reading of large Indian shop sites (blocked by their terms and technology).
