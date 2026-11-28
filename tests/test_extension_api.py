"""Browser-extension intake. All records are made up for the test; nothing is fetched."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import api.main as api_main
import catalog
import extension_intake
from database.ingest import ingest_records
from database.models import Base, PriceObservation, ProductRow

OFF_RECORD = {"code": "0000000000001", "product_name": "Test Masala Noodles", "brands": "Test Brand",
              "quantity": "70 g", "categories_tags": ["en:instant-noodles"],
              "nutriments": {"energy_100g": 1800, "proteins_100g": 9, "fat_100g": 15, "salt_100g": 2.5}}


@pytest.fixture()
def client():
    eng = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(eng)
    factory = sessionmaker(bind=eng, expire_on_commit=False)
    with factory() as s:
        ingest_records(s, [OFF_RECORD])
        s.commit()

    def no_network(s, code, client=None):
        raise catalog.CatalogError(404, "not_found", f"Open Food Facts has no product with barcode {code}.")

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(api_main, "session_factory", lambda *a, **k: factory)
        mp.setattr(api_main, "RATE_LIMIT", 1000)
        mp.setattr(catalog, "import_off", no_network)
        c = TestClient(api_main.app)
        c.factory = factory
        yield c


def body(**kw):
    fields = {"name": "Crunchy Oat Biscuits", "brand": "Sample Mills", "pack_size_text": "200 g",
              "price_inr": 50, "category": "biscuits_cookies", "nutrition_basis": "per_100g",
              "nutrition": {"energy": "480", "total_sugars": "22", "total_fat": "20", "saturated_fat": "9",
                            "protein": "7", "sodium": "0.4"}}
    fields.update(kw.pop("fields", {}))
    base = {"page_url": "https://www.blinkit.com/prn/crunchy-oat/prid/1?utm_source=x",
            "capture_mode": "user_entry", "fields": fields, "user_confirmed": True,
            "observed_at": datetime.now(timezone.utc).isoformat(), "place": "560001",
            "extension_version": "0.1.0", "policy_version": "2026-11-21"}
    return base | kw


def test_site_policy_marks_retailers_user_entry_and_open_data_auto_fill(client):
    pol = client.get("/api/extension/site-policy").json()
    modes = {s["host"]: s["mode"] for s in pol["sites"]}
    for host in ("blinkit.com", "zeptonow.com", "swiggy.com", "bigbasket.com"):
        assert modes[host] == "user_entry"
    assert modes["openfoodfacts.org"] == "auto_fill"
    assert pol["default_mode"] == "user_entry"
    assert extension_intake.policy_for("in.openfoodfacts.org")["mode"] == "auto_fill"
    assert extension_intake.policy_for("unknown-shop.example")["mode"] == "user_entry"


def test_new_product_records_price_with_source_and_time(client):
    r = client.post("/api/extension/observations", json=body())
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["created"] is True and d["attached_to_match"] is False
    prov = d["provenance"]
    assert prov["source_url"] == "https://www.blinkit.com/prn/crunchy-oat/prid/1"  # tracking removed
    assert prov["source"] == "Blinkit (560001), captured by browser extension"
    assert prov["observed_at"] and prov["recorded_at"] and prov["site_mode"] == "user_entry"
    assert d["unit_price"]["price_per_100"] == 25.0
    assert d["prices"]["observations"] == 1
    with client.factory() as s:
        obs = s.scalars(select(PriceObservation).where(PriceObservation.product_id == d["product_id"])).all()
        assert len(obs) == 1  # only the observation with provenance, no duplicate from the product record
        assert obs[0].source == "Blinkit (560001), captured by browser extension"
        assert obs[0].source_url == prov["source_url"] and obs[0].price_per_100g_or_ml == 25.0
        row = s.get(ProductRow, d["product_id"])
        assert row.sources[-1].extraction_method == "browser-extension"
    summary = client.get(f"/api/products/{d['product_id']}/prices").json()
    assert summary["observations"][0]["evidence"] == "hand"
    assert "browser extension" in summary["observations"][0]["evidence_text"]


def test_same_product_on_another_shop_attaches_price_to_the_match(client):
    first = client.post("/api/extension/observations", json=body()).json()
    second = client.post("/api/extension/observations", json=body(
        page_url="https://www.zeptonow.com/pn/crunchy-oat/pvid/9", fields={"price_inr": 46})).json()
    assert second["match"]["classification"] == "probable" and second["match"]["confidence"] == "high"
    assert second["attached_to_match"] is True and second["product_id"] == first["product_id"]
    assert second["prices"]["observations"] == 2 and second["prices"]["cheapest"] == "Zepto"


def test_barcode_gives_exact_match_with_stored_record(client):
    r = client.post("/api/extension/observations", json=body(fields={
        "name": "Masala Noodles", "brand": "Test Brand", "pack_size_text": "70 g", "price_inr": 14,
        "category": "instant_noodles", "barcode": "0000000000001", "nutrition": {}, "nutrition_basis": None}))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["match"]["classification"] == "exact" and d["attached_to_match"] is True and d["created"] is False


def test_different_pack_size_is_not_merged(client):
    first = client.post("/api/extension/observations", json=body()).json()
    other = client.post("/api/extension/observations", json=body(
        page_url="https://www.zeptonow.com/pn/crunchy-oat-big/pvid/10",
        fields={"pack_size_text": "500 g", "price_inr": 110})).json()
    assert other["match"]["classification"] == "different_variant"
    assert other["created"] is True and other["product_id"] != first["product_id"]


def test_extra_keys_such_as_cookies_are_rejected(client):
    r = client.post("/api/extension/observations", json=body(cookies="session=abc"))
    assert r.status_code == 422
    r = client.post("/api/extension/observations", json=body(fields={"auth_token": "x"}))
    assert r.status_code == 422


def test_page_reading_refused_on_user_entry_sites(client):
    r = client.post("/api/extension/observations", json=body(capture_mode="auto_fill"))
    assert r.status_code == 409 and r.json()["detail"]["code"] == "policy_mismatch"
    r = client.post("/api/extension/observations", json=body(field_origin={"price_inr": "page"}))
    assert r.status_code == 409


def test_auto_fill_allowed_on_open_food_facts(client):
    r = client.post("/api/extension/observations", json=body(
        page_url="https://world.openfoodfacts.org/product/123/crunchy", capture_mode="auto_fill",
        field_origin={"name": "page"}, fields={"price_inr": None}))
    assert r.status_code == 200, r.text
    assert r.json()["provenance"]["site_mode"] == "auto_fill"


def test_blocked_site_is_refused(client, monkeypatch):
    pol = extension_intake.site_policy()
    blocked = {**pol, "sites": pol["sites"] + [{"host": "blocked.example", "mode": "blocked", "retailer": None,
                                                 "reason": "Test site that forbids extensions.",
                                                 "terms_url": None}]}
    monkeypatch.setattr(extension_intake, "site_policy", lambda: blocked)
    r = client.post("/api/extension/observations", json=body(page_url="https://blocked.example/p/1"))
    assert r.status_code == 403 and r.json()["detail"]["code"] == "site_not_permitted"


def test_needs_confirmation_and_valid_time(client):
    assert client.post("/api/extension/observations", json=body(user_confirmed=False)).status_code == 422
    future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    r = client.post("/api/extension/observations", json=body(observed_at=future))
    assert r.status_code == 422
    r = client.post("/api/extension/observations", json=body(fields={"pack_size_text": None}))
    assert r.status_code == 422  # a price without its pack size cannot be compared per 100 g
