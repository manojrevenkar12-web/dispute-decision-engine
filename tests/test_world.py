import numpy as np

from dde.world.sim import make_world


def test_world_is_deterministic():
    a, b = make_world(3), make_world(3)
    assert np.array_equal(a.outcome, b.outcome) and np.array_equal(a.amount, b.amount)


def test_mix_and_truth(world):
    cfg = world.cfg
    share = np.bincount(world.category, minlength=len(world.categories)) / world.n
    for k, c in enumerate(world.categories):
        assert abs(share[k] - cfg["categories"][c]["share"]) < 0.02
    assert set(np.unique(world.merchant_vertical)) == set(range(len(world.verticals)))
    assert abs(world.outcome.mean() - world.p_win.mean()) < 0.01
    assert np.all(world.ce3[world.scheme != world.schemes.index("visa")] == 0)


def test_wins_resolve_faster_than_losses(world):
    assert np.median(world.delay_days[world.outcome == 1]) < np.median(world.delay_days[world.outcome == 0]) - 10


def test_evidence_is_won_and_ce3_helps_fraud(world):
    fraud = np.isin(np.array(world.categories)[world.category], ("fraudulent", "unrecognized"))
    assert world.p_win[fraud & (world.ce3 == 1)].mean() > world.p_win[fraud & (world.ce3 == 0)].mean() + 0.2
    assert world.evidence_docs[world.outcome == 1].mean() > world.evidence_docs[world.outcome == 0].mean()


def test_drift_lowers_the_drifted_category(world):
    d = world.cfg["drift"]
    c = world.category == world.categories.index(d["category"])
    before = world.p_win[c & (world.week < d["week"])].mean()
    after = world.p_win[c & (world.week >= d["week"])].mean()
    assert after < before - 0.15
