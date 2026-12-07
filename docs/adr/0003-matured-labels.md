# 0003 Train on matured outcomes only

**Context.** Issuers settle wins faster than losses. A training set of "everything resolved so far" over-
represents recent wins, so the model is too optimistic about recent disputes.

**Decision.** Train only on disputes older than 90 days, by which time wins and losses have both resolved.

**Consequences.** Slower to learn from the newest disputes, so a separate early monitor (ADR 0004) watches
for changes. Training on immature labels earned about the same money in the study but pushed calibration
error from 0.03 to 0.2 and buried the monitor in false alarms.
