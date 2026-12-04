"""ADR 0018 — dag_continuous_training task order and automation settings.

Needs Airflow, so it only runs inside the airflow image (skipped elsewhere):
    docker compose run --rm --entrypoint python airflow-scheduler -m pytest tests/unit/airflow -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

try:
    from airflow.models import DagBag
except ImportError:  # pragma: no cover - airflow not installed on dev machines
    DagBag = None

AIRFLOW_DIR = Path(__file__).resolve().parents[3] / "airflow"
EXPECTED_ORDER = [
    "run_dag_ingest",
    "run_dag_transform",
    "data_drift_report",
    "retrain_decision",
    "run_dag_features_candidates",
    "run_dag_materialize",
    "run_dag_training",
    "refresh_baseline",
]


@unittest.skipIf(DagBag is None, "airflow not installed")
class ContinuousTrainingDagTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        sys.path[:0] = [str(AIRFLOW_DIR / "dags"), str(AIRFLOW_DIR / "plugins")]
        bag = DagBag(dag_folder=str(AIRFLOW_DIR / "dags"), include_examples=False)
        assert not bag.import_errors, bag.import_errors
        cls.dag = bag.get_dag("dag_continuous_training")

    def test_tasks_form_a_single_chain_in_adr_0018_order(self) -> None:
        self.assertEqual(sorted(self.dag.task_ids), sorted(EXPECTED_ORDER))
        for upstream, downstream in zip(EXPECTED_ORDER, EXPECTED_ORDER[1:]):
            self.assertEqual(self.dag.get_task(upstream).downstream_task_ids, {downstream})

    def test_runs_unattended(self) -> None:
        self.assertEqual(self.dag.schedule_interval, "@daily")
        self.assertFalse(self.dag.catchup)
        self.assertEqual(self.dag.max_active_runs, 1)
        self.assertFalse(self.dag.is_paused_upon_creation)
        self.assertGreaterEqual(self.dag.default_args["retries"], 1)


if __name__ == "__main__":
    unittest.main()
