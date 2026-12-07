"""Feature store: one set of feature definitions, served offline (training) and online (decisions).

Point-in-time correctness is the rule: a feature for a dispute decided at time t uses only events
known at t. The merchant's win rate counts outcomes *resolved* before t, not outcomes of disputes
that arrived before t (those may still be open). The leaky variant, kept for the ablation, joins
the merchant's win rate as of training time, so a training row can see its own outcome.

`OfflineStore` builds training frames with as-of joins (the same join is in sql/point_in_time.sql and
the tests check both agree). `OnlineStore` keeps the same aggregates up to date from events and
serves them in microseconds. `tests/test_features.py` checks online and offline agree.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field

import numpy as np

PRIOR_WINS, PRIOR_N = 2.0, 5.0  # Beta prior for a merchant with no resolved disputes yet
VOLUME_WINDOW_DAYS = 90.0


def feature_names(categories: list, schemes: list, verticals: list, customer_history: bool = True) -> list[str]:
    names = [f"cat={c}" for c in categories] + [f"scheme={s}" for s in schemes] + [f"vertical={v}" for v in verticals]
    names += ["log_amount", "three_ds", "delivery_proof", "refund_issued", "contacted"]
    if customer_history:
        names += ["prior_tx", "ce3_eligible"]
    names += ["merchant_win_rate", "merchant_resolved_log", "merchant_volume_90d_log"]
    return names


def merchant_win_rate_asof(merchant: np.ndarray, at: np.ndarray, res_merchant: np.ndarray, res_time: np.ndarray, res_won: np.ndarray, n_merchants: int):
    """Wins and resolved counts per merchant, as of each query time (resolutions strictly before it)."""
    wins = np.zeros(len(merchant))
    count = np.zeros(len(merchant))
    for m in range(n_merchants):
        q = np.flatnonzero(merchant == m)
        if not len(q):
            continue
        r = np.flatnonzero(res_merchant == m)
        if not len(r):
            continue
        order = np.argsort(res_time[r], kind="stable")
        times = res_time[r][order]
        cum = np.concatenate([[0], np.cumsum(res_won[r][order])])
        k = np.searchsorted(times, at[q], side="left")
        wins[q] = cum[k]
        count[q] = k
    return (wins + PRIOR_WINS) / (count + PRIOR_N), count


def merchant_volume_asof(merchant: np.ndarray, at: np.ndarray, all_merchant: np.ndarray, all_time: np.ndarray, n_merchants: int) -> np.ndarray:
    out = np.zeros(len(merchant))
    for m in range(n_merchants):
        q = np.flatnonzero(merchant == m)
        if not len(q):
            continue
        times = np.sort(all_time[all_merchant == m])
        out[q] = np.searchsorted(times, at[q], side="left") - np.searchsorted(times, at[q] - VOLUME_WINDOW_DAYS, side="left")
    return out


@dataclass
class OfflineStore:
    """Builds feature matrices for rows of a World, given the resolved-outcome log known so far."""

    world: object
    customer_history: bool = True
    evidence_docs: bool = False  # the leaky store also joins the evidence pack, as of the join time

    def names(self) -> list[str]:
        w = self.world
        return feature_names(w.categories, w.schemes, w.verticals, self.customer_history) + (["evidence_docs"] if self.evidence_docs else [])

    def matrix(self, rows: np.ndarray, at: np.ndarray, res_rows: np.ndarray, res_time: np.ndarray) -> np.ndarray:
        """Features for `rows`, each as of time `at[i]`, from outcomes in `res_rows` resolved at `res_time`."""
        w = self.world
        n_m = w.cfg["merchants"]
        cols = [
            np.eye(len(w.categories))[w.category[rows]],
            np.eye(len(w.schemes))[w.scheme[rows]],
            np.eye(len(w.verticals))[w.vertical[rows]],
            np.c_[np.log(w.amount[rows]), w.three_ds[rows], w.delivery_proof[rows], w.refund_issued[rows], w.contacted[rows]],
        ]
        if self.customer_history:
            cols.append(np.c_[np.minimum(w.prior_tx[rows], 20), w.ce3[rows]])
        rate, count = merchant_win_rate_asof(w.merchant[rows], at, w.merchant[res_rows], res_time, w.outcome[res_rows], n_m)
        vol = merchant_volume_asof(w.merchant[rows], at, w.merchant, w.t_days, n_m)
        cols.append(np.c_[rate, np.log1p(count), np.log1p(vol)])
        if self.evidence_docs:  # attached once the fight starts, i.e. after the decision
            cols.append(np.where(at > w.t_days[rows] + 1.0, w.evidence_docs[rows], 0)[:, None])
        return np.hstack(cols).astype(float)


@dataclass
class OnlineStore:
    """The same aggregates kept current from events, for the decision API."""

    wins: dict = field(default_factory=lambda: defaultdict(float))
    resolved: dict = field(default_factory=lambda: defaultdict(float))
    arrivals: dict = field(default_factory=lambda: defaultdict(deque))
    seen_events: set = field(default_factory=set)

    def on_dispute(self, event_id: str, merchant: str, t_days: float) -> bool:
        if event_id in self.seen_events:
            return False
        self.seen_events.add(event_id)
        q = self.arrivals[merchant]
        q.append(t_days)
        return True

    def on_resolution(self, event_id: str, merchant: str, won: bool) -> bool:
        if event_id in self.seen_events:
            return False
        self.seen_events.add(event_id)
        self.resolved[merchant] += 1
        self.wins[merchant] += float(won)
        return True

    def merchant_features(self, merchant: str, now_days: float) -> dict:
        q = self.arrivals[merchant]
        while q and q[0] <= now_days - VOLUME_WINDOW_DAYS:
            q.popleft()
        vol = sum(1 for t in q if t < now_days)
        n = self.resolved[merchant]
        return {
            "merchant_win_rate": (self.wins[merchant] + PRIOR_WINS) / (n + PRIOR_N),
            "merchant_resolved_log": float(np.log1p(n)),
            "merchant_volume_90d_log": float(np.log1p(vol)),
        }
