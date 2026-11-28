# Project Demonstration Readiness Report

Test date: 20 Nov 2026.

## Verdict

**Ready for a guided academic demonstration on localhost, with a scripted path. Not ready to present
accuracy claims, price intelligence or an ML contribution.**

The application runs end to end locally. The API is healthy on the local database with 507 products, all 10
web routes load, the production build succeeds, and 266 Python tests (also passing on PostgreSQL earlier
today) and 51 web tests pass. What a demonstration must avoid is just as clear: live shop pages and pack
photos rarely give usable nutrition, there are no real dated prices, and no model has been trained.

## Safe demonstration path (tested today)

1. Start the API (`./run.sh api`) and the web app (`./run.sh web`). Check that `/api/health` shows
   `database: ok`.
2. **Search and open a stored Open Food Facts product** (e.g. `/products/250`): evidence labels, per-100
   values, "Not found" for missing fields, explanations, ingredient explorer, claim panel.
3. **Compare** 2–4 products in one category: unit-price pick ("lowest price per 100 g"), not cheapest pack.
4. **Alternatives** with a stated reason ("less sugar …"), and the honest empty-result message.
5. **Safety:** type `http://127.0.0.1/admin`. It is blocked with a clear message.
6. **Saved page upload:** upload a page saved from the browser (the fixture path works).
7. **Methodology** page and the master workbook / Power BI model guide.

## Avoid or caveat in the demonstration

| Area | Why | What to say |
|---|---|---|
| Live Blinkit / Zepto URL | often refused (403); nutrients 0 % on 12 real pages | "We fetch one page only on request and fall back to upload" |
| Pack photo | 1 % field accuracy on 57 real photos | "Experimental; corrections are taken from the user" |
| Manual entry with unusual numbers | "-5", "1,200", "150" are mis-handled (QA-02 to QA-04) | fix before the demo, or avoid |
| Dashboard totals | shows 34 synthetic instead of 40 (QA-06) | fix, or don't quote those numbers |
| Prices | 101 rows, 80 unverified, one day | do not show trends or "lowest price" claims |
| Grades | B/C recall ~6 % vs Nutri-Score | quote rank agreement ρ 0.74, not accuracy |
| Mobile | methodology and dashboard overflow (QA-07) | demo on desktop |
| Next.js advisory | fixed in the working tree (16.4.6), uncommitted | commit before redeploying |

## Readiness by area

| Area | Status |
|---|---|
| Functional (local) | PARTIAL: works; value parser bugs |
| Data | PARTIAL: 26K OFF + 852 Mendeley unverified; 0 verified |
| AI/ML | NOT READY as ML; rule-based methods are honestly described |
| Power BI | PARTIAL: workbook import-ready, report not built |
| Academic demonstration | READY with the path above |

## Highest-priority corrective task

Fix the nutrient value parser (`src/normalise/build.py:_nutrient_value`): signs, "<", thousands separators
and range checks, with regression tests. It silently corrupts data in every input path (URL, upload, manual).
Then commit the Next.js 16.4.6 upgrade that is already in the working tree.
