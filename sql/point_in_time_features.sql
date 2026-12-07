-- Point-in-time merchant features for each dispute, as of the moment it arrives.
-- Runs unchanged on Spark SQL (Databricks) and DuckDB (tests/test_features.py checks it against
-- the Python feature store). A resolution counts only if it happened strictly before the dispute
-- arrived; open disputes do not count, whatever their eventual outcome.
--
-- Inputs:  disputes(dispute_id, merchant_id, t_days)
--          resolutions(merchant_id, resolve_time, won)       -- fought disputes that resolved
-- Output:  dispute_id, merchant_win_rate, merchant_resolved, merchant_volume_90d

WITH outcomes AS (
  SELECT d.dispute_id,
         (COALESCE(SUM(r.won), 0) + 2.0) / (COUNT(r.won) + 5.0) AS merchant_win_rate,
         COUNT(r.won) AS merchant_resolved
  FROM disputes d
  LEFT JOIN resolutions r
    ON r.merchant_id = d.merchant_id
   AND r.resolve_time < d.t_days
  GROUP BY d.dispute_id
),
volume AS (
  SELECT d.dispute_id, COUNT(p.dispute_id) AS merchant_volume_90d
  FROM disputes d
  LEFT JOIN disputes p
    ON p.merchant_id = d.merchant_id
   AND p.t_days < d.t_days
   AND p.t_days >= d.t_days - 90.0
  GROUP BY d.dispute_id
)
SELECT o.dispute_id, o.merchant_win_rate, o.merchant_resolved, v.merchant_volume_90d
FROM outcomes o
JOIN volume v USING (dispute_id)
ORDER BY o.dispute_id
