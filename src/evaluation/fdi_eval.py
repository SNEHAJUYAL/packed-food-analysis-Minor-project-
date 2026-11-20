"""The one repeatable measurement of the Food Decision Intelligence app.

    PYTHONPATH=src .venv/bin/python -m evaluation.fdi_eval
    -> reports/fdi_eval_results.json and reports/fdi_eval_results.md

Reads only data/eval/fdi_eval_v1.jsonl and its local cache (built by scripts/build_eval_set.py). Nothing
is fetched and no paid API is called, so the same code and data give the same numbers every time
(OCR timings vary with the machine). Every number carries its n.

How a field is marked:
  correct   the app found the field and it is within tolerance of the truth
  wrong     the app found the field but the value is outside tolerance
  missing   the app did not find the field (or found it but could not use it, e.g. no per-100 basis)
Tolerance: within 5 % of the truth, or within an absolute margin (energy 5 kcal, sodium 10 mg, grams 0.2 g),
whichever is larger. This allows for rounding on the pack, not for misreading.
  accuracy  = correct / all truth fields       (the headline: how often the app gives the right number)
  precision = correct / (correct + wrong)      (when it gives a number, how often it is right)
  coverage  = (correct + wrong) / all          (how often it gives a number at all)
"""
from __future__ import annotations

import hashlib
import json
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

from rapidfuzz import fuzz

from core.config import ROOT
from core.schema import Evidence, EvidenceLabel
from database.ingest import to_extraction
from evaluation.nutriscore import GRADES, ORDER, _band, _bootstrap, compare
from extract.html_parser import extract_html
from extract.jsonld import extract_jsonld
from normalise.build import build_product
from normalise.ingredients import normalise_ingredients
from pipeline import analyse_product

DATA = ROOT / "data" / "eval" / "fdi_eval_v1.jsonl"
CACHE = ROOT / "data" / "eval" / "cache"
OUT_JSON = ROOT / "reports" / "fdi_eval_results.json"
OUT_MD = ROOT / "reports" / "fdi_eval_results.md"
ABS_TOL = {"energy": 5.0, "sodium": 10.0}
REL_TOL = 0.05
NUTRIENTS = ["energy", "protein", "carbohydrate", "total_sugars", "added_sugars", "total_fat",
             "saturated_fat", "trans_fat", "fibre", "sodium"]


def _cached(url: Optional[str], ext: str) -> Optional[Path]:
    if not url:
        return None
    p = CACHE / (hashlib.sha256(url.encode()).hexdigest()[:24] + ext)
    return p if p.exists() else None


def _judge(field: str, truth: float, pred: Optional[float]) -> str:
    if pred is None:
        return "missing"
    tol = max(REL_TOL * abs(truth), ABS_TOL.get(field, 0.2))
    return "correct" if abs(pred - truth) <= tol else "wrong"


def _rates(c: Counter) -> dict:
    n = c["correct"] + c["wrong"] + c["missing"]
    found = c["correct"] + c["wrong"]
    r = lambda a, b: round(a / b, 3) if b else None  # noqa: E731
    return {"n": n, "correct": c["correct"], "wrong": c["wrong"], "missing": c["missing"],
            "accuracy": r(c["correct"], n), "precision": r(c["correct"], found), "coverage": r(found, n)}


def _names(text: Optional[str]) -> list[str]:
    if not text:
        return []
    return [i["name"] or i["text"].lower() for i in normalise_ingredients(text)["items"] if (i["name"] or i["text"])]


def ingredient_prf(truth: Optional[str], pred: Optional[str]) -> Optional[dict]:
    """Top-level ingredient names matched one-to-one with fuzzy ratio >= 85."""
    gold = _names(truth)
    if not gold:
        return None
    got = _names(pred)
    unused = list(got)
    tp = 0
    for g in gold:
        best = max(unused, key=lambda p: fuzz.ratio(g, p), default=None)
        if best is not None and fuzz.ratio(g, best) >= 85:
            tp += 1
            unused.remove(best)
    return {"tp": tp, "fp": len(got) - tp, "fn": len(gold) - tp}


def _prf_total(rows: list[dict]) -> dict:
    tp, fp, fn = (sum(r[k] for r in rows) for k in ("tp", "fp", "fn"))
    p = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    f1 = 2 * p * rec / (p + rec) if p and rec else (0.0 if p is not None and rec is not None else None)
    return {"products": len(rows), "gold_ingredients": tp + fn, "tp": tp, "fp": fp, "fn": fn,
            "precision": None if p is None else round(p, 3), "recall": None if rec is None else round(rec, 3),
            "f1": None if f1 is None else round(f1, 3)}


def _values(p) -> dict:
    return {k: (ev.value if ev is not None and ev.known else None) for k, ev in p.nutrition.items()}


# --- task 1: Nutri-Score agreement ---------------------------------------------------------------

def eval_nutriscore(records: list[dict]) -> dict:
    funnel, rows = Counter(records=len(records)), []
    t0 = time.perf_counter()
    for r in records:
        rec = r["input"]["off_record"]
        p = build_product([to_extraction(rec)], url=None)
        p.category = Evidence(value=r["category"], label=EvidenceLabel.INTERPRETED)
        nut = analyse_product(p)["dimensions"]["nutrition"]
        if nut["score"] is None:
            funnel["nutrition_score_unknown"] += 1
            continue
        funnel["compared"] += 1
        rows.append({"code": rec.get("code"), "name": rec.get("product_name"), "brand": rec.get("brands"),
                     "category": r["category"], "nutriscore": r["truth"]["nutriscore_grade"],
                     "n": round(nut["score"], 1), "coverage": round(nut["detail"]["coverage"], 2),
                     "missing": nut["detail"]["missing"],
                     "subscores": {k: v["subscore"] for k, v in nut["subscores"].items()}})
    ms = 1000 * (time.perf_counter() - t0) / max(len(records), 1)
    res = compare(rows)
    bands = [_band(x["n"]) for x in rows]
    recalls = {}
    for g in GRADES:
        idx = [i for i, x in enumerate(rows) if x["nutriscore"] == g]
        if idx:
            recalls[g] = round(sum(bands[i] == g for i in idx) / len(idx), 3)
    res["balanced_grade_accuracy"] = round(statistics.mean(recalls.values()), 3) if recalls else None
    res["per_grade_recall"] = recalls
    res["majority_baseline_exact"] = round(max(Counter(x["nutriscore"] for x in rows).values()) / len(rows), 3) if rows else None
    res["largest_disagreements"] = res["largest_disagreements"][:8]
    return {"funnel": dict(funnel), "scoring_ms_per_product": round(ms, 2), **res}


# --- task 2: real pack photos --------------------------------------------------------------------

def eval_photos(records: list[dict]) -> dict:
    from extract.label_ocr import available, parse_label_text, read_text

    if not available():
        return {"status": "not run: Tesseract OCR is not installed (brew install tesseract)"}
    per_field = defaultdict(Counter)
    overall = Counter()
    ing_rows, timings, failures, products = [], [], Counter(), []
    grade_same = grade_n = 0
    for r in records:
        img = _cached(r["input"]["nutrition_image_url"], ".jpg")
        if img is None:
            failures["image_not_in_cache"] += 1
            continue
        t0 = time.perf_counter()
        text = read_text(img.read_bytes())
        ing_img = _cached(r["input"].get("ingredients_image_url"), ".jpg")
        if ing_img is not None:
            text += "\n\n" + read_text(ing_img.read_bytes())
        ex = parse_label_text(text)
        p = build_product([ex], url=None)
        timings.append(1000 * (time.perf_counter() - t0))
        pred = _values(p)
        if ex["nutrition"] and p.nutrition_basis is None:
            failures["panel_read_but_basis_not_found"] += 1
        if not ex["nutrition"]:
            failures["no_nutrient_rows_read"] += 1
        outcomes = {}
        for field, truth in r["truth"]["nutrition_per_100"].items():
            o = _judge(field, truth, pred.get(field))
            per_field[field][o] += 1
            overall[o] += 1
            outcomes[field] = {"truth": truth, "app": pred.get(field), "outcome": o}
        ing = ingredient_prf(r["truth"].get("ingredients_text"), ex.get("ingredients_text"))
        if ing is not None:
            ing_rows.append(ing)
        # End to end: does the photo give the same nutrition grade as the typed values?
        cat = Evidence(value=r["category"], label=EvidenceLabel.INTERPRETED)
        p.category = cat
        typed = build_product([to_extraction({"product_name": r.get("name"), "quantity": "100 g",
                                              "nutriments": {k: v for k, v in _truth_as_off(r).items()}})])
        typed.category = cat
        n_photo = analyse_product(p)["dimensions"]["nutrition"]["score"]
        n_typed = analyse_product(typed)["dimensions"]["nutrition"]["score"]
        if n_typed is not None:
            grade_n += 1
            grade_same += n_photo is not None and _band(n_photo) == _band(n_typed)
        products.append({"id": r["id"], "name": r.get("name"), "fields": outcomes,
                         "basis_found": p.nutrition_basis, "ocr_ms": round(timings[-1])})
    return {
        "n_products": len(products), "failures": dict(failures),
        "nutrient_fields_overall": _rates(overall),
        "nutrient_fields_by_field": {f: _rates(per_field[f]) for f in NUTRIENTS if per_field[f]},
        "ingredients": _prf_total(ing_rows),
        "same_nutrition_grade_as_typed_values": {"n": grade_n, "same": grade_same,
                                                 "rate": round(grade_same / grade_n, 3) if grade_n else None},
        "ocr_ms": _timing(timings), "products": products,
    }


def _truth_as_off(r: dict) -> dict:
    back = {"energy": "energy-kcal_100g", "protein": "proteins_100g", "carbohydrate": "carbohydrates_100g",
            "total_sugars": "sugars_100g", "total_fat": "fat_100g", "saturated_fat": "saturated-fat_100g",
            "fibre": "fiber_100g", "sodium": "sodium_100g"}
    return {back[k]: (v / 1000 if k == "sodium" else v) for k, v in r["truth"]["nutrition_per_100"].items() if k in back}


def _timing(ms: list[float]) -> Optional[dict]:
    if not ms:
        return None
    ms = sorted(ms)
    return {"n": len(ms), "median": round(statistics.median(ms)), "p90": round(ms[int(0.9 * (len(ms) - 1))]),
            "max": round(ms[-1])}


# --- task 3: real shop pages ---------------------------------------------------------------------

def eval_shops(records: list[dict]) -> dict:
    per_field = defaultdict(Counter)
    overall = Counter()
    ing_rows, pages, ident = [], [], Counter()
    fetched = 0
    for r in records:
        snap = r["input"].get("snapshot")
        html = (CACHE / snap).read_text(encoding="utf-8") if snap and (CACHE / snap).exists() else None
        truth = r["truth"]
        if html is None:
            p, ex_ing, sources = None, None, []
        else:
            fetched += 1
            found = [f for f in (extract_jsonld(html, r["source_url"]), extract_html(html, r["source_url"])) if f]
            p = build_product(found, url=r["source_url"])
            ex_ing = p.ingredients_raw.value if p.ingredients_raw.known else None
            sources = [f["source"] for f in found]
        pred = _values(p) if p else {}
        outcomes = {}
        for field, t in truth["nutrition_per_100"].items():
            o = _judge(field, t, pred.get(field))
            per_field[field][o] += 1
            overall[o] += 1
            outcomes[field] = o
        name_ok = bool(p and p.name.known and fuzz.token_set_ratio(truth["name"].lower(), str(p.name.value).lower()) >= 80)
        brand_ok = bool(p and p.brand.known and fuzz.token_set_ratio(truth["brand"].lower(), str(p.brand.value).lower()) >= 80)
        ident["name_correct"] += name_ok
        ident["brand_correct"] += brand_ok
        ing = ingredient_prf(truth.get("ingredients_text"), ex_ing)
        if ing is not None:
            ing_rows.append(ing)
        pages.append({"id": r["id"], "name": truth["name"], "shop_url": r["source_url"],
                      "fetch_status": r["input"]["fetch_status"], "fetch_ms": r["input"].get("fetch_ms"),
                      "extractors_with_output": sources, "name_ok": name_ok, "brand_ok": brand_ok,
                      "nutrients": Counter(outcomes.values())})
    n = len(records)
    return {
        "n_pages": n, "pages_fetched": fetched, "fetch_rate": round(fetched / n, 3) if n else None,
        "name_accuracy": round(ident["name_correct"] / n, 3) if n else None,
        "brand_accuracy": round(ident["brand_correct"] / n, 3) if n else None,
        "nutrient_fields_overall": _rates(overall),
        "nutrient_fields_by_field": {f: _rates(per_field[f]) for f in NUTRIENTS if per_field[f]},
        "ingredients": _prf_total(ing_rows),
        "fetch_ms": _timing([pg["fetch_ms"] for pg in pages if pg["fetch_ms"] is not None]),
        "pages": pages,
    }


# --- report --------------------------------------------------------------------------------------

def main() -> dict:
    records = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_task = defaultdict(list)
    for r in records:
        by_task[r["task"]].append(r)
    result = {
        "dataset": str(DATA.relative_to(ROOT)), "dataset_sha256": hashlib.sha256(DATA.read_bytes()).hexdigest()[:16],
        "records": {t: len(v) for t, v in by_task.items()},
        "tolerance": f"within {int(REL_TOL * 100)} % or absolute (energy 5 kcal, sodium 10 mg, others 0.2 g)",
        "nutriscore": eval_nutriscore(by_task["nutriscore"]),
        "label_photo": eval_photos(by_task["label_photo"]),
        "shop_page": eval_shops(by_task["shop_page"]),
    }
    OUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False, default=dict) + "\n", encoding="utf-8")
    OUT_MD.write_text(markdown(result), encoding="utf-8")
    return result


def _pct(v) -> str:
    return "n/a" if v is None else f"{100 * v:.0f} %"


def _field_table(rows: dict) -> list[str]:
    out = ["| Field | n | Accuracy | Precision (when found) | Coverage |", "|---|---:|---:|---:|---:|"]
    for f, r in rows.items():
        out.append(f"| {f} | {r['n']} | {_pct(r['accuracy'])} | {_pct(r['precision'])} | {_pct(r['coverage'])} |")
    return out


def markdown(res: dict) -> str:
    ns, ph, sp = res["nutriscore"], res["label_photo"], res["shop_page"]
    L = ["# FDI evaluation results (generated)", "",
         f"Dataset `{res['dataset']}` (sha256 {res['dataset_sha256']}), records {res['records']}.",
         f"Field tolerance: {res['tolerance']}. Re-run: `PYTHONPATH=src .venv/bin/python -m evaluation.fdi_eval`.", "",
         "## 1. Nutrition score vs Nutri-Score (agreement with a reference scheme, not health truth)", "",
         f"- Compared: {ns['n_products']} products (funnel {ns['funnel']})",
         f"- Spearman ρ = {ns['spearman']} (95 % CI {ns['spearman_95ci']}); Kendall τ-b = {ns['kendall_tau_b']} "
         f"(95 % CI {ns['kendall_95ci']})",
         f"- Same A–E grade: {_pct(ns['band_agreement']['exact_rate'])}; within one grade: "
         f"{_pct(ns['band_agreement']['within_one_rate'])}; balanced accuracy over the five grades: "
         f"{_pct(ns['balanced_grade_accuracy'])} (always guessing the commonest grade would score "
         f"{_pct(ns['majority_baseline_exact'])} exact)",
         f"- Per-grade recall: {ns['per_grade_recall']}", "",
         "| Category | n | Spearman ρ | 95 % CI |", "|---|---:|---:|---|"]
    for c, v in ns["by_category"].items():
        L.append(f"| {c} | {v['n']} | {v['spearman']} | {v['spearman_95ci']} |")
    L += ["", "## 2. Reading real pack photos (free Tesseract OCR path)", ""]
    if "status" in ph:
        L.append(ph["status"])
    else:
        o = ph["nutrient_fields_overall"]
        L += [f"- {ph['n_products']} products, {o['n']} nutrient fields. Accuracy {_pct(o['accuracy'])}, "
              f"precision {_pct(o['precision'])}, coverage {_pct(o['coverage'])}.",
              f"- Failure causes: {ph['failures']}",
              f"- Ingredients (top-level names): {ph['ingredients']}",
              f"- Photo gives the same nutrition grade as the typed values: "
              f"{ph['same_nutrition_grade_as_typed_values']}",
              f"- OCR time per product (ms): {ph['ocr_ms']}", ""] + _field_table(ph["nutrient_fields_by_field"])
    o = sp["nutrient_fields_overall"]
    L += ["", "## 3. Reading real shop pages (deterministic JSON-LD + HTML extractors)", "",
          f"- {sp['n_pages']} pages; fetched {sp['pages_fetched']} ({_pct(sp['fetch_rate'])}); fetch ms {sp['fetch_ms']}",
          f"- Name correct {_pct(sp['name_accuracy'])}, brand correct {_pct(sp['brand_accuracy'])} (of all pages)",
          f"- Nutrient fields: {o['n']}; accuracy {_pct(o['accuracy'])}, precision {_pct(o['precision'])}, "
          f"coverage {_pct(o['coverage'])}",
          f"- Ingredients: {sp['ingredients']}", "",
          "| Page | Fetch | Extractors | Name | Nutrients |", "|---|---|---|---|---|"]
    for pg in sp["pages"]:
        L.append(f"| {pg['name']} | {pg['fetch_status'][:40]} | {', '.join(pg['extractors_with_output']) or '-'} | "
                 f"{'yes' if pg['name_ok'] else 'no'} | {dict(pg['nutrients'])} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    r = main()
    print(OUT_MD.read_text(encoding="utf-8"))
