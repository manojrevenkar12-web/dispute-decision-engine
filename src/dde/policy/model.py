"""Win-probability model and the decision policy.

The model is gradient-boosted trees on the feature store's columns. The platform trains only on
*matured* disputes (old enough that wins and losses have both had time to resolve), weights each
row by the inverse of the probability that it was fought (so explored disputes stand for the many
like them that were not), and calibrates on a later slice of time with isotonic regression.

The decision is economic: fight when p(win) x amount exceeds the cost of fighting. When the ops
team cannot fight everything worth fighting this week, the highest expected value goes first.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.metrics import roc_auc_score


@dataclass
class WinModel:
    clf: HistGradientBoostingClassifier
    calib: IsotonicRegression | None
    offline_auc: float | None
    n_train: int

    def predict(self, X: np.ndarray) -> np.ndarray:
        p = self.clf.predict_proba(X)[:, 1]
        return self.calib.predict(p) if self.calib is not None else p


def train(X: np.ndarray, y: np.ndarray, t: np.ndarray, weight: np.ndarray, calibrate: bool, seed: int) -> WinModel | None:
    """Fit on the earlier 80% of rows by time; report AUC (and calibrate) on the latest 20%."""
    if len(y) < 200 or y.min() == y.max():
        return None
    order = np.argsort(t, kind="stable")
    cut = int(len(order) * 0.8)
    fit, val = order[:cut], order[cut:]
    clf = HistGradientBoostingClassifier(max_iter=120, learning_rate=0.08, max_leaf_nodes=15, l2_regularization=1.0, random_state=seed)
    clf.fit(X[fit], y[fit], sample_weight=weight[fit])
    p_val = clf.predict_proba(X[val])[:, 1]
    auc = float(roc_auc_score(y[val], p_val, sample_weight=weight[val])) if 0 < y[val].mean() < 1 else None
    calib = None
    if calibrate and len(val) >= 100:
        calib = IsotonicRegression(out_of_bounds="clip", y_min=0.001, y_max=0.999).fit(p_val, y[val], sample_weight=weight[val])
        clf.fit(X[order], y[order], sample_weight=weight[order])  # refit on everything, keep the mapping
    return WinModel(clf, calib, auc, int(len(y)))


def choose(candidates: np.ndarray, value: np.ndarray, arrival: np.ndarray, capacity: int, rank: str) -> np.ndarray:
    """Which candidates the ops team fights this week: highest value first, or first come first served."""
    if len(candidates) <= capacity:
        return candidates
    key = -value[candidates] if rank == "value" else arrival[candidates]
    return candidates[np.argsort(key, kind="stable")[:capacity]]
