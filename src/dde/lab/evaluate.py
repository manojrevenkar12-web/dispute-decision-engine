"""Scores a run against the truth of the world. Designs never import this."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import roc_auc_score

from ..monitor.drift import monitor
from ..policy.model import choose
from .simulate import Run


def oracle_fought(w, capacity: int) -> np.ndarray:
    """What a decision-maker who knew each dispute's true win probability would fight."""
    fought = np.zeros(w.n, dtype=bool)
    value = w.p_win * w.amount - w.cfg["costs"]["fight_eur"]
    for week in range(w.cfg["weeks"]):
        rows = np.flatnonzero(w.week == week)
        cand = rows[value[rows] > 0]
        fought[choose(cand, value, w.t_days, capacity, "value")] = True
    return fought


def ece(p: np.ndarray, y: np.ndarray, bins: int = 10) -> float:
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    return float(sum(abs(p[idx == b].mean() - y[idx == b].mean()) * np.mean(idx == b) for b in range(bins) if np.any(idx == b)))


def score(w, r: Run, oracle: np.ndarray) -> dict:
    cfg = w.cfg
    cost = cfg["costs"]["fight_eur"]
    ev = w.week >= cfg["history_weeks"]
    n = int(ev.sum())
    per1k = 1000.0 / n

    def net(f):
        return float(np.sum((w.outcome[f & ev] * w.amount[f & ev]) - cost))

    m = {
        "disputes": n,
        "net_eur_per_1k": net(r.fought) * per1k,
        "recovered_eur_per_1k": float(np.sum(w.outcome[r.fought & ev] * w.amount[r.fought & ev])) * per1k,
        "fight_rate": float(r.fought[ev].mean()),
        "win_rate_fought": float(w.outcome[r.fought & ev].mean()) if (r.fought & ev).any() else None,
        "missed_per_1k": float(r.wanted[ev].sum()) * per1k,
        "ops_hours_per_1k": float(r.fought[ev].sum()) * cfg["costs"]["minutes_per_fight"] / 60 * per1k,
        "regret_eur_per_1k": (net(oracle) - net(r.fought)) * per1k,
        "share_of_oracle": net(r.fought) / net(oracle) if net(oracle) else None,
        "explored_share": float(r.explored[ev].mean()),
    }
    winnable = ev & (w.p_win * w.amount - cost > 0)
    m["winnable_left_unfought"] = float(np.mean(~r.fought[winnable])) if winnable.any() else None
    has_p = ev & ~np.isnan(r.p_hat)
    if has_p.sum() > 100:
        p, y = r.p_hat[has_p], w.outcome[has_p]
        m["live_auc"] = float(roc_auc_score(y, p))
        m["live_ece"] = ece(p, y)
        aucs = [a for a in r.offline_auc if a is not None]
        m["offline_auc"] = float(np.mean(aucs)) if aucs else None
        m["offline_minus_live_auc"] = m["offline_auc"] - m["live_auc"] if aucs else None
        fraud = has_p & np.isin(np.array(w.categories)[w.category], ("fraudulent", "unrecognized")) & (w.ce3 == 1)
        m["ce3_fraud_pred_minus_true"] = float(r.p_hat[fraud].mean() - w.p_win[fraud].mean()) if fraud.any() else None
        m.update(monitor(w, r.fought, r.p_hat, r.resolve_time, cfg["history_weeks"]))
    else:
        for k in (
            "live_auc",
            "live_ece",
            "offline_auc",
            "offline_minus_live_auc",
            "ce3_fraud_pred_minus_true",
            "early_detect_weeks",
            "early_false_alarms",
            "matured_detect_weeks",
            "matured_false_alarms",
        ):
            m[k] = None
    return m
