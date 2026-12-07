# dispute-decision-engine

**Which chargebacks are worth fighting, and which first.** Every dispute an acquirer receives is a
decision: fight it with evidence or accept the loss. The ops team can only fight so many in a week,
the outcome arrives up to two months later, and you only ever learn the outcome of the disputes you
fought. This repo measures what each part of an ML dispute-optimisation system is worth, in money.

On held-out books 101, 102, 103, 104, 105, with the same ops team, the platform recovers **€18,410** net per 1,000 disputes, against
**€5,270** for reason-code rules: **3.5×**, or about **€1.0M** a year on a book of
78,000 disputes. That is **96%** of what a decision-maker who knew every dispute's
true win chance would earn. A typical first model earned less than the rules it replaced (**98%** of their money). An
early-win monitor spotted an issuer change in **7 weeks**, against 14 for a monitor
that waits for matured outcomes. **14/15** pre-registered claims held.

![Console](docs/screenshots/overview.png)

## Results

### Scoreboard

| | Fight everything | Reason-code rules | First model | **Platform** |
|---|--:|--:|--:|--:|
| Net recovered per 1,000 disputes (after €12 per fight) | €4,621 | €5,270 | €5,157 | €18,410 |
| Share of what perfect knowledge would earn | 24% | 27% | 26% | 96% |
| Disputes fought | 28% | 28% | 21% | 28% |
| Win rate on fought disputes | 44% | 45% | 69% | 47% |
| Chosen to fight but the team ran out of time, per 1,000 | 718 | 178 | 13 | 214 |
| Worth fighting but not fought | 72% | 71% | 73% | 41% |
| Ops hours per 1,000 disputes | 94 | 94 | 70 | 94 |
| Live AUC (every dispute, outcome known to the lab) | – | – | 0.689 | 0.710 |
| Offline AUC minus live AUC | – | – | 0.026 | 0.033 |
| Calibration error (ECE) | – | – | 0.071 | 0.029 |
| Weeks to spot the issuer change, early-win monitor | – | – | 8.2 | 7.2 |
| Weeks to spot it, waiting for matured outcomes | – | – | 15.4 | 14.0 |
| False alarms per year, early-win monitor | – | – | 3.8 | 23.0 |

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

| Changed from the platform | Net € / 1k | vs platform | Fought | Live AUC | Offline − live AUC | ECE | Early-monitor false alarms / yr |
|---|--:|--:|--:|--:|--:|--:|--:|
| **Platform** | €18,410 | – | 28% | 0.710 | 0.033 | 0.029 | 23.0 |
| Every resolved label, not only matured ones | €18,366 | -0.2% | 28% | 0.690 | 0.052 | 0.228 | 371.8 |
| First come, first served when the team is full | €11,276 | -38.8% | 28% | 0.717 | 0.024 | 0.027 | 16.6 |
| Features joined as of training time (leaky) | €18,198 | -1.2% | 28% | 0.719 | 0.045 | 0.067 | 1.0 |
| No calibration | €18,398 | -0.1% | 28% | 0.695 | 0.050 | 0.023 | 14.6 |
| No customer history (no CE 3.0 check) | €18,189 | -1.2% | 28% | 0.692 | 0.034 | 0.028 | 21.6 |
| Fight when p > 0.5, not when value > cost | €9,051 | -50.8% | 27% | 0.699 | 0.008 | 0.045 | 21.6 |
| Spend 5% of the team on exploration | €18,033 | -2.0% | 28% | 0.691 | 0.024 | 0.040 | 27.6 |

* **Deciding on money is most of the win.** Fighting when p > 0.5 instead of when value beats cost
  loses 51% of the money. A 30% chance at €420 is worth fighting; a 90% chance at €8 is not.
* **When the team is full, order matters.** First come, first served loses 39%.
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

| | Claim (written before the held-out run) | Bar | Held-out value |
|---|---|--:|--:|
| ✅ | The platform recovers at least 2.5x the net money of reason-code rules with the same ops team | ≥ 2.5 | 3.49 |
| ✅ | The platform earns at least 90% of what perfect knowledge of every win chance would earn | ≥ 0.9 | 0.955 |
| ✅ | A typical first model earns less than the reason-code rules it replaces | ≤ 1 | 0.979 |
| ✅ | Fighting when p > 0.5, instead of when p x amount beats the cost, loses at least 40% of the money | ≤ 0.6 | 0.492 |
| ✅ | First come, first served when the team is full loses at least 20% of the money | ≤ 0.8 | 0.612 |
| ✅ | Leaky features widen the gap between offline and live AUC by at least 0.005 | ≥ 0.005 | 0.0125 |
| ✅ | Leaky features at least 1.8x the calibration error | ≥ 1.8 | 2.33 |
| ✅ | Leaky features cost less than 3% of the money (the damage is to honesty, not revenue) | ≥ 0.97 | 0.988 |
| ✅ | Training on every resolved label, not only matured ones, pushes calibration error above 0.15 | ≥ 0.15 | 0.228 |
| ✅ | That miscalibration raises the early monitor's false alarms at least 10x | ≥ 10 | 16.2 |
| ✅ | The early-win monitor spots the issuer change within 10 weeks on average | ≤ 10 | 7.2 |
| ✅ | It spots it at least 4 weeks before a monitor that waits for matured outcomes | ≥ 4 | 6.8 |
| ✅ | The early-win monitor catches the change in at least 80% of books | ≥ 0.8 | 1 |
| ✅ | Spending 5% of the team on exploration does not earn its cost in these books | ≤ 1 | 0.98 |
| ❌ missed | The early monitor raises at most 20 false alarms a year across 13 segments | ≤ 20 | 23 |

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

Dev results reproduce byte for byte (hash `55492fd8ee72f9d0`); CI checks that on every push. Held-out books
ran once, after the claims were committed; see `docs/HELDOUT_LOG.md`.
