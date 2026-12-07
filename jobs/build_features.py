"""Databricks job: point-in-time merchant features for every dispute, written to a Delta table.

The SQL is the same file the tests run on DuckDB, so the offline features the model trains on match
what the online store serves.
"""

import argparse
from pathlib import Path

from pyspark.sql import SparkSession

ap = argparse.ArgumentParser()
ap.add_argument("--catalog", required=True)
ap.add_argument("--schema", required=True)
a = ap.parse_args()

spark = SparkSession.builder.getOrCreate()
spark.sql(f"USE {a.catalog}.{a.schema}")
sql = (Path(__file__).resolve().parents[1] / "sql" / "point_in_time_features.sql").read_text()
spark.sql(sql).write.mode("overwrite").format("delta").saveAsTable("dispute_merchant_features")
