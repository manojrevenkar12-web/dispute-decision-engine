# AGENTS.md

Rules for anyone (person or agent) changing this repository.

## Invariants

1. **Same disputes for every design.** `make_world(seed)` is a pure function of the seed. Every
   dispute's outcome is drawn once, so a dispute wins or loses whichever design fights it.
2. **Truth stays in the world.** Designs read observable dispute fields and outcomes of the disputes
   they fought, once resolved. They never read `p_win`, `outcome` before resolution, `delay_days`,
   the drift, or `evidence_docs` before the fight starts. Only `lab/evaluate.py` reads truth.
3. **Point in time.** A feature for a decision at time t uses only events before t. The leaky store
   exists only for the ablation. `sql/point_in_time_features.sql` and `features/store.py` must agree
   (`tests/test_features.py`).
4. **Held-out runs once.** `python -m dde.cli heldout` refuses a second run without `--force "<reason>"`.
   Claims in `configs/claims.json` are committed before that run and never edited after it.
5. **Results are generated.** `results/*.json`, `README.md` and `web/public/data/report.json` come
   from the CLI. Edit `docs/README.template.md`, not `README.md`.
6. **Money decides.** A model replaces the champion only if it earns more on recent matured disputes
   (`service/model_store.promote`), not because its AUC is higher.
7. **Say what is simulated.** Any new mechanic gets a line in the README's limits section.

## Commands

```bash
pip install -e ".[dev]"
pytest -q
ruff check src tests && ruff format --check src tests
cd src && python -m dde.cli dev        # dev books, every design (~4 min on 4 cores)
cd src && python -m dde.cli readme     # README + console data
uvicorn dde.service.app:create_app --factory --port 8080 --app-dir src
```
