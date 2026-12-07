"""Dispute decision API.

POST /v1/disputes/decide   decide fight or accept for one dispute, with the reasons
POST /v1/events            ingest dispute and resolution events (idempotent) into the online store
GET  /v1/queue             this week's disputes to fight, highest expected value first, cut at capacity
GET  /metrics, /health

Run: uvicorn dde.service.app:create_app --factory --port 8080

Features come from the online store (merchant aggregates) and the request (dispute fields, customer
history). The model bundle is the champion on disk; `python -m dde.cli train` refreshes it.
"""

from __future__ import annotations

import os
import time
from collections import defaultdict
from datetime import UTC, datetime
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from ..features.store import OnlineStore
from .model_store import Bundle, load_or_train

EPOCH = datetime(2026, 1, 1, tzinfo=UTC)
EXPLAIN = {
    "three_ds": "3-D Secure authenticated",
    "delivery_proof": "proof of delivery on file",
    "refund_issued": "refund already issued",
    "contacted": "customer contacted",
    "ce3_eligible": "Visa CE 3.0 eligible history",
    "prior_tx": "customer's earlier undisputed payments",
    "merchant_win_rate": "merchant's past win rate",
}


class Dispute(BaseModel):
    dispute_id: str
    merchant_id: str
    merchant_vertical: str
    category: str
    scheme: str
    amount_minor: int = Field(gt=0, description="amount in minor units, e.g. cents")
    currency: Literal["EUR"] = "EUR"
    received_at: datetime
    three_ds: bool = False
    delivery_proof: bool = False
    refund_issued: bool = False
    customer_contacted: bool = False
    prior_undisputed_tx: int = Field(0, ge=0)
    ce3_eligible: bool = False


class Event(BaseModel):
    event_id: str
    type: Literal["dispute_received", "dispute_won", "dispute_lost"]
    merchant_id: str
    occurred_at: datetime


def days(ts: datetime) -> float:
    return (ts - EPOCH).total_seconds() / 86400.0


class Engine:
    def __init__(self, bundle: Bundle, capacity_per_week: int = 450):
        self.b = bundle
        self.online = OnlineStore()
        self.capacity = capacity_per_week
        self.queue: dict[str, dict] = {}
        self.counters: dict[str, float] = defaultdict(float)

    def vector(self, d: Dispute) -> np.ndarray:
        b = self.b
        for field, allowed in (("category", b.categories), ("scheme", b.schemes), ("merchant_vertical", b.verticals)):
            if getattr(d, field) not in allowed:
                raise HTTPException(422, f"unknown {field} '{getattr(d, field)}'; expected one of {allowed}")
        f = {f"cat={c}": float(d.category == c) for c in b.categories}
        f |= {f"scheme={s}": float(d.scheme == s) for s in b.schemes}
        f |= {f"vertical={v}": float(d.merchant_vertical == v) for v in b.verticals}
        f |= {
            "log_amount": float(np.log(d.amount_minor / 100)),
            "three_ds": float(d.three_ds),
            "delivery_proof": float(d.delivery_proof),
            "refund_issued": float(d.refund_issued),
            "contacted": float(d.customer_contacted),
            "prior_tx": float(min(d.prior_undisputed_tx, 20)),
            "ce3_eligible": float(d.ce3_eligible and d.scheme == "visa"),
        }
        f |= self.online.merchant_features(d.merchant_id, days(d.received_at))
        return np.array([f[n] for n in b.names])

    def decide(self, d: Dispute) -> dict:
        t0 = time.perf_counter()
        x = self.vector(d)
        p = float(self.b.model.predict(x[None, :])[0])
        amount = d.amount_minor / 100
        ev = p * amount - self.b.fight_cost_eur
        reasons = self.reasons(x, p)
        out = {
            "dispute_id": d.dispute_id,
            "decision": "fight" if ev > 0 else "accept",
            "p_win": round(p, 4),
            "expected_value_eur": round(ev, 2),
            "reasons": reasons,
            "model_version": self.b.version,
        }
        self.queue[d.dispute_id] = {**out, "received_at": d.received_at.isoformat()}
        self.counters[f"decisions_{out['decision']}"] += 1
        self.counters["decide_seconds_sum"] += time.perf_counter() - t0
        return out

    def reasons(self, x: np.ndarray, p: float, top: int = 3) -> list[dict]:
        """What moved p(win): each evidence flag switched off (or the merchant rate set to the prior)."""
        rows, labels = [], []
        for name, label in EXPLAIN.items():
            if name not in self.b.names:
                continue
            i = self.b.names.index(name)
            alt = x.copy()
            alt[i] = 0.4 if name == "merchant_win_rate" else 0.0
            if alt[i] == x[i]:
                continue
            rows.append(alt)
            labels.append(label)
        if not rows:
            return []
        p_alt = self.b.model.predict(np.array(rows))
        effects = sorted(zip(labels, p - p_alt, strict=True), key=lambda e: -abs(e[1]))[:top]
        return [{"factor": lbl, "effect_on_p_win": round(float(e), 4)} for lbl, e in effects if abs(e) > 0.005]

    def ops_queue(self) -> list[dict]:
        fights = sorted((q for q in self.queue.values() if q["decision"] == "fight"), key=lambda q: -q["expected_value_eur"])
        return fights[: self.capacity]


def create_app(engine: Engine | None = None) -> FastAPI:
    engine = engine or Engine(load_or_train(), int(os.environ.get("DDE_CAPACITY_PER_WEEK", "450")))
    app = FastAPI(title="dispute-decision-engine", version="0.1.0")
    app.state.engine = engine

    @app.get("/health")
    def health():
        return {"status": "ok", "model_version": engine.b.version}

    @app.post("/v1/disputes/decide")
    def decide(d: Dispute):
        return engine.decide(d)

    @app.post("/v1/events")
    def event(e: Event):
        t = days(e.occurred_at)
        if e.type == "dispute_received":
            fresh = engine.online.on_dispute(e.event_id, e.merchant_id, t)
        else:
            fresh = engine.online.on_resolution(e.event_id, e.merchant_id, e.type == "dispute_won")
        engine.counters["events_applied" if fresh else "events_duplicate"] += 1
        return {"applied": fresh}

    @app.get("/v1/queue")
    def queue():
        return {"capacity": engine.capacity, "items": engine.ops_queue()}

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics():
        lines = []
        for k, v in sorted(engine.counters.items()):
            if k.startswith("decisions_"):
                lines.append(f'dde_decisions_total{{decision="{k[10:]}"}} {v:g}')
        lines.append(f"dde_events_applied_total {engine.counters['events_applied']:g}")
        lines.append(f"dde_events_duplicate_total {engine.counters['events_duplicate']:g}")
        lines.append(f"dde_decide_seconds_sum {engine.counters['decide_seconds_sum']:.6f}")
        return "\n".join(lines) + "\n"

    return app
