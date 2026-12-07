"""Dev study and the locked held-out run."""

from __future__ import annotations

import hashlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import fields
from datetime import date

import numpy as np
from threadpoolctl import threadpool_limits

from ..world.sim import ROOT, make_world
from .evaluate import oracle_fought, score
from .simulate import DesignConfig, run

RESULTS = ROOT / "results"
FIELDS = {f.name for f in fields(DesignConfig)}
MAIN = ("reason_code_rules", "first_model", "platform")


def load(name: str) -> dict:
    return json.loads((ROOT / "configs" / name).read_text())


def all_designs() -> dict[str, DesignConfig]:
    d = load("designs.json")
    out = {k: DesignConfig(name=k, **{a: b for a, b in v.items() if a in FIELDS}) for k, v in d["designs"].items()}
    for k, v in d["ablations"].items():
        out[k] = DesignConfig(name=k, **v)
    return out


def run_design(seed: int, name: str, keep_series: bool = False) -> dict:
    with threadpool_limits(1):  # one process per core; no nested OpenMP threads
        return _run_design(seed, name, keep_series)


def _run_design(seed: int, name: str, keep_series: bool) -> dict:
    w = make_world(seed)
    cap = int(round(w.cfg["costs"]["capacity_share"] * w.cfg["disputes_per_week"]))
    oracle = oracle_fought(w, cap)
    r = run(w, all_designs()[name], seed)
    out = {"seed": seed, "design": name, "metrics": score(w, r, oracle)}
    if keep_series:
        cost = w.cfg["costs"]["fight_eur"]
        weeks = range(w.cfg["history_weeks"], w.cfg["weeks"])

        def weekly(f):
            return [float(np.sum(w.outcome[f & (w.week == k)] * w.amount[f & (w.week == k)] - cost) / max(1, np.sum(w.week == k)) * 1000) for k in weeks]

        s = {"weeks": list(weeks), "net_per_1k": weekly(r.fought), "oracle_net_per_1k": weekly(oracle)}
        ev = (w.week >= w.cfg["history_weeks"]) & ~np.isnan(r.p_hat)
        if ev.sum() > 100:
            edges = np.quantile(r.p_hat[ev], np.linspace(0, 1, 11))
            idx = np.clip(np.searchsorted(edges, r.p_hat[ev], side="right") - 1, 0, 9)
            s["calibration"] = [[float(r.p_hat[ev][idx == b].mean()), float(w.outcome[ev][idx == b].mean())] for b in range(10)]
        cats = np.array(w.categories)
        s["by_category"] = {
            c: {
                "fight_rate": float(r.fought[(cats[w.category] == c) & (w.week >= w.cfg["history_weeks"])].mean()),
                "oracle_fight_rate": float(oracle[(cats[w.category] == c) & (w.week >= w.cfg["history_weeks"])].mean()),
            }
            for c in w.categories
        }
        out["series"] = s
    return out


def _tidy(x):
    if isinstance(x, dict):
        return {k: _tidy(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_tidy(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 6)
    if isinstance(x, (np.integer, np.bool_)):
        return x.item()
    return x


def run_seeds(seeds: list[int], keep_first: bool = False) -> list[dict]:
    lab = load("lab.json")
    names = list(all_designs())
    jobs = [(s, n, keep_first and i == 0 and n in MAIN) for i, s in enumerate(seeds) for n in names]
    with ProcessPoolExecutor(max_workers=lab["workers"]) as ex:
        results = [f.result() for f in [ex.submit(run_design, *j) for j in jobs]]
    worlds = []
    for s in seeds:
        rows = [r for r in results if r["seed"] == s]
        world = {"seed": s, "designs": {r["design"]: r["metrics"] for r in rows}}
        for r in rows:
            if "series" in r:
                world.setdefault("series", {})[r["design"]] = r["series"]
        worlds.append(world)
    return worlds


def aggregate(worlds: list[dict]) -> dict:
    agg = {}
    for name in worlds[0]["designs"]:
        rows = [w["designs"][name] for w in worlds]
        agg[name] = {}
        for k in rows[0]:
            vals = [r[k] for r in rows if r[k] is not None]
            agg[name][k] = float(np.mean(vals)) if vals else None
            if k.endswith("_detect_weeks"):
                agg[name][k.replace("_weeks", "_rate")] = len(vals) / len(rows)
    return agg


def _hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def run_dev() -> dict:
    lab = load("lab.json")
    worlds = run_seeds(lab["dev_seeds"], keep_first=True)
    out = _tidy({"seeds": lab["dev_seeds"], "summary": aggregate(worlds), "worlds": worlds})
    out["hash"] = _hash(out["summary"])
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "dev.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    return out


def _metric(summary: dict, ref: str) -> float:
    design, key = ref.split(".", 1)
    return summary[design][key]


def _check(summary: dict, claim: dict) -> tuple[bool, float]:
    a = _metric(summary, claim["metric"])
    if "ratio_to" in claim:
        b = _metric(summary, claim["ratio_to"])
        value = a / b if b else float("inf")
    elif "minus" in claim:
        value = a - _metric(summary, claim["minus"])
    else:
        value = a
    return bool(value <= claim["max"] if "max" in claim else value >= claim["min"]), float(value)


def run_heldout(force: str | None = None) -> dict:
    lock = RESULTS / "heldout.lock"
    if lock.exists() and not force:
        print("Held-out already ran. Pass --force with a reason; it is logged.", file=sys.stderr)
        raise SystemExit(2)
    lab, claims = load("lab.json"), load("claims.json")
    worlds = run_seeds(lab["heldout_seeds"], keep_first=True)
    summary = _tidy(aggregate(worlds))
    checked = []
    for c in claims["claims"]:
        ok, value = _check(summary, c)
        checked.append({**c, "held": ok, "value": round(value, 6)})
    out = _tidy({"seeds": lab["heldout_seeds"], "summary": summary, "claims": checked, "worlds": worlds, "claims_hash": _hash(claims)})
    (RESULTS / "heldout.json").write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    lock.write_text(f"{date.today().isoformat()} claims {out['claims_hash']}\n")
    held = sum(c["held"] for c in checked)
    log = ROOT / "docs" / "HELDOUT_LOG.md"
    note = f"\n- {date.today().isoformat()}: held-out run, claims {out['claims_hash']}, {held}/{len(checked)} held" + (f" (forced: {force})" if force else "")
    log.write_text((log.read_text() if log.exists() else "# Held-out log\n") + note + "\n")
    return out
