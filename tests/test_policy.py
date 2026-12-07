import numpy as np

from dde.lab.evaluate import ece, oracle_fought, score
from dde.lab.simulate import DesignConfig, run
from dde.lab.study import _check, all_designs, load
from dde.policy.model import choose
from dde.world.sim import make_world


def test_choose_by_value_or_arrival():
    cand = np.array([0, 1, 2, 3])
    value = np.array([5.0, 50.0, 1.0, 20.0])
    arrival = np.array([3.0, 2.0, 1.0, 0.0])
    assert list(choose(cand, value, arrival, 2, "value")) == [1, 3]
    assert list(choose(cand, value, arrival, 2, "fifo")) == [3, 2]
    assert list(choose(cand, value, arrival, 9, "value")) == [0, 1, 2, 3]


def test_ece_is_zero_when_honest_and_large_when_not():
    rng = np.random.default_rng(0)
    p = rng.uniform(0, 1, 20000)
    y = (rng.random(20000) < p).astype(int)
    assert ece(p, y) < 0.02
    assert ece(np.clip(p + 0.3, 0, 1), y) > 0.2


def test_runs_respect_capacity_and_history():
    w = make_world(5)
    cap = int(round(w.cfg["costs"]["capacity_share"] * w.cfg["disputes_per_week"]))
    a = run(w, DesignConfig("rules", policy="rules"), 5)
    b = run(w, DesignConfig("platform"), 5)
    hist = w.week < w.cfg["history_weeks"]
    assert np.array_equal(a.fought[hist], b.fought[hist])  # same past for every design
    weekly = np.bincount(w.week[b.fought], minlength=w.cfg["weeks"])
    assert weekly.max() <= cap
    assert np.all(np.isnan(b.p_hat[hist])) and not np.isnan(b.p_hat[~hist]).any()
    m = score(w, b, oracle_fought(w, cap))
    assert m["share_of_oracle"] <= 1.0 + 1e-9 and m["net_eur_per_1k"] > 0


def test_ablations_change_exactly_one_thing():
    d = all_designs()
    base = d["platform"]
    for name, v in load("designs.json")["ablations"].items():
        changed = {k for k in vars(base) if k not in ("name", "notes") and getattr(d[name], k) != getattr(base, k)}
        assert changed == set(v), name


def test_claims_reference_real_metrics():
    keys = {
        "net_eur_per_1k",
        "share_of_oracle",
        "offline_minus_live_auc",
        "live_ece",
        "early_false_alarms",
        "early_detect_weeks",
        "matured_detect_weeks",
        "early_detect_rate",
    }
    names = set(all_designs())
    for c in load("claims.json")["claims"]:
        for ref in [c["metric"], c.get("ratio_to"), c.get("minus")]:
            if ref:
                design, key = ref.split(".", 1)
                assert design in names and key in keys, ref
        assert ("min" in c) != ("max" in c)


def test_check():
    s = {"a": {"x": 3.0}, "b": {"x": 1.0}}
    assert _check(s, {"metric": "a.x", "ratio_to": "b.x", "min": 2.5}) == (True, 3.0)
    assert _check(s, {"metric": "a.x", "minus": "b.x", "min": 2.5}) == (False, 2.0)
