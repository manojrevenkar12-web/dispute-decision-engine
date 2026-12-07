"""python -m dde.cli dev | heldout [--force REASON] | readme | track | train"""

from __future__ import annotations

import argparse


def main() -> None:
    ap = argparse.ArgumentParser(prog="dde")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("dev", help="run the dev worlds for every design")
    h = sub.add_parser("heldout", help="run the held-out worlds once, against configs/claims.json")
    h.add_argument("--force", default=None, help="reason for a second run; it is logged")
    sub.add_parser("readme", help="regenerate README.md and the console data from results/")
    sub.add_parser("track", help="log results to MLflow")
    t = sub.add_parser("train", help="train a challenger from the dispute history and promote it if it earns more")
    t.add_argument("--seed", type=int, default=1)
    t.add_argument("--until-week", type=int, default=52)
    a = ap.parse_args()
    if a.cmd == "dev":
        from .lab.study import run_dev

        out = run_dev()
        print(f"dev hash {out['hash']}")
    elif a.cmd == "heldout":
        from .lab.study import run_heldout

        out = run_heldout(a.force)
        held = sum(c["held"] for c in out["claims"])
        print(f"{held}/{len(out['claims'])} claims held")
    elif a.cmd == "readme":
        from .lab.report import render

        render()
    elif a.cmd == "train":
        from .service.model_store import DEFAULT_PATH, history_frame, load_or_train, promote, save, train_from_history
        from .world.sim import make_world

        challenger = train_from_history(a.seed, a.until_week, version=f"sim-{a.seed}-w{a.until_week}")
        if not DEFAULT_PATH.exists():
            save(challenger)
            print(f"no champion yet; saved {challenger.version}")
            return
        champion = load_or_train()
        X, y, t, amount, _ = history_frame(make_world(a.seed), a.until_week + 13)
        recent = t >= (a.until_week - 13) * 7.0  # matured disputes newer than the challenger's training data
        ok, report = promote(champion, challenger, X[recent], y[recent], amount[recent])
        if ok:
            save(challenger)
        print(report)
    elif a.cmd == "track":
        from .lab.tracking import log_results

        log_results()


if __name__ == "__main__":
    main()
