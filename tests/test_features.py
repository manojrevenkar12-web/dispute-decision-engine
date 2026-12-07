import duckdb
import numpy as np
import pandas as pd

from dde.features.store import OfflineStore, OnlineStore, merchant_volume_asof, merchant_win_rate_asof
from dde.world.sim import ROOT


def _resolutions(world, frac=0.4, seed=0):
    rng = np.random.default_rng(seed)
    fought = rng.random(world.n) < frac
    rows = np.flatnonzero(fought)
    return rows, world.t_days[rows] + world.delay_days[rows]


def test_sql_and_python_point_in_time_agree(world):
    sample = np.arange(0, world.n, 37)[:2500]
    res_rows, res_time = _resolutions(world)
    rate, count = merchant_win_rate_asof(
        world.merchant[sample], world.t_days[sample], world.merchant[res_rows], res_time, world.outcome[res_rows], world.cfg["merchants"]
    )
    vol = merchant_volume_asof(world.merchant[sample], world.t_days[sample], world.merchant, world.t_days, world.cfg["merchants"])
    con = duckdb.connect()
    disputes = pd.DataFrame({"dispute_id": np.arange(world.n), "merchant_id": world.merchant, "t_days": world.t_days})
    con.register("disputes_all", disputes)
    con.register("sample_ids", pd.DataFrame({"dispute_id": sample}))
    con.execute("CREATE TABLE disputes AS SELECT * FROM disputes_all WHERE dispute_id IN (SELECT dispute_id FROM sample_ids)")
    resolutions = pd.DataFrame({"merchant_id": world.merchant[res_rows], "resolve_time": res_time, "won": world.outcome[res_rows]})
    con.register("resolutions", resolutions)
    sql = (ROOT / "sql" / "point_in_time_features.sql").read_text()
    # volume needs every dispute as a possible earlier arrival; win rate needs only the sampled rows
    sql = sql.replace("LEFT JOIN disputes p", "LEFT JOIN disputes_all p")
    out = con.execute(sql).df().set_index("dispute_id").loc[sample]
    assert np.allclose(out["merchant_win_rate"].to_numpy(), rate)
    assert np.array_equal(out["merchant_resolved"].to_numpy(), count.astype(int))
    assert np.array_equal(out["merchant_volume_90d"].to_numpy(), vol.astype(int))


def test_point_in_time_never_sees_its_own_outcome(world):
    rows = np.arange(5000, 5400)
    res_rows = rows  # every one of them fought
    res_time = world.t_days[rows] + world.delay_days[rows]
    store = OfflineStore(world)
    i = store.names().index("merchant_win_rate")
    pit = store.matrix(rows, world.t_days[rows], res_rows, res_time)[:, i]
    late = store.matrix(rows, np.full(len(rows), res_time.max() + 1), res_rows, res_time)[:, i]
    # as of decision time nothing of this batch has resolved; as of later, every outcome leaks in
    assert np.allclose(pit, 2.0 / 5.0)
    assert not np.allclose(late, pit)


def test_leaky_store_exposes_evidence_only_after_the_decision(world):
    rows = np.arange(100, 200)
    store = OfflineStore(world, evidence_docs=True)
    at_decision = store.matrix(rows, world.t_days[rows], np.array([], int), np.array([]))[:, -1]
    later = store.matrix(rows, world.t_days[rows] + 30, np.array([], int), np.array([]))[:, -1]
    assert np.all(at_decision == 0) and np.all(later >= 1)


def test_online_matches_offline_and_is_idempotent(world):
    online = OnlineStore()
    rows = np.flatnonzero(world.merchant == world.merchant[0])[:600]
    res_rows, res_time = rows[::3], world.t_days[rows[::3]] + world.delay_days[rows[::3]]
    events = [(world.t_days[i], "d", i) for i in rows] + [(t, "r", i) for i, t in zip(res_rows, res_time, strict=True)]
    events.sort()
    store = OfflineStore(world)
    names = store.names()
    m = str(world.merchant[rows[0]])
    for t, kind, i in events:
        if kind == "r":
            assert online.on_resolution(f"res-{i}", m, bool(world.outcome[i]))
            assert not online.on_resolution(f"res-{i}", m, bool(world.outcome[i]))  # replayed event ignored
            continue
        feats = online.merchant_features(m, t)
        off = store.matrix(np.array([i]), np.array([t]), res_rows, res_time)[0]
        for k in ("merchant_win_rate", "merchant_resolved_log", "merchant_volume_90d_log"):
            assert np.isclose(feats[k], off[names.index(k)]), k
        online.on_dispute(f"dsp-{i}", m, t)
