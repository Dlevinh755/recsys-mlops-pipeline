"""ADR 0014 + ADR 0018 — drift → retrain loop, wiring only (CLAUDE.md nguyên
tắc #1: the logic is in `jobs/monitoring/`).

    dag_ingest → dag_transform → data_drift_report → retrain_decision
        ─(exit 99: skip)─→ everything below skipped
        → dag_features_candidates → dag_materialize → dag_training → refresh_baseline

Ingest and transform come first (ADR 0018): the drift report and the decision
only read Silver, so new source-db rows must reach Silver before they are
judged. Both are incremental, so running them when nothing changed is cheap
and adds no rows.

The existing DAGs are triggered, not copied: they keep working on their own.
`retrain_decision` exits 0 to retrain and 99 to skip; `skip_on_exit_code=99`
turns 99 into "skipped" for it and (default trigger rule) for every task
after it, so the run still ends green. `refresh_baseline` moves the drift
baseline only if `dag_training` actually promoted a new version.

Fully automatic by design: born active with `@daily`, so the scheduler alone
drives ingest → drift → retrain → promote. Pressing Trigger (demo) runs the
same chain. Transient task failures are retried. Policy knobs: `.env.example`
(`RETRAIN_*`).
"""

from __future__ import annotations

from datetime import timedelta

from airflow import DAG
from airflow.operators.trigger_dagrun import TriggerDagRunOperator

from operators.job_docker_operator import JobDockerOperator

from _defaults import DAG_KWARGS

PRE_CHECK = ("dag_ingest", "dag_transform")
POST_DECISION = ("dag_features_candidates", "dag_materialize", "dag_training")


def _trigger(dag_id: str) -> TriggerDagRunOperator:
    return TriggerDagRunOperator(
        task_id=f"run_{dag_id}",
        trigger_dag_id=dag_id,
        wait_for_completion=True,
        poke_interval=15,
        failed_states=["failed"],
    )


with DAG(
    dag_id="dag_continuous_training",
    max_active_runs=1,  # one retrain chain at a time
    **{
        **DAG_KWARGS,
        "schedule": "@daily",
        # Retry a transient failure (network, Docker daemon) instead of
        # failing the whole loop; the unattended schedule has nobody to re-run it.
        "default_args": {**DAG_KWARGS["default_args"], "retries": 2, "retry_delay": timedelta(minutes=2)},
    },
):
    data_drift_report = JobDockerOperator(
        task_id="data_drift_report", compose_service="monitoring-job", module="jobs.monitoring.data_drift_report"
    )
    retrain_decision = JobDockerOperator(
        task_id="retrain_decision",
        compose_service="monitoring-job",
        module="jobs.monitoring.retrain_decision",
        skip_on_exit_code=99,
    )
    refresh_baseline = JobDockerOperator(
        task_id="refresh_baseline", compose_service="monitoring-job", module="jobs.monitoring.refresh_baseline"
    )

    previous = None
    for dag_id in PRE_CHECK:
        trigger = _trigger(dag_id)
        previous = trigger if previous is None else previous >> trigger
    previous = previous >> data_drift_report >> retrain_decision
    for dag_id in POST_DECISION:
        previous = previous >> _trigger(dag_id)
    previous >> refresh_baseline
