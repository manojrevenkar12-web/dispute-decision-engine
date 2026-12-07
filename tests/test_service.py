from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from fastapi.testclient import TestClient

from dde.service.app import Engine, create_app
from dde.service.model_store import history_frame, promote, train_from_history
from dde.world.sim import make_world


@pytest.fixture(scope="module")
def bundle():
    return train_from_history(seed=3, until_week=40, version="test")


@pytest.fixture()
def client(bundle):
    return TestClient(create_app(Engine(bundle, capacity_per_week=2)))


def dispute(i, **kw):
    base = {
        "dispute_id": f"dsp_{i}",
        "merchant_id": "m_42",
        "merchant_vertical": "travel",
        "category": "product_service_not_received",
        "scheme": "visa",
        "amount_minor": 42000,
        "received_at": "2026-11-02T10:00:00Z",
        "delivery_proof": True,
    }
    return base | kw


def test_decides_with_reasons(client):
    r = client.post("/v1/disputes/decide", json=dispute(1))
    assert r.status_code == 200
    j = r.json()
    assert j["decision"] == "fight" and 0 < j["p_win"] < 1
    assert j["expected_value_eur"] == pytest.approx(j["p_win"] * 420 - 12, abs=0.02)
    assert any(x["factor"] == "proof of delivery on file" and x["effect_on_p_win"] > 0 for x in j["reasons"])


def test_small_hopeless_dispute_is_accepted(client):
    r = client.post("/v1/disputes/decide", json=dispute(2, category="fraudulent", merchant_vertical="gaming", amount_minor=900, delivery_proof=False))
    assert r.json()["decision"] == "accept"


def test_value_beats_probability(client):
    """A 30% chance at €420 is worth fighting; a 90% chance at €8 is not."""
    big = client.post("/v1/disputes/decide", json=dispute(3, category="not_as_described", delivery_proof=False)).json()
    small = client.post(
        "/v1/disputes/decide", json=dispute(4, category="credit_not_issued", refund_issued=True, merchant_vertical="gaming", amount_minor=800)
    ).json()
    assert big["p_win"] < small["p_win"]
    assert big["expected_value_eur"] > small["expected_value_eur"]


def test_validation_errors(client):
    assert client.post("/v1/disputes/decide", json=dispute(5, category="made_up")).status_code == 422
    assert client.post("/v1/disputes/decide", json=dispute(6, amount_minor=0)).status_code == 422
    assert client.post("/v1/disputes/decide", json=dispute(7, currency="USD")).status_code == 422


def test_events_update_merchant_features_and_are_idempotent(client):
    before = client.post("/v1/disputes/decide", json=dispute(8)).json()["p_win"]
    t0 = datetime(2026, 9, 1, tzinfo=UTC)
    for k in range(40):
        e = {"event_id": f"evt_{k}", "type": "dispute_lost", "merchant_id": "m_42", "occurred_at": (t0 + timedelta(days=k)).isoformat()}
        assert client.post("/v1/events", json=e).json()["applied"] is True
    assert client.post("/v1/events", json=e).json()["applied"] is False
    after = client.post("/v1/disputes/decide", json=dispute(9)).json()["p_win"]
    feats = client.app.state.engine.online.merchant_features("m_42", 400.0)
    assert feats["merchant_win_rate"] == pytest.approx(2 / 45)
    assert after <= before  # a merchant that has lost 40 in a row is no likelier to win the next one
    m = client.get("/metrics").text
    assert "dde_events_applied_total 40" in m and "dde_events_duplicate_total 1" in m


def test_queue_is_value_ordered_and_capped(client):
    for i, amt in enumerate([5000, 90000, 30000]):
        client.post("/v1/disputes/decide", json=dispute(100 + i, amount_minor=amt))
    q = client.get("/v1/queue").json()
    assert q["capacity"] == 2 and len(q["items"]) == 2
    assert q["items"][0]["expected_value_eur"] >= q["items"][1]["expected_value_eur"]


def test_challenger_gate_uses_money_not_auc(bundle):
    w = make_world(3)
    X, y, t, amount, _ = history_frame(w, 66)
    recent = t >= 40 * 7.0
    weak = train_from_history(seed=3, until_week=30, version="weak")
    ok, report = promote(bundle, weak, X[recent], y[recent], amount[recent], min_gain=0.0)
    assert set(report) == {"champion_eur", "challenger_eur", "gain_eur", "promoted"}
    assert ok == (report["challenger_eur"] > report["champion_eur"])
    assert np.isfinite(report["gain_eur"])
