# dispute-decision-engine

**Which chargebacks are worth fighting, and which first.** Every dispute an acquirer receives is a
decision: fight it with evidence or accept the loss. The ops team can only fight so many in a week,
the outcome arrives up to two months later, and you only ever learn the outcome of the disputes you
fought. This repo measures what each part of an ML dispute-optimisation system is worth, in money.

On {{SOURCE}}, with the same ops team, the platform recovers **{{NET_P}}** net per 1,000 disputes, against
**{{NET_R}}** for reason-code rules: **{{X_RULES}}**, or about **{{YEAR_GAIN}}** a year on a book of
{{DISPUTES_YEAR}} disputes. That is **{{SHARE_ORACLE}}** of what a decision-maker who knew every dispute's
true win chance would earn. A typical first model earned less than the rules it replaced (**{{FIRST_VS_RULES}}** of their money). An
early-win monitor spotted an issuer change in **{{EARLY_WEEKS}} weeks**, against {{MATURED_WEEKS}} for a monitor
that waits for matured outcomes. **{{CLAIMS_HELD}}** pre-registered claims held.

![Console](docs/screenshots/overview.png)

## Results

### Scoreboard

{{SCOREBOARD}}

**What the four designs are**

* **Fight everything**: every dispute, first come first served, until the team is full.
* **Reason-code rules**: fight the codes the team usually wins (not received, cancelled recurring,
  credit not issued, duplicate), first come first served.
* **First model**: the mistakes a first model usually makes, together. It fights when p(win) > 0.5,
  joins features as of training time, trains on every resolved label, skips calibration, and works
  first come first served.
* **Platform**: point-in-time features and matured labels only. It fights when p(win) x amount beats
  the €12 cost of fighting, and takes the highest expected value first when the team is full.

### What each piece is worth

{{ABLATIONS}}

* **Deciding on money is most of the win.** Fighting when p > 0.5 instead of when value beats cost
  loses {{THRESHOLD_LOSS}} of the money. A 30% chance at €420 is worth fighting; a 90% chance at €8 is not.
* **When the team is full, order matters.** First come, first served loses {{FIFO_LOSS}}.
* **Some mistakes cost honesty, not money.** Leaky features and immature labels earned about the
  same here, because the expected-value decision is forgiving. But they broke calibration, and the
  monitor that watches calibration. The leak also made offline AUC promise more than production
  delivered. A merchant-facing win-rate estimate or a reserve forecast built on those numbers would
  be wrong.
* **What did not pay:** spending 5% of the team on exploration, and the calibration step (the trees
  were already close to calibrated). Customer history (CE 3.0 eligibility) helps the fraud codes'
  predictions but moved little money, because those disputes are mostly small.
* **One claim missed.** On the held-out books the early-win monitor raised 23 false alarms a year
  across 13 segments, above the 20 I committed to (dev: 11.8). The z < -3.5 threshold is too loose
  for 13 segments checked every week; the next step is a per-segment sequential test, not a looser claim.

### Claims

{{CLAIMS}}

## Architecture

```
 dispute events (SQS) ──► consumer (idempotent, DLQ on bad messages) ──► online store
                                                                            │ merchant aggregates
 POST /v1/disputes/decide ──► features (request + online store) ──► champion model ──► fight / accept,
                                                                                        p(win), € value,
                                                                                        reasons
 GET /v1/queue ──► this week's fights, highest value first, cut at team capacity

 Databricks: point-in-time feature job (sql/point_in_time_features.sql) · weekly retrain + money gate
 MLflow: study runs · Prometheus: decision mix, duplicate events · early-win monitor per segment
```

| Path | What it is |
|---|---|
| `src/dde/world/sim.py` | The dispute book: merchants, reason codes, schemes, evidence, outcomes, delays, the issuer change |
| `src/dde/features/store.py` | Feature definitions; offline as-of joins and the online store |
| `sql/point_in_time_features.sql` | The same as-of join in SQL (Spark and DuckDB); tests check they agree |
| `src/dde/policy/model.py` | Win model (gradient-boosted trees, isotonic calibration), value ranking under capacity |
| `src/dde/lab/` | Week-by-week simulation, scoring against truth, dev study, locked held-out run, MLflow logging |
| `src/dde/monitor/drift.py` | Early-win and matured-outcome calibration monitors |
| `src/dde/service/` | Decision API, model store with the challenger gate |
| `src/dde/infra/events.py` | SQS consumer into the online store |
| `databricks.yml`, `jobs/` | Databricks Asset Bundle: feature build and weekly retrain |
| `deploy/monitoring` | Prometheus rules with promtool unit tests |
| `web/` | Console: money by design, week by week, calibration, which disputes get fought |

## Limits: what is simulated

* **The dispute book is synthetic.** Its effects are assumed: how 3-D Secure, proof of delivery,
  refunds, CE 3.0 history and amount move win odds, and how long issuers take. They are of a
  plausible shape and size, not fitted to real outcomes. The comparison between designs is the point.
* **One cost per fight.** €12 and 20 minutes for every dispute. Real evidence packs differ by reason
  code and scheme, and pre-arbitration and arbitration add later stages and fees.
* **Weekly capacity, no deadlines within a week.** Real response windows run 7 to 30 days by scheme.
* **The lab knows every counterfactual outcome.** That is what makes "live AUC" and "share of
  perfect knowledge" measurable. A real team only sees fought outcomes, which is why the monitor and
  the challenger gate use fought, matured disputes only.
* **The API and consumer are real code, tested without Checkout.com's systems.** The field names
  follow the public Disputes API's categories; event names are this repo's own.
* **What did not work is reported.** See the ablations and the claims.

## Run it

```bash
pip install -e ".[dev]"
pytest -q                                       # world, features (incl. SQL on DuckDB), policy, API, SQS
cd src && python -m dde.cli dev                 # every design on the dev books (~4 min, 4 cores)
python -m dde.cli readme                        # this README and the console data
python -m dde.cli train                         # champion model for the API
uvicorn dde.service.app:create_app --factory --port 8080
cd ../web && npm ci && npm run dev              # the console
```

Dev results reproduce byte for byte (hash `{{DEV_HASH}}`); CI checks that on every push. Held-out books
ran once, after the claims were committed; see `docs/HELDOUT_LOG.md`.
