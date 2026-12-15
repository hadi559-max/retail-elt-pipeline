"""Daily Brightvale ELT: store API + partner files -> object storage -> Postgres -> dbt.

Each run uses its data interval as the simulated "now", so a backfill replays
history day by day exactly as a production run would have seen it.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow.decorators import dag, task
from airflow.operators.bash import BashOperator

DBT_DIR = os.getenv("DBT_PROJECT_DIR", "/opt/brightvale/dbt")
DATA_DIR = os.getenv("BRIGHTVALE_DATA_DIR", "/opt/brightvale/data/generated")
DBT = f"cd {DBT_DIR} && dbt --no-use-colors"

default_args = {
    "owner": "data-engineering",
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
    "retry_exponential_backoff": True,
}


@dag(
    dag_id="brightvale_elt",
    schedule="0 6 * * *",
    start_date=datetime(2026, 11, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["brightvale", "elt", "dbt"],
    doc_md=__doc__,
)
def brightvale_elt():
    @task
    def extract_store_orders(data_interval_end=None) -> dict:
        from pipeline.extract.store_api import extract_orders
        from pipeline.storage import store_from_env

        return extract_orders(store_from_env(), as_of=data_interval_end.strftime("%Y-%m-%dT%H:%M:%SZ"))

    @task
    def land_partner_files(data_interval_end=None) -> dict:
        from pipeline.extract.landing import land_drops
        from pipeline.storage import store_from_env

        r = land_drops(store_from_env(), f"{DATA_DIR}/drops", up_to_month=data_interval_end.strftime("%Y-%m"))
        return {"landed": len(r["landed"]), "skipped": r["skipped"]}

    @task
    def load_raw() -> dict:
        from pipeline.load.postgres import load_new_files
        from pipeline.storage import store_from_env

        res = load_new_files(store_from_env())
        drift = {r.key: r.new_columns for r in res if r.new_columns}
        return {"files": len(res), "rows": sum(r.rows for r in res), "new_columns": drift}

    freshness = BashOperator(task_id="dbt_source_freshness", bash_command=f"{DBT} source freshness")
    # dbt build runs the price snapshot in dependency order (after staging), so a fresh warehouse works too.
    build = BashOperator(task_id="dbt_build", bash_command=f"{DBT} build --exclude tag:source_audit")
    audits = BashOperator(
        task_id="dbt_source_audits",
        bash_command=f"{DBT} test --select tag:source_audit",  # warnings only: reported, never block the run
    )

    [extract_store_orders(), land_partner_files()] >> load_raw() >> freshness >> build >> audits


brightvale_elt()
