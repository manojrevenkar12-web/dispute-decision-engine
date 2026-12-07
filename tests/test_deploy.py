import yaml

from dde.world.sim import ROOT


def test_bundle_jobs_point_at_real_files_and_entry_points():
    b = yaml.safe_load((ROOT / "databricks.yml").read_text())
    jobs = b["resources"]["jobs"]
    feat = jobs["point_in_time_features"]["tasks"][0]["spark_python_task"]["python_file"]
    assert (ROOT / feat).exists()
    wheel = jobs["weekly_retrain"]["tasks"][0]["python_wheel_task"]
    assert wheel["package_name"] == "dde" and wheel["parameters"] == ["train"]
    assert 'dde = "dde.cli:main"' in (ROOT / "pyproject.toml").read_text()
    assert set(b["targets"]) == {"dev", "prod"}


def test_job_runs_the_same_sql_the_tests_check():
    job = (ROOT / "jobs" / "build_features.py").read_text()
    assert "point_in_time_features.sql" in job
    assert (ROOT / "sql" / "point_in_time_features.sql").exists()
