# Runbook

## early-win-shortfall
The early monitor says a reason code or vertical is winning less than the model expects.
1. Check scheme bulletins and issuer feedback for that reason code: did acceptable evidence change?
2. If yes: lower the fight threshold for that segment by hand (`decide` cost override) until the next
   retrain has matured post-change outcomes, about 13 weeks.
3. If no: check the segment's feature freshness (online store lag, missing evidence fields).

## queue-overflow
More disputes are worth fighting than the team can handle. The queue already orders by expected value;
the cost is the expected value of the items cut. Raise capacity or automate evidence for the top
reason codes.

## promotion-refused
The weekly retrain produced a challenger that earned less than the champion on recent matured disputes.
The champion stays. Look at the report in the job output before overriding.
