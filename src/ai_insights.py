"""Optional AI layer on top of the rule-based analysis (Gemini first, Groq as a fallback).

Two features, both clearly labelled as AI output and kept apart from the evidence tables:

1. ``explain``: a plain-language explanation of a stored analysis. The model gets the stored report and
   may only explain it. The score and grade are never changed. Any sentence that contains a number which
   is not in the report is dropped, so the model cannot add values of its own.
2. ``local_alternatives``: packaged products worth checking in the user's state or region of India. Gemini
   searches the web with Google Search grounding, and an answer with no web sources is discarded. Each
   suggestion is then looked up in the stored products and on Open Food Facts. When it is found, it is
   scored by this project's own engine and that score is shown. The model never supplies a price or says
   whether a product is in stock.

Both results are cached in ``ai_insight`` so that viewing a product again uses no free-tier quota.
Free tier only: GEMINI_API_KEY and GROQ_API_KEY from .env. The models can be changed with
GEMINI_ANALYSIS_MODEL (for example a Pro model) and GEMINI_MODEL (the Flash fallback).
"""
from __future__ import annotations

import json
import os
import re
from datetime import timedelta
from typing import Any, Callable, Optional

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import repository as repo
from database.models import AiInsight, utcnow

# Checked against the free tier on 28 Nov 2026: 3.5 Flash answers in seconds, 3.8 Flash often timed out,
# the 2.5 models are retired and no Pro text model is offered. Google Search grounding returned 429 (free quota).
DEFAULT_FLASH = "gemini-3.5-flash"
LITE_FALLBACK = "gemini-3.1-flash-lite"
TIMEOUT_MS = 45_000
LOCAL_TTL = timedelta(days=7)
MAX_LOCAL = 4

REGIONS = (
    "India", "Andaman and Nicobar Islands", "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh",
    "Chhattisgarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jammu and Kashmir", "Jharkhand", "Karnataka", "Kerala", "Ladakh", "Lakshadweep",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Puducherry",
    "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand",
    "West Bengal",
)

AI_LABEL = "AI explanation of the stored analysis. The score and grade above come from the rule-based engine and are unchanged."
LOCAL_LABEL = ("AI suggestions (with Google Search when the free quota allows). Grades shown are this app's own scores for products it could "
               "find; the rest are unverified. Prices and stock are not given: check the pack and the shop.")


class AiUnavailable(Exception):
    """No AI provider is configured, or every configured provider failed."""


# ---------------------------------------------------------------- output schemas sent to the models

class IngredientNote(BaseModel):
    ingredient: str
    note: str


class CautionNote(BaseModel):
    group: str = Field(description="Who should be careful, for example children or people with diabetes")
    reason: str


class ClaimNote(BaseModel):
    claim: str
    comment: str


class Explanation(BaseModel):
    summary: str = Field(description="Three to five plain sentences on what the analysis means for a shopper")
    ingredient_notes: list[IngredientNote] = Field(default_factory=list)
    caution_for: list[CautionNote] = Field(default_factory=list)
    claim_notes: list[ClaimNote] = Field(default_factory=list)
    tips: list[str] = Field(default_factory=list)


class Suggestion(BaseModel):
    name: str
    brand: Optional[str] = None
    why: str = Field(description="One sentence on why it may be a better choice, without numbers")


class Suggestions(BaseModel):
    suggestions: list[Suggestion] = Field(default_factory=list)


# ---------------------------------------------------------------- providers

def _env(name: str) -> Optional[str]:
    from answer import _env as read
    return read(name)


def analysis_models() -> list[str]:
    """Gemini models tried for explanations, best first, without duplicates."""
    return list(dict.fromkeys(m for m in (_env("GEMINI_ANALYSIS_MODEL"), _env("GEMINI_MODEL"), DEFAULT_FLASH,
                                          LITE_FALLBACK) if m))


def status() -> dict:
    gemini = bool(_env("GEMINI_API_KEY"))
    fallbacks = [name for name, key, _, _ in FALLBACKS if _env(key)]
    return {"explanation": gemini or bool(fallbacks), "local_alternatives": gemini or bool(fallbacks),
            "web_search": gemini, "models": analysis_models() if gemini else [], "fallbacks": fallbacks}


def _gemini(prompt: str, schema: type[BaseModel], model: str, search: bool, client=None) -> tuple[dict, list[dict]]:
    """One Gemini call returning (validated JSON, web sources from the grounding metadata)."""
    from google import genai
    from google.genai import types

    # Fail fast and move to the next model instead of the SDK's long retries on 429/504.
    client = client or genai.Client(api_key=_env("GEMINI_API_KEY"), http_options=types.HttpOptions(
        timeout=TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=1)))
    config = types.GenerateContentConfig(temperature=0.2, response_mime_type="application/json",
                                         response_schema=schema,
                                         tools=[types.Tool(google_search=types.GoogleSearch())] if search else None)
    response = client.models.generate_content(model=model, contents=prompt, config=config)
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, BaseModel):
        data = parsed.model_dump()
    elif isinstance(parsed, dict):
        data = schema.model_validate(parsed).model_dump()
    else:
        data = _json(getattr(response, "text", "") or "", schema)
    sources: list[dict] = []
    candidates = getattr(response, "candidates", None) or []
    meta = getattr(candidates[0], "grounding_metadata", None) if candidates else None
    for chunk in getattr(meta, "grounding_chunks", None) or []:
        web = getattr(chunk, "web", None)
        uri, title = getattr(web, "uri", None), getattr(web, "title", None)
        if uri and uri not in {x["url"] for x in sources}:
            sources.append({"title": title or uri, "url": uri})
    return data, sources[:8]


# Free OpenAI-style chat APIs, tried after Gemini in this order. Each is used only when its key is in .env.
# Groq: free tier. OpenRouter: free models (model ids ending in ":free", or the "openrouter/free" router), no card.
# Mistral: free "Experiment" plan (phone check, no card). Override a model with <NAME>_MODEL.
FALLBACKS = (
    ("groq", "GROQ_API_KEY", "https://api.groq.com/openai/v1/chat/completions", "openai/gpt-oss-120b"),
    ("openrouter", "OPENROUTER_API_KEY", "https://openrouter.ai/api/v1/chat/completions", "openrouter/free"),
    ("mistral", "MISTRAL_API_KEY", "https://api.mistral.ai/v1/chat/completions", "mistral-small-latest"),
)


def _chat(url: str, key_env: str, model: str, prompt: str, schema: type[BaseModel], http=None) -> dict:
    import httpx

    http = http or httpx.Client(timeout=45)
    hint = "Answer with one JSON object only, matching this JSON schema: " + json.dumps(schema.model_json_schema())
    r = http.post(url, headers={"Authorization": f"Bearer {_env(key_env)}"},
                  json={"model": model, "response_format": {"type": "json_object"}, "temperature": 0.2,
                        "messages": [{"role": "user", "content": prompt + "\n" + hint}]})
    r.raise_for_status()
    return _json(r.json()["choices"][0]["message"]["content"], schema)


def _groq(prompt: str, schema: type[BaseModel], http=None) -> dict:
    name, key, url, model = FALLBACKS[0]
    return _chat(url, key, os.environ.get("GROQ_MODEL", model), prompt, schema, http)


def fallback_attempts(prompt: str, schema: type[BaseModel], http=None) -> list[tuple[str, str, Callable[[], Any]]]:
    """The configured free fallback providers, as (provider, model, call) for _run."""
    out = []
    for name, key, url, default in FALLBACKS:
        if _env(key):
            model = _env(f"{name.upper()}_MODEL") or default
            out.append((name, model, (lambda url=url, key=key, model=model: _chat(url, key, model, prompt, schema, http))))
    return out


def _json(text: str, schema: type[BaseModel]) -> dict:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON in the model output")
    return schema.model_validate(json.loads(m.group(0))).model_dump()


def _run(attempts: list[tuple[str, str, Callable[[], Any]]]) -> tuple[str, str, Any]:
    """Try (provider, model, call) in order; a provider that fails or is rate limited is skipped."""
    errors = []
    for provider, model, call in attempts:
        try:
            return provider, model, call()
        except Exception as exc:  # noqa: BLE001 - any provider failure moves on to the next one
            errors.append(f"{model}: {type(exc).__name__}")
    raise AiUnavailable("; ".join(errors) or "No AI provider is configured (GEMINI_API_KEY or GROQ_API_KEY in .env).")


# ---------------------------------------------------------------- cache

def _aware(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=utcnow().tzinfo)


def _cached(s: Session, analysis_id: int, kind: str, region: Optional[str], max_age: Optional[timedelta]):
    row = s.scalar(select(AiInsight).where(AiInsight.analysis_id == analysis_id, AiInsight.kind == kind,
                                           AiInsight.region == region if region else AiInsight.region.is_(None))
                   .order_by(AiInsight.id.desc()).limit(1))
    if row is None:
        return None
    if max_age is not None and utcnow() - _aware(row.created_at) > max_age:
        return None
    return row


def _store(s: Session, product_id: int, analysis_id: int, kind: str, region: Optional[str], provider: str,
           model: str, payload: dict) -> AiInsight:
    row = AiInsight(product_id=product_id, analysis_id=analysis_id, kind=kind, region=region, provider=provider,
                    model=model, payload=payload)
    s.add(row)
    s.commit()
    return row


def _out(row: AiInsight, cached: bool, label: str) -> dict:
    return {**row.payload, "available": True, "provider": row.provider, "model": row.model, "cached": cached,
            "generated_at": row.created_at.isoformat(), "label": label}


# ---------------------------------------------------------------- explanation

def evidence(row, res) -> dict:
    """The part of the stored analysis the model may explain."""
    rep = res.report
    dims = rep["dimensions"]
    nut = dims["nutrition"]
    return {
        "product": {"name": row.name, "brand": row.brand, "category": row.category, "variant": row.variant,
                    "pack": f"{row.pack_size:g} {row.pack_unit}" if row.pack_size and row.pack_unit else None},
        "overall": {"score": rep["overall"].get("score"), "grade": rep["overall"].get("grade"), "status": res.status},
        "dimension_scores": {k: dims[k].get("score") for k in ("nutrition", "ingredients", "transparency",
                                                                "claims", "value")},
        "nutrition_basis": nut.get("basis"),
        "nutrition_facts": {k: {"value": v.get("value"), "unit": v.get("unit")}
                            for k, v in (nut.get("facts") or {}).items() if v and v.get("value") is not None},
        "traffic_lights": nut.get("traffic_lights") or {},
        "ingredients_text": (row.ingredients_text or "")[:2500] or None,
        "ingredient_groups": dims["ingredients"].get("groups") or {},
        "ingredient_findings": dims["ingredients"].get("explanation") or [],
        "claims": [{"text": c.get("matched_text"), "status": c.get("status"), "reason": c.get("reason")}
                   for c in dims["claims"].get("claims") or []],
        "allergens": row.allergens or [],
    }


EXPLAIN_PROMPT = """You explain a packaged-food analysis to a shopper in India in simple English.
Below is the stored analysis as JSON. It was produced by a rule-based engine from the product label.

Rules:
- Explain only what is in the JSON. Do not add nutrition values, scores, prices or facts about the product
  that are not in it. Do not give a new score or grade, and do not disagree with the grade.
- You may explain what an ingredient or additive generally is (for example what an INS number is used for),
  from general food-science knowledge, without numbers.
- Do not give medical advice. "People with diabetes may want to check the sugar" is fine; a diagnosis is not.
- If data is missing (status partial or insufficient_data), say which part is missing.
- Keep each list to at most five items.

Analysis JSON:
{evidence}"""


def _numbers(text: str) -> set[float]:
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text or "")
    return {float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)}


def check_numbers(data: dict, allowed_text: str) -> tuple[dict, int]:
    """Drop sentences and list items that contain a number not present in the evidence."""
    allowed = _numbers(allowed_text)
    dropped = 0

    def ok(t: str) -> bool:
        return _numbers(t) <= allowed

    sentences = re.split(r"(?<=[.!?])\s+", data.get("summary") or "")
    kept = [x for x in sentences if ok(x)]
    dropped += len(sentences) - len(kept)
    out = {"summary": " ".join(kept).strip()}
    for key, fields in (("ingredient_notes", ("ingredient", "note")), ("caution_for", ("group", "reason")),
                        ("claim_notes", ("claim", "comment"))):
        items = data.get(key) or []
        out[key] = [i for i in items if all(ok(i.get(f) or "") for f in fields)][:5]
        dropped += len(items) - len(out[key])
    tips = data.get("tips") or []
    out["tips"] = [t for t in tips if ok(t)][:5]
    dropped += len(tips) - len(out["tips"])
    return out, dropped


def _latest(s: Session, product_id: int):
    row = repo.get_row(s, product_id)
    if row is None:
        return None, None
    res = repo.latest_analysis(s, product_id)
    if res is None:
        from services import analyse_row
        analyse_row(s, row)
        res = repo.latest_analysis(s, product_id)
    return row, res


def explain(s: Session, product_id: int, refresh: bool = False, client=None, http=None) -> Optional[dict]:
    row, res = _latest(s, product_id)
    if row is None:
        return None
    if not refresh:
        hit = _cached(s, res.id, "explanation", None, None)
        if hit:
            return _out(hit, True, AI_LABEL)
    st = status()
    if not st["explanation"] and client is None:
        return {"available": False, "message": "AI explanations are off: add GEMINI_API_KEY (or GROQ_API_KEY, "
                                               "OPENROUTER_API_KEY or MISTRAL_API_KEY) to .env."}
    ev = evidence(row, res)
    ev_text = json.dumps(ev, ensure_ascii=False, default=str)
    prompt = EXPLAIN_PROMPT.format(evidence=ev_text)
    attempts = [("gemini", m, (lambda m=m: _gemini(prompt, Explanation, m, False, client)[0]))
                for m in (analysis_models() or [DEFAULT_FLASH])] if (st["models"] or client is not None) else []
    if client is None:
        attempts += fallback_attempts(prompt, Explanation, http)
    try:
        provider, model, data = _run(attempts)
    except AiUnavailable as exc:
        return {"available": False, "message": f"The AI explanation could not be produced ({str(exc)[:160]})."}
    data, dropped = check_numbers(data, ev_text)
    data["dropped_unsupported"] = dropped
    return _out(_store(s, product_id, res.id, "explanation", None, provider, model, data), False, AI_LABEL)


# ---------------------------------------------------------------- regional alternatives

LOCAL_PROMPT = """A shopper in {region}, India, is looking at this packaged food: {label} (category: {category}).
The analysis found these concerns: {concerns}.

Use Google Search to find up to {n} other packaged products of the same kind that are sold in {region}
(regional and local brands are welcome, as well as national ones) and that are likely to be a better choice
on those concerns. Prefer manufacturer pages and product labels as sources.
For each give the product name, the brand and one sentence on why, without numbers.
Do not give prices, discounts or stock information. Do not include {label} itself. If you cannot find any
with reasonable evidence, return an empty list."""


PLAIN_NOTE = "You have no web access. Name only real products you are confident exist. "


def normalise_region(region: Optional[str]) -> str:
    if not region:
        return "India"
    for r in REGIONS:
        if r.lower() == region.strip().lower():
            return r
    raise ValueError(f"Unknown region '{region}'. Choose an Indian state or union territory, or India.")


def _concerns(res) -> list[str]:
    rep = res.report
    nut = rep["dimensions"]["nutrition"]
    out = []
    for k, light in (nut.get("traffic_lights") or {}).items():
        if light == "red":
            out.append(("low " if k in ("fibre", "protein") else "high ") + k.replace("_", " "))
    for cls in (rep["dimensions"]["ingredients"].get("groups") or {}):
        if cls in ("added_sugar", "oil_palm", "hydrogenated_fat", "artificial_sweetener", "synthetic_colour",
                   "flavour_enhancer", "refined_flour"):
            out.append(cls.replace("oil_palm", "palm oil").replace("_", " "))
    return out[:6]


def _verify(s: Session, src_id: int, src_res, sug: dict, finder) -> dict:
    """Look the suggestion up; when found, attach this app's own score for it."""
    from answer import _label
    q = _label(sug.get("name"), sug.get("brand"))
    item = {"name": sug.get("name"), "brand": sug.get("brand"), "why": sug.get("why"), "verified": False,
            "product_id": None, "grade": None, "overall": None, "better_than_current": None, "found_via": None}
    try:
        pid, how, _ = finder(s, q)
    except Exception:  # noqa: BLE001 - a lookup failure leaves the suggestion unverified
        pid, how = None, "not_found"
    if pid is None or pid == src_id:
        return item if pid is None else {}
    res = repo.latest_analysis(s, pid)
    if res is None:
        return item
    row = repo.get_row(s, pid)
    better = (res.overall_score > src_res.overall_score
              if res.overall_score is not None and src_res.overall_score is not None else None)
    from answer import _label
    item.update({"verified": True, "product_id": pid, "matched_name": _label(row.name, row.brand),
                 "grade": res.grade, "overall": res.overall_score, "better_than_current": better, "found_via": how})
    return item


def local_alternatives(s: Session, product_id: int, region: Optional[str] = None, refresh: bool = False,
                       client=None, finder=None) -> Optional[dict]:
    region = normalise_region(region)
    row, res = _latest(s, product_id)
    if row is None:
        return None
    if not refresh:
        hit = _cached(s, res.id, "local_alternatives", region, LOCAL_TTL)
        if hit and not hit.payload.get("grounded", True) and utcnow() - _aware(hit.created_at) > timedelta(days=1):
            hit = None  # an answer made without web search is retried sooner
        if hit:
            return _out(hit, True, LOCAL_LABEL)
    st = status()
    if not st["local_alternatives"] and client is None:
        return {"available": False, "region": region,
                "message": "Regional suggestions are off: add GEMINI_API_KEY (or another free AI key) to .env."}
    from answer import _find, _label
    label = _label(row.name, row.brand)
    concerns = _concerns(res)
    prompt = LOCAL_PROMPT.format(region=region, label=label, category=(row.category or "packaged food").replace("_", " "),
                                 concerns=", ".join(concerns) or "none in particular; look for an overall better option",
                                 n=MAX_LOCAL)
    models = analysis_models() if (st["web_search"] or client is not None) else []
    attempts = [("gemini", m, (lambda m=m: _gemini(prompt, Suggestions, m, True, client))) for m in models]
    grounded = True
    try:
        provider, model, (data, sources) = _run(attempts)
        if not sources:
            raise AiUnavailable("no web sources")
    except AiUnavailable:
        # Without web search (free search quota used up, or nothing found) the names are only ideas. They are
        # still shown, but marked as unverified AI ideas unless this app can find the product and score it.
        grounded, sources = False, []
        plain = PLAIN_NOTE + prompt.replace("Use Google Search to find", "Suggest")
        attempts = [("gemini", m, (lambda m=m: _gemini(plain, Suggestions, m, False, client)[0])) for m in models]
        if client is None:
            attempts += fallback_attempts(plain, Suggestions)
        try:
            provider, model, data = _run(attempts)
        except AiUnavailable as exc:
            return {"available": False, "region": region,
                    "message": f"Regional suggestions could not be produced ({str(exc)[:160]})."}
    payload: dict = {"region": region, "concerns": concerns, "web_sources": sources, "grounded": grounded,
                     "suggestions": []}
    seen, items = set(), []
    for sug in (data.get("suggestions") or [])[:MAX_LOCAL]:
        key = f"{sug.get('brand') or ''} {sug.get('name') or ''}".strip().lower()
        if not key or key in seen or _numbers(sug.get("why") or ""):
            continue
        seen.add(key)
        item = _verify(s, product_id, res, sug, finder or _find)
        if item:
            item["idea_only"] = not grounded and not item["verified"]
            items.append(item)
    items.sort(key=lambda i: (not i["verified"], i["better_than_current"] is not True, -(i["overall"] or 0)))
    payload["suggestions"] = items[:MAX_LOCAL]
    if not grounded:
        payload["message"] = ("Web search was not available, so these are AI ideas without web sources. Ones marked "
                              "'AI idea' could not be found or scored here: check the pack before buying.") if items else (
            "Web search was not available and the AI had no suggestions.")
    elif not items:
        payload["message"] = "No suggestions with enough evidence were found for this region."
    return _out(_store(s, product_id, res.id, "local_alternatives", region, provider, model, payload), False,
                LOCAL_LABEL)
