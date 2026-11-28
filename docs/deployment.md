# Setup and deployment

## Option A: Docker Compose (one command)

```bash
cp .env.example .env          # set POSTGRES_PASSWORD; ANTHROPIC_API_KEY and GEMINI_API_KEY are optional
docker compose up --build
```

* `db`: PostgreSQL 16 with a named volume.
* `migrate`: runs `alembic upgrade head`, loads the regulatory rules and, into an empty database only, the
  466 real Open Food Facts records and the 40 labelled synthetic ones.
* `api`: FastAPI on <http://localhost:8000> (OpenAPI docs at `/docs`).
* `web`: Next.js on <http://localhost:3000>; the browser calls `/api/*` on the same origin and Next.js
  forwards it to the API (`API_BASE_URL`, set at build time for the rewrite).

## Option B: local processes

Requirements: Python 3.11+, Node 20+ (tested with Node 22), PostgreSQL 14+ (or `./run.sh db` for Docker).

```bash
./run.sh setup                 # .venv + Python packages, and npm ci in web/
cp .env.example .env           # set DATABASE_URL
./run.sh db                    # optional: PostgreSQL in Docker
./run.sh migrate               # schema + regulatory rules
./run.sh seed                  # 466 real OFF records + 40 labelled synthetic ones, then scores everything
./run.sh api                   # http://localhost:8000/docs
./run.sh web                   # http://localhost:3000
```

**Photo reading.** Pack photos and screenshots are read offline by the free Tesseract OCR program. Install it
once (macOS with Homebrew: `brew install tesseract`; Ubuntu: `sudo apt install tesseract-ocr`), run
`./run.sh setup` for the Python package, and restart the API. Setting `ANTHROPIC_API_KEY` in `.env` switches
photo reading to Claude, which copes better with curved or shiny packs.
Setting `GEMINI_API_KEY` enables the optional Google Search-grounded AI answer for product queries that are not
found in the stored catalogue or Open Food Facts. Gemini answers remain labelled as unverified and are not stored
as product evidence.

**PostgreSQL without Docker** (for example Postgres.app or Homebrew on a Mac). `./run.sh migrate` needs a
role and database matching `DATABASE_URL`; "password authentication failed for user fdi" means they do not
exist yet or the password differs. Create them once as the PostgreSQL superuser (Postgres.app puts `psql`
in `/Applications/Postgres.app/Contents/Versions/latest/bin/`; Homebrew in `$(brew --prefix)/bin/`):

```bash
psql -h localhost -d postgres -c "CREATE ROLE fdi LOGIN PASSWORD 'change_me_locally';"
psql -h localhost -d postgres -c "CREATE DATABASE fdi OWNER fdi;"
```

Use the same password in `DATABASE_URL` in `.env`
(`postgresql://fdi:change_me_locally@localhost:5432/fdi`), then run `./run.sh migrate` and `./run.sh seed`.
If the superuser needs a password, add `-U postgres` and enter it when asked.

`.env` is read by bash, so quote any value containing `&`, for example a socket URL:
`DATABASE_URL='postgresql://fdi@/fdi?host=/tmp&port=5433'`. Unquoted, the `&` silently drops the variable.

**Clean-install check (16 Oct 2026).** A fresh clone of the repository was set up by following the steps
above, on Python 3.13, Node 22 and PostgreSQL 16, with no Docker. These all worked:

* `setup`: 1 min 16 s;
* `migrate`: 18 rules loaded;
* `seed`: 506 records;
* `test`: 141 passed;
* `test-web`: 33 passed;
* the database tests on PostgreSQL: 18 passed.

`api` and `web` both started. `/api/health` reported 506 products, every page returned 200, the report
page rendered in Chromium, and a private address was refused with `blocked_destination`. The only failure
was the unquoted `&` above, which came from the check's own socket URL; the default URL has no `&`.
Option A was not run because Docker was not available.

Load real Open Food Facts data where the network allows it:

```bash
./run.sh off --per-category 200          # data/raw/off_india.jsonl, then ingests it
PYTHONPATH=src .venv/bin/python -m database.ingest --purge-synthetic   # optional: drop the demo records
```

Local URL demo without internet: `./run.sh demo-pages` serves the synthetic test pages on
`127.0.0.1:8090`. Start the API with `FETCH_DEV_ALLOW_HOSTS=127.0.0.1:8090` so that one host:port passes
the private-address check, then analyse `http://127.0.0.1:8090/cereal_jsonld.html` in the web app. Never
set `FETCH_DEV_ALLOW_HOSTS` on a shared deployment.

## Option C: hosted on Vercel (two projects) with a Neon database

* **Web**: a Vercel project with Root Directory `web`. The browser only talks to it; its `/api/*` rewrite
  forwards to the API project, so no CORS setup is needed.
* **API**: a second Vercel project with the repository root as its root. `api/index.py` is the entry,
  `api/requirements.txt` its slimmed dependencies (Vercel's size limit), and `vercel.json` sends every
  path to it. The first cold start applies the migrations and loads the sample data into an empty database.
  Cold starts migrate only up to `DB_MIGRATE_TARGET` (default `0002`), so a new schema change never reaches
  the hosted database by itself. To apply `0003` (the `ai_insight` table behind the AI explanation and local
  alternatives panels), set `DB_MIGRATE_TARGET=head` in the API project's environment variables and redeploy.
  Until then those two panels report an error; every other feature works.
* **Database**: add Neon from the API project's Storage tab; it sets `DATABASE_URL` (and
  `DATABASE_URL_UNPOOLED`, used for migrations).

Limits on Vercel: there is no Tesseract program, so pack photos are read only when `ANTHROPIC_API_KEY`
is set (saved product pages work either way); uploads are capped at 4.5 MB; scikit-learn is left out and
`src/recommend/similarity.py` uses an equivalent plain-Python TF-IDF (same scores).

Steps:

1. Deploy the API project from the repository root (Vercel import, or `npx vercel --prod` in the root).
2. In that project: Storage > Create Database > Neon, connect it to the project, then redeploy.
   Check `https://<api-project>.vercel.app/api/health`.
3. In the web project: Settings > Environment Variables, set `API_BASE_URL` to the API address, then
   redeploy (the rewrite target is fixed at build time).

Shops such as Blinkit or Zepto may refuse page fetches from hosted servers, so uploading a saved page
remains the dependable route.

`render.yaml` is the alternative for the API when photo reading must work without an API key: Render
runs the Dockerfile, which includes Tesseract.

## Tests

```bash
./run.sh test                                   # Python tests (SQLite in memory for the DB tests)
TEST_DATABASE_URL=postgresql://... ./run.sh test tests/test_api_db.py   # same tests on PostgreSQL via Alembic
./run.sh test-web                               # frontend component tests
PYTHONPATH=src .venv/bin/python -m evaluation.run   # evaluation results -> reports/evaluation_results.json
```

## Production notes

* Secrets only in environment variables; `.env` is git-ignored.
* Put the API behind an egress firewall that blocks private address ranges (the fetcher checks DNS before
  connecting, which does not fully exclude DNS rebinding).
* The rate limiter is in-process; with several API workers use a shared limiter at the proxy.
* Run `python -m database.ingest --rescore` after changing `config/scoring.json` or a reference CSV, and
  bump `methodology_version` so stored results stay traceable to the method that produced them.
