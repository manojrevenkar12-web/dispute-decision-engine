"""Delay-aware calibration monitor.

Outcomes arrive 4 to 9 weeks after a decision, and wins arrive sooner than losses. A monitor that
waits for every outcome (matured labels) sees a change in issuer behaviour months late. The early
monitor compares wins that resolved within `early_days` against what the model predicted for the
same cohort, scaled by how often a win resolves that fast (learned from history). A drop in early
wins shows up as soon as the cohort is `early_days` old.
"""

from __future__ import annotations

import numpy as np


def _z(obs: float, q: np.ndarray) -> float:
    var = float(np.sum(q * (1 - q)))
    return (obs - float(q.sum())) / np.sqrt(var) if var > 0 else 0.0


def segment_masks(w) -> list[np.ndarray]:
    return [w.category == c for c in range(len(w.categories))] + [w.vertical == v for v in range(len(w.verticals))]


def early_ratio(
    w, fought, p_hat, resolve_time, now: float, f_win: float, early_days: float = 35.0, cohort_weeks: int = 4, z_alarm: float = -3.5, min_expected: float = 5.0
) -> dict[int, float]:
    """Segments whose early wins fell short of the model's prediction: segment -> observed / expected."""
    delay = resolve_time - w.t_days
    lo, hi = now - early_days - cohort_weeks * 7, now - early_days
    cohort = fought & ~np.isnan(p_hat) & (w.t_days >= lo) & (w.t_days < hi)
    out = {}
    for s, in_seg in enumerate(segment_masks(w)):
        c = cohort & in_seg
        q = p_hat[c] * f_win
        if q.sum() < min_expected:
            continue
        obs = float(np.sum((w.outcome[c] == 1) & (delay[c] <= early_days)))
        if _z(obs, q) < z_alarm:
            out[s] = max(0.2, obs / float(q.sum()))
    return out


def win_delay_cdf(w, fought, resolve_time, before_week: int, early_days: float = 35.0) -> float:
    hist = fought & (w.week < before_week) & (w.outcome == 1) & np.isfinite(resolve_time)
    return float(np.mean((resolve_time - w.t_days)[hist] <= early_days)) if hist.any() else 0.5


def monitor(
    w,
    fought,
    p_hat,
    resolve_time,
    start_week: int,
    early_days: float = 35.0,
    matured_days: float = 90.0,
    cohort_weeks: int = 4,
    z_alarm: float = -3.5,
    min_expected: float = 5.0,
) -> dict:
    """Weekly alarms per segment (each category, each vertical) for the early and the matured monitor."""
    delay = resolve_time - w.t_days
    hist = fought & (w.week < start_week) & (w.outcome == 1) & np.isfinite(resolve_time)
    f_win = float(np.mean(delay[hist] <= early_days)) if hist.any() else 0.5
    segments = segment_masks(w)
    alarms = {"early": [], "matured": []}
    for week in range(start_week, w.cfg["weeks"]):
        now = week * 7.0
        for kind, age, frac in (("early", early_days, f_win), ("matured", matured_days, 1.0)):
            lo, hi = now - age - cohort_weeks * 7, now - age
            cohort = fought & ~np.isnan(p_hat) & (w.t_days >= lo) & (w.t_days < hi)
            if not cohort.any():
                continue
            post_drift = hi > w.cfg["drift"]["week"] * 7.0
            for s, in_seg in enumerate(segments):
                c = cohort & in_seg
                q = p_hat[c] * frac
                if q.sum() < min_expected:
                    continue
                obs = float(np.sum((w.outcome[c] == 1) & (delay[c] <= age)))
                if _z(obs, q) < z_alarm:
                    alarms[kind].append((week, int(s), post_drift))
    d = w.cfg["drift"]
    target = w.categories.index(d["category"])
    out = {}
    for kind, a in alarms.items():
        hits = [wk for wk, s, post in a if s == target and post]
        out[f"{kind}_detect_weeks"] = (min(hits) - d["week"]) if hits else None
        out[f"{kind}_false_alarms"] = sum(1 for wk, s, post in a if s != target or not post)
    return out
