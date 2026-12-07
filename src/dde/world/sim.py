"""A simulated dispute book for one acquirer: 78 weeks of chargebacks across 36 merchants.

Every dispute has a true probability of being won if fought, a pre-drawn outcome (common random
numbers: the same dispute wins or loses whichever design fights it), and a resolution delay that
depends on the outcome: issuers settle wins faster than losses. Only fought disputes ever reveal
their outcome, and only after that delay. Designs see the observable fields; truth fields are for
the lab's evaluation.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
FRAUD_CATS = ("fraudulent", "unrecognized")


def load_config(name: str = "world.json") -> dict:
    return json.loads((ROOT / "configs" / name).read_text())


@dataclass
class World:
    seed: int
    cfg: dict
    # observable
    t_days: np.ndarray  # arrival time in days since the book starts
    week: np.ndarray
    merchant: np.ndarray
    vertical: np.ndarray  # index into verticals
    category: np.ndarray  # index into categories
    scheme: np.ndarray  # index into schemes
    amount: np.ndarray
    three_ds: np.ndarray
    delivery_proof: np.ndarray
    refund_issued: np.ndarray
    contacted: np.ndarray
    prior_tx: np.ndarray  # customer's prior undisputed transactions with this merchant
    ce3: np.ndarray  # Visa Compelling Evidence 3.0 eligible (needs customer history)
    # truth
    evidence_docs: np.ndarray  # attached after the fight starts; never known at decision time
    p_win: np.ndarray
    outcome: np.ndarray  # would win if fought
    delay_days: np.ndarray  # days from arrival to resolution, if fought
    merchant_vertical: np.ndarray
    verticals: list
    categories: list
    schemes: list

    @property
    def n(self) -> int:
        return len(self.t_days)


def make_world(seed: int, cfg: dict | None = None) -> World:
    cfg = cfg or load_config()
    rng = np.random.default_rng([seed, 11])
    V, C, S = list(cfg["verticals"]), list(cfg["categories"]), list(cfg["schemes"])
    eff, rates = cfg["effects"], cfg["rates"]

    n_m = cfg["merchants"]
    vshare = np.array([cfg["verticals"][v]["share"] for v in V])
    # every vertical has at least two merchants; the rest follow the vertical mix
    m_vert = np.concatenate([np.repeat(np.arange(len(V)), 2), rng.choice(len(V), n_m - 2 * len(V), p=vshare / vshare.sum())])
    m_weight = rng.pareto(1.5, n_m) + 0.3
    m_effect = rng.normal(0, eff["merchant_sd"], n_m)

    scale = rng.uniform(0.9, 1.1)
    per_week = rng.poisson(cfg["disputes_per_week"] * scale, cfg["weeks"])
    week = np.repeat(np.arange(cfg["weeks"]), per_week)
    n = len(week)
    t = week * 7 + rng.uniform(0, 7, n)
    order = np.argsort(t, kind="stable")
    t, week = t[order], week[order]

    merchant = rng.choice(n_m, n, p=m_weight / m_weight.sum())
    vert = m_vert[merchant]
    cshare = np.array([cfg["categories"][c]["share"] for c in C])
    cat = rng.choice(len(C), n, p=cshare / cshare.sum())
    sshare = np.array([cfg["schemes"][s]["share"] for s in S])
    sch = rng.choice(len(S), n, p=sshare / sshare.sum())
    vparams = [cfg["verticals"][v] for v in V]
    amt_mean = np.array([p["amount_eur"] for p in vparams])[vert]
    amount = np.round(np.exp(rng.normal(np.log(amt_mean) - 0.5 * 0.8**2, 0.8)), 2)
    amount = np.maximum(amount, 1.0)

    is_fraud = np.isin(np.array(C)[cat], FRAUD_CATS)
    is_nr = np.array(C)[cat] == "product_service_not_received"
    is_cd = np.isin(np.array(C)[cat], ("credit_not_issued", "duplicate"))
    is_visa = np.array(S)[sch] == "visa"

    three_ds = (rng.random(n) < rates["three_ds"]).astype(int)
    proof_rate = np.array([p["delivery_proof"] for p in vparams])[vert]
    delivery_proof = (rng.random(n) < proof_rate).astype(int)
    refund = ((rng.random(n) < rates["refund_issued_given_credit_or_duplicate"]) & is_cd).astype(int)
    contacted = (rng.random(n) < rates["customer_contacted"]).astype(int)
    friendly = np.array([p["friendly"] for p in vparams])[vert]
    prior_tx = np.where(is_fraud, rng.poisson(friendly * 6), rng.poisson(2.0, n))
    ce3 = ((prior_tx >= 2) & is_visa & (rng.random(n) < rates["ce3_eligible_given_history"])).astype(int)

    logit = np.array([cfg["categories"][c]["base"] for c in C])[cat]
    hidden = rng.normal(0, eff["hidden_evidence_sd"], n)
    logit = logit + m_effect[merchant] + hidden
    logit += eff["three_ds_fraud"] * three_ds * is_fraud
    logit += eff["delivery_proof_not_received"] * delivery_proof * is_nr
    logit += eff["ce3_visa_fraud"] * ce3 * is_fraud
    logit += eff["refund_issued_credit_or_duplicate"] * refund
    logit += eff["customer_contacted"] * contacted
    logit += eff["friendly_prior_tx"] * np.minimum(prior_tx, 8) * is_fraud
    logit += eff["log_amount"] * np.log(amount)
    d = cfg["drift"]
    drifted = (week >= d["week"]) & (cat == C.index(d["category"]))
    logit += d["logit_shift"] * drifted
    p = 1 / (1 + np.exp(-logit))
    outcome = (rng.random(n) < p).astype(int)

    sp = [cfg["schemes"][s] for s in S]
    mean_delay = np.where(outcome == 1, np.array([x["delay_win_days"] for x in sp])[sch], np.array([x["delay_loss_days"] for x in sp])[sch])
    delay = rng.gamma(8.0, mean_delay / 8.0)

    # Documents attached to the evidence pack. They exist only once a dispute is fought, after the
    # decision, and track the evidence quality that drives the outcome: a feature that is not there
    # when the decision is made.
    evidence_docs = 1 + rng.poisson(np.exp(0.4 + 0.8 * hidden / eff["hidden_evidence_sd"]))

    return World(
        seed=seed,
        cfg=cfg,
        t_days=t,
        week=week,
        merchant=merchant,
        vertical=vert,
        category=cat,
        scheme=sch,
        amount=amount,
        three_ds=three_ds,
        delivery_proof=delivery_proof,
        refund_issued=refund,
        contacted=contacted,
        prior_tx=prior_tx,
        ce3=ce3,
        evidence_docs=evidence_docs,
        p_win=p,
        outcome=outcome,
        delay_days=delay,
        merchant_vertical=m_vert,
        verticals=V,
        categories=C,
        schemes=S,
    )
