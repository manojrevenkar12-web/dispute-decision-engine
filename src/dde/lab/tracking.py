"""Log the dev and held-out studies to MLflow: one run per design."""

from __future__ import annotations

import json
import os

from ..world.sim import ROOT

os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")


def log_results(which: tuple[str, ...] = ("dev", "heldout"), experiment: str = "dispute-decision-engine") -> list[str]:
    import mlflow

    mlflow.set_experiment(experiment)
    designs = json.loads((ROOT / "configs" / "designs.json").read_text())
    ids = []
    for name in which:
        path = ROOT / "results" / f"{name}.json"
        if not path.exists():
            continue
        res = json.loads(path.read_text())
        for design, metrics in res["summary"].items():
            params = designs["designs"].get(design) or designs["ablations"].get(design) or {}
            with mlflow.start_run(run_name=f"{name}:{design}") as run:
                mlflow.log_params({k: v for k, v in params.items() if k != "notes"} | {"study": name, "design": design, "seeds": str(res["seeds"])})
                mlflow.log_metrics({k: float(v) for k, v in metrics.items() if v is not None})
                ids.append(run.info.run_id)
    return ids
