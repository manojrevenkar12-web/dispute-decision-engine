# SKILLS.md

## Add a design or ablation
Add an entry to `configs/designs.json` (fields of `DesignConfig` in `src/dde/lab/simulate.py`), a label
in `LABEL` in `src/dde/lab/report.py`, then `cd src && python -m dde.cli dev`.

## Change the dispute book
Edit `configs/world.json` or `src/dde/world/sim.py`. Run `pytest -q`, then the dev study. A change here
invalidates the held-out run: rerun it only with `--force "<reason>"`, logged in `docs/HELDOUT_LOG.md`.

## Add a feature
Add it to `feature_names` and `OfflineStore.matrix` in `src/dde/features/store.py`, to the online path in
`service/app.py`, and to `sql/point_in_time_features.sql` if it aggregates events. Extend
`tests/test_features.py` so offline, online and SQL agree.

## Retrain and promote
`python -m dde.cli train --until-week N`: trains a challenger on matured history and replaces the champion
only if it earns more on the newest matured disputes. On Databricks, the `weekly_retrain` job runs it.

## Regenerate README and console data
`cd src && python -m dde.cli readme`, then `cd web && npm run build`; screenshots with
`python docs/screenshots/shoot.py` while `npx vite preview --port 4342` runs in `web/`.
