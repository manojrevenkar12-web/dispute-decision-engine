# 0004 Watch early wins, not matured outcomes, for issuer changes

**Context.** When issuers change what evidence they accept, the model's win chances become wrong at once,
but matured outcomes confirm it three months later.

**Decision.** Each week, for each reason code and vertical, compare the wins that resolved within 35 days
against what the model predicted for that cohort, scaled by how often wins resolve that fast. Alarm when
the shortfall is beyond z = -3.5.

**Consequences.** Detects the change about seven weeks sooner than waiting for matured outcomes, at the
cost of some false alarms when a segment is miscalibrated for other reasons.
