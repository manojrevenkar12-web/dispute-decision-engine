# 0002 Point-in-time features, from one definition, offline and online

**Context.** Outcomes resolve weeks after a decision. A nightly job that joins "current" merchant stats
and evidence onto old disputes hands the model facts it will never have when it decides.

**Decision.** Every feature for a decision at time t uses only events before t. The same as-of join is
written once in SQL (Spark on Databricks, DuckDB in tests) and once in Python (training and the online
store); tests check all three agree.

**Consequences.** In the study the leak cost little money but doubled calibration error and widened the
offline-to-live AUC gap: the offline numbers promised more than production delivered.
