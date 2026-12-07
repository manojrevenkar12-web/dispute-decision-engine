"""Run one design over one world, week by week, the way it would run in production.

The first `history_weeks` are the acquirer's past: every design inherits the same history, fought by
the same static reason-code rules. From then on each design decides each week's disputes with what
it could know at that moment: outcomes resolved so far, features as of the decision, a model
retrained every few weeks. The ops team can fight `capacity_share` of a normal week's disputes.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..features.store import OfflineStore
from ..policy.model import WinModel, choose, train
from ..world.sim import World

RULE_CATEGORIES = ("product_service_not_received", "canceled_recurring", "credit_not_issued", "duplicate")


@dataclass
class DesignConfig:
    name: str
    policy: str = "model"  # fight_all | rules | model
    rank: str = "value"  # value | fifo : who goes first when the ops team is full
    decision: str = "ev"  # ev: p x amount > cost | threshold: p > 0.5
    features: str = "pit"  # pit (point in time) | leaky (as of training time)
    customer_history: bool = True  # prior transactions and Visa CE 3.0 eligibility
    labels: str = "matured"  # matured | all_resolved
    maturity_days: float = 90.0
    explore: float = 0.0  # share of the ops week spent fighting disputes the model would accept
    ips: bool = True  # weight training rows by 1 / probability of having been fought (matters with exploration)
    calibrate: bool = True
    retrain_every_weeks: int = 8
    notes: str = ""


@dataclass
class Run:
    fought: np.ndarray
    wanted: np.ndarray  # chosen to fight but over capacity
    explored: np.ndarray
    p_hat: np.ndarray
    resolve_time: np.ndarray
    offline_auc: list
    n_train: list


def run(w: World, d: DesignConfig, seed: int) -> Run:
    cfg = w.cfg
    rng = np.random.default_rng([seed, 23])
    costs = cfg["costs"]
    capacity = int(round(costs["capacity_share"] * cfg["disputes_per_week"]))
    cats = np.array(w.categories)
    rule_mask = np.isin(cats[w.category], RULE_CATEGORIES)
    store = OfflineStore(w, customer_history=d.customer_history, evidence_docs=d.features == "leaky")

    n = w.n
    fought = np.zeros(n, dtype=bool)
    wanted = np.zeros(n, dtype=bool)
    explored = np.zeros(n, dtype=bool)
    prop = np.ones(n)
    p_hat = np.full(n, np.nan)
    resolve_time = np.full(n, np.inf)
    model: WinModel | None = None
    aucs, ns = [], []

    week_rows = np.split(np.arange(n), np.searchsorted(w.week, np.arange(1, cfg["weeks"])))
    for week, rows in enumerate(week_rows):
        if not len(rows):
            continue
        now = week * 7.0
        if week < cfg["history_weeks"] or d.policy == "rules":
            cand = rows[rule_mask[rows]]
            chosen = choose(cand, np.zeros(n), w.t_days, capacity, "fifo")
        elif d.policy == "fight_all":
            cand = rows
            chosen = choose(cand, np.zeros(n), w.t_days, capacity, "fifo")
        else:
            if model is None or (week - cfg["history_weeks"]) % d.retrain_every_weeks == 0:
                model = _retrain(w, d, store, fought, prop, resolve_time, now, seed + week) or model
                if model is not None:
                    aucs.append(model.offline_auc)
                    ns.append(model.n_train)
            done = np.flatnonzero(fought & (resolve_time < now + 7))
            X = store.matrix(rows, w.t_days[rows], done, resolve_time[done])
            p = model.predict(X) if model is not None else np.full(len(rows), 0.5)
            p_hat[rows] = p
            value = np.zeros(n)
            value[rows] = p * w.amount[rows] - costs["fight_eur"]
            ok = value[rows] > 0 if d.decision == "ev" else p > 0.5
            cand = rows[ok]
            others = rows[~ok]
            n_exp = min(int(round(d.explore * capacity)), len(others))
            exp = rng.choice(others, n_exp, replace=False) if n_exp else np.array([], dtype=int)
            if n_exp:
                explored[exp] = True
                prop[exp] = n_exp / len(others)
            chosen = np.concatenate([choose(cand, value, w.t_days, capacity - n_exp, d.rank), exp]).astype(int)
        wanted[np.setdiff1d(cand, chosen)] = True
        fought[chosen] = True
        resolve_time[chosen] = w.t_days[chosen] + w.delay_days[chosen]
    return Run(fought, wanted, explored, p_hat, resolve_time, aucs, ns)


def _retrain(w: World, d: DesignConfig, store: OfflineStore, fought, prop, resolve_time, now: float, seed: int) -> WinModel | None:
    known = fought & (w.t_days < now) & (resolve_time < now)
    if d.labels == "matured":
        known &= w.t_days < now - d.maturity_days
    rows = np.flatnonzero(known)
    if not len(rows):
        return None
    done = np.flatnonzero(fought & (resolve_time < now))
    if d.features == "pit":
        X = store.matrix(rows, w.t_days[rows], done, resolve_time[done])
    else:  # as of now: the join a nightly batch job does if it is not told otherwise
        X = store.matrix(rows, np.full(len(rows), now), done, resolve_time[done])
    weight = np.minimum(1.0 / prop[rows], 30.0) if d.ips else np.ones(len(rows))
    return train(X, w.outcome[rows], w.t_days[rows], weight, d.calibrate, seed)
