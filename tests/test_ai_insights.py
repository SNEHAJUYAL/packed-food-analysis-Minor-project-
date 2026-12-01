"""AI explanation and regional suggestions. Every model call is faked; nothing leaves the machine."""
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import ai_insights
import api.main as api_main
from database import repository as repo
from database.ingest import ingest_records
from database.models import AiInsight, Base, ProductRow

NOODLES = {"code": "0000000000011", "product_name": "Test Masala Noodles", "brands": "Test Brand",
           "quantity": "70 g", "categories_tags": ["en:instant-noodles"],
           "ingredients_text": "Refined wheat flour (maida), palm oil, salt, flavour enhancer (INS 627)",
           "nutriments": {"energy_100g": 1800, "proteins_100g": 9, "fat_100g": 15, "saturated-fat_100g": 7,
                          "sugars_100g": 2, "salt_100g": 2.5}}
OATS = {"code": "0000000000022", "product_name": "Test Oats Noodles", "brands": "Hill Foods",
        "quantity": "70 g", "categories_tags": ["en:instant-noodles"],
        "ingredients_text": "Oats, whole wheat flour, salt",
        "nutriments": {"energy_100g": 1500, "proteins_100g": 12, "fat_100g": 5, "saturated-fat_100g": 1,
                       "sugars_100g": 1, "salt_100g": 1.0, "fiber_100g": 6}}


class FakeModels:
    def __init__(self, responses):
        self.responses, self.calls = list(responses), []

    def generate_content(self, **kw):
        self.calls.append(kw)
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def reply(parsed, sources=()):
    chunks = [SimpleNamespace(web=SimpleNamespace(uri=u, title=t)) for u, t in sources]
    return SimpleNamespace(parsed=parsed, candidates=[SimpleNamespace(grounding_metadata=SimpleNamespace(
        grounding_chunks=chunks))])


@pytest.fixture()
def factory(monkeypatch):
    import os
    for k in ("GEMINI_API_KEY", "GROQ_API_KEY", "GEMINI_ANALYSIS_MODEL", "GEMINI_MODEL", "OPENROUTER_API_KEY",
              "MISTRAL_API_KEY", "OPENROUTER_MODEL", "MISTRAL_MODEL"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(ai_insights, "_env", lambda name: os.environ.get(name) or None)  # never read the real .env
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    f = sessionmaker(bind=eng, expire_on_commit=False)
    with f() as s:
        ingest_records(s, [NOODLES, OATS])
        s.commit()
    return f


def pid(s, code):
    return s.scalar(select(ProductRow.id).where(ProductRow.barcode == code))


def test_explanation_drops_invented_numbers_keeps_score_and_caches(factory):
    good = ai_insights.Explanation(
        summary="This scores low because of salt. It has 99 g of protein. Palm oil is listed second.",
        ingredient_notes=[{"ingredient": "INS 627", "note": "A flavour enhancer used with MSG."},
                          {"ingredient": "Salt", "note": "Contains 50 g salt."}],
        caution_for=[{"group": "People with high blood pressure", "reason": "The salt light is red."}],
        tips=["Use half the tastemaker."])
    models = FakeModels([reply(good)])
    client = SimpleNamespace(models=models)
    with factory() as s:
        p = pid(s, NOODLES["code"])
        before = repo.latest_analysis(s, p)
        out = ai_insights.explain(s, p, client=client)
        assert out["available"] and out["provider"] == "gemini" and not out["cached"]
        assert "99" not in out["summary"] and "Palm oil" in out["summary"]
        assert [n["ingredient"] for n in out["ingredient_notes"]] == ["INS 627"]
        assert out["dropped_unsupported"] == 2
        assert models.calls[0]["config"].tools is None  # no web search for explanations
        assert repo.latest_analysis(s, p).overall_score == before.overall_score
        again = ai_insights.explain(s, p, client=client)
        assert again["cached"] and len(models.calls) == 1


def test_explanation_falls_back_from_pro_to_flash(factory, monkeypatch):
    monkeypatch.setenv("GEMINI_ANALYSIS_MODEL", "gemini-pro-test")
    models = FakeModels([RuntimeError("429 quota"), reply(ai_insights.Explanation(summary="Fine."))])
    with factory() as s:
        out = ai_insights.explain(s, pid(s, NOODLES["code"]), client=SimpleNamespace(models=models))
    assert [c["model"] for c in models.calls] == ["gemini-pro-test", ai_insights.DEFAULT_FLASH]
    assert out["model"] == ai_insights.DEFAULT_FLASH


def test_explanation_off_without_keys(factory):
    with factory() as s:
        out = ai_insights.explain(s, pid(s, NOODLES["code"]))
    assert out["available"] is False and "GEMINI_API_KEY" in out["message"]


def test_local_alternatives_scored_by_our_engine_and_unverified_marked(factory):
    sugg = ai_insights.Suggestions(suggestions=[
        {"name": "Oats Noodles", "brand": "Hill Foods", "why": "Made with oats and less salt."},
        {"name": "Mystery Noodles", "brand": "Nowhere", "why": "Baked, not fried."},
        {"name": "Cheap Noodles", "brand": "X", "why": "Only ₹10 a pack."},  # numbers: dropped
    ])
    models = FakeModels([reply(sugg, [("https://example.test/oats", "example.test")])])
    with factory() as s:
        p, oats = pid(s, NOODLES["code"]), pid(s, OATS["code"])

        def finder(s, q):
            return (oats, "stored", []) if "Hill" in q else (None, "not_found", [])

        out = ai_insights.local_alternatives(s, p, "west bengal", client=SimpleNamespace(models=models), finder=finder)
        assert out["region"] == "West Bengal" and out["web_sources"]
        first, second = out["suggestions"]
        assert first["verified"] and first["product_id"] == oats
        assert first["grade"] == repo.latest_analysis(s, oats).grade and first["better_than_current"] is True
        assert second["verified"] is False and second["grade"] is None
        assert "price" not in str(out["suggestions"]).lower()
        assert models.calls[0]["config"].tools[0].google_search is not None
        assert "West Bengal" in models.calls[0]["contents"]
        ai_insights.local_alternatives(s, p, "West Bengal", client=SimpleNamespace(models=models), finder=finder)
        assert len(models.calls) == 1 and s.scalar(select(func.count()).select_from(AiInsight)) == 1


def test_without_web_search_ideas_are_shown_but_marked(factory):
    sugg = ai_insights.Suggestions(suggestions=[
        {"name": "Oats Noodles", "brand": "Hill Foods", "why": "Less salt."},
        {"name": "Mystery Noodles", "brand": "Nowhere", "why": "Baked."}])
    models = FakeModels([RuntimeError("429 search quota"), RuntimeError("429"), reply(sugg)])
    with factory() as s:
        oats = pid(s, OATS["code"])
        out = ai_insights.local_alternatives(
            s, pid(s, NOODLES["code"]), "Delhi", client=SimpleNamespace(models=models),
            finder=lambda s, q: (oats, "stored", []) if "Hill" in q else (None, "not_found", []))
    assert out["grounded"] is False and out["web_sources"] == []
    first, second = out["suggestions"]
    assert first["product_id"] == oats and first["verified"] and not first["idea_only"]
    assert second["verified"] is False and second["idea_only"] is True and second["grade"] is None
    assert "Web search was not available" in out["message"]
    assert models.calls[-1]["config"].tools is None


def test_unknown_region_rejected_by_api(factory, monkeypatch):
    monkeypatch.setattr(api_main, "session_factory", lambda *a, **k: factory)
    monkeypatch.setattr(api_main, "RATE_LIMIT", 1000)
    c = TestClient(api_main.app)
    with factory() as s:
        p = pid(s, NOODLES["code"])
    assert c.get(f"/api/products/{p}/local-alternatives", params={"region": "Atlantis"}).status_code == 422
    r = c.get(f"/api/products/{p}/local-alternatives", params={"region": "Kerala"}).json()
    assert r["available"] is False
    assert "West Bengal" in c.get("/api/reference/regions").json()["regions"]
    assert c.get("/api/products/999999/ai-explanation").status_code == 404


def test_free_fallbacks_used_in_order_when_gemini_quota_is_gone(factory, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("GROQ_API_KEY", "q")
    monkeypatch.setenv("OPENROUTER_API_KEY", "o")
    calls = []

    class Http:
        def post(self, url, headers, json):
            calls.append((url, json["model"]))
            if "groq" in url:
                return SimpleNamespace(raise_for_status=lambda: (_ for _ in ()).throw(RuntimeError("429")))
            body = {"choices": [{"message": {"content": '{"summary": "Salt is high."}'}}]}
            return SimpleNamespace(raise_for_status=lambda: None, json=lambda: body)

    def gemini_down(*a, **k):
        raise RuntimeError("429 RESOURCE_EXHAUSTED")

    monkeypatch.setattr(ai_insights, "_gemini", gemini_down)
    assert ai_insights.status()["fallbacks"] == ["groq", "openrouter"]
    with factory() as s:
        out = ai_insights.explain(s, pid(s, NOODLES["code"]), http=Http())
    assert out["provider"] == "openrouter" and out["model"] == "openrouter/free" and out["summary"] == "Salt is high."
    assert [u for u, _ in calls] == [ai_insights.FALLBACKS[0][2], ai_insights.FALLBACKS[1][2]]
