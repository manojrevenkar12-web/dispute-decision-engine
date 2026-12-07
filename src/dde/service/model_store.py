"""Champion model on disk, a challenger gate, and training from the dispute history.

`train_from_history` builds the training frame the way the platform design does (matured labels,
point-in-time features) and fits the calibrated win model. `promote` replaces the champion only if
the challenger earns more on the latest matured disputes it did not train on: money, not AUC.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np

from ..features.store import OfflineStore
from ..lab.simulate import RULE_CATEGORIES
from ..policy.model import WinModel, train
from ..world.sim import ROOT, World, make_world

DEFAULT_PATH = ROOT / "models" / "champion.joblib"


@dataclass
class Bundle:
    model: WinModel
    names: list[str]
    categories: list[str]
    schemes: list[str]
    verticals: list[str]
    fight_cost_eur: float
    trained_on: int
    version: str


def history_frame(w: World, until_week: int, maturity_days: float = 90.0):
    """Disputes fought by the reason-code rules before `until_week`, matured, with point-in-time features."""
    cats = np.array(w.categories)
    fought = np.isin(cats[w.category], RULE_CATEGORIES) & (w.week < until_week)
    now = until_week * 7.0
    rows = np.flatnonzero(fought & (w.t_days < now - maturity_days))
    res = np.flatnonzero(fought)
    res_time = w.t_days[res] + w.delay_days[res]
    keep = res_time < now
    store = OfflineStore(w)
    X = store.matrix(rows, w.t_days[rows], res[keep], res_time[keep])
    return X, w.outcome[rows], w.t_days[rows], w.amount[rows], store.names()


def train_from_history(seed: int = 1, until_week: int = 52, version: str = "sim-1") -> Bundle:
    w = make_world(seed)
    X, y, t, _, names = history_frame(w, until_week)
    model = train(X, y, t, np.ones(len(y)), calibrate=True, seed=seed)
    return Bundle(model, names, w.categories, w.schemes, w.verticals, w.cfg["costs"]["fight_eur"], int(len(y)), version)


def save(b: Bundle, path: Path = DEFAULT_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(b, path)
    return path


def load_or_train(path: Path = DEFAULT_PATH) -> Bundle:
    if not path.exists():
        save(train_from_history(), path)
    return joblib.load(path)


def net_value(model: WinModel, X: np.ndarray, y: np.ndarray, amount: np.ndarray, cost: float) -> float:
    """Money a model would have made on these disputes: fight when p x amount beats the cost."""
    fight = model.predict(X) * amount > cost
    return float(np.sum(fight * (y * amount - cost)))


def promote(champion: Bundle, challenger: Bundle, X: np.ndarray, y: np.ndarray, amount: np.ndarray, min_gain: float = 0.0) -> tuple[bool, dict]:
    a = net_value(champion.model, X, y, amount, champion.fight_cost_eur)
    b = net_value(challenger.model, X, y, amount, challenger.fight_cost_eur)
    report = {"champion_eur": a, "challenger_eur": b, "gain_eur": b - a, "promoted": b - a > min_gain}
    return report["promoted"], report


def write_report(report: dict, path: Path) -> None:
    path.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
