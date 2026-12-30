"""GridGuard orchestration. Every task runs one Spark job in a fresh gridguard-spark container.

gridguard_bootstrap   manual   first load: SGCC -> Bronze -> Silver -> Gold, train, score, cube
gridguard_daily       02:00    batch layer recompute (Lambda, skipped when Docker starts after the slot): Silver -> features -> score -> cube, then compaction
                               (the speed layer is paused meanwhile: 8 GB of RAM for the whole stack)
gridguard_retrain     Sunday   retrain with the inspectors' latest results, then rescore
gridguard_rgpd_erase  manual   right to erasure, triggered by the API with the request in conf
"""
import os
from datetime import datetime, timedelta, timezone

from airflow import DAG
from airflow.operators.python import PythonOperator, ShortCircuitOperator
from airflow.providers.docker.operators.docker import DockerOperator

ENV = {
    "S3_ENDPOINT": "http://minio:9000",
    "AWS_ACCESS_KEY_ID": "gridguard",
    "AWS_SECRET_ACCESS_KEY": "gridguard-secret",
    "AWS_REGION": "us-east-1",
    "KAFKA_BOOTSTRAP": "kafka:9092",
    "PG_DSN": "postgresql://gridguard:gridguard@postgres:5432/gridguard",
    "MLFLOW_TRACKING_URI": "http://mlflow:5000",
    "PSEUDO_SALT": os.getenv("PSEUDO_SALT", "gridguard-emsi-2026"),
    "SPARK_MASTER": "local[2]",  # two Python workers at most: fits mem_limit with pandas UDFs
    "SPARK_DRIVER_MEMORY": "1800m",  # JVM heap; the rest of mem_limit is for Python (pandas, GE) and off-heap
}
DEFAULTS = {"owner": "gridguard", "retries": 1, "retry_delay": timedelta(minutes=2)}


def job(task_id: str, module: str, args: str = "", heap: str = "1800m", limit: str = "3200m", pool: str = "spark") -> DockerOperator:
    return DockerOperator(
        task_id=task_id,
        image="gridguard-spark:latest",
        command=f"python3 -m jobs.{module} {args}".strip(),
        environment={**ENV, "SPARK_DRIVER_MEMORY": heap},
        network_mode=os.getenv("GRIDGUARD_NETWORK", "gridguard_default"),
        docker_url="unix://var/run/docker.sock",
        auto_remove="success",
        mount_tmp_dir=False,
        mem_limit=limit,
        pool=pool,  # "spark": one Spark job at a time, the whole stack shares 8 GB of RAM
    )


# The whole stack shares 8 GB of RAM: a full batch recompute and the live speed layer cannot run
# side by side. The batch DAGs stop the simulator and the stream first and always restart them at
# the end; Kafka keeps the backlog and the stream resumes from its checkpoint, so nothing is lost.
SPEED = ["gridguard-simulator-1", "gridguard-spark-streaming-1"]


def _speed(action: str):
    import docker

    client = docker.from_env()
    for name in SPEED:
        try:
            getattr(client.containers.get(name), action)()
            print(name, action)
        except docker.errors.NotFound:
            print(name, "absent")


def pause_speed():
    return PythonOperator(task_id="pause_speed_layer", python_callable=_speed, op_args=["stop"])


def resume_speed():
    return PythonOperator(task_id="resume_speed_layer", python_callable=_speed, op_args=["start"], trigger_rule="all_done")


def _on_time(dag_run=None, data_interval_end=None, **_):
    """A scheduled run starting long after its slot is the catch-up Airflow fires when Docker starts
    after the machine was off at night: skip it, so a morning start does not pause the live demo."""
    if dag_run.run_type != "scheduled":
        return True
    late = datetime.now(timezone.utc) - data_interval_end
    print(f"scheduled run starting {late} after its slot")
    return late < timedelta(hours=1)


def on_time():
    return ShortCircuitOperator(task_id="skip_if_late", python_callable=_on_time)


def _fail():
    raise RuntimeError("an upstream task failed")


def watcher():
    """Leaf that fails when any task failed: otherwise the always-run resume task would mark the run green."""
    return PythonOperator(task_id="watcher", python_callable=_fail, trigger_rule="one_failed")


with DAG("gridguard_bootstrap", schedule=None, start_date=datetime(2026, 11, 1), catchup=False, default_args=DEFAULTS,
         tags=["gridguard"], doc_md=__doc__):
    job("bronze_ingest_sgcc", "ingest_sgcc") >> job("silver_quality_gate", "silver") >> job("gold_features", "features") \
        >> job("ml_train", "train") >> job("gold_score", "score") >> job("gold_loss_cube", "cube")

with DAG("gridguard_daily", schedule="0 2 * * *", start_date=datetime(2026, 11, 1), catchup=False, default_args=DEFAULTS,
         max_active_runs=1, tags=["gridguard"]) as dag_daily:
    silver, resume = job("silver_quality_gate", "silver"), resume_speed()
    on_time() >> pause_speed() >> silver
    silver >> job("gold_features", "features") >> job("gold_score", "score") >> job("lake_maintenance", "maintenance") >> resume
    silver >> job("gold_loss_cube", "cube") >> resume
    w = watcher()
    for t in dag_daily.tasks:
        if t is not w:
            t >> w

with DAG("gridguard_retrain", schedule="0 3 * * 0", start_date=datetime(2026, 11, 1), catchup=False, default_args=DEFAULTS,
         max_active_runs=1, tags=["gridguard", "mlops"]) as dag_retrain:
    on_time() >> pause_speed() >> job("gold_features", "features") >> job("ml_train", "train") >> job("gold_score", "score") >> resume_speed()
    w = watcher()
    for t in dag_retrain.tasks:
        if t is not w:
            t >> w

with DAG("gridguard_rgpd_erase", schedule=None, start_date=datetime(2026, 11, 1), catchup=False,
         default_args={**DEFAULTS, "retries": 0}, tags=["gridguard", "rgpd"]):
    job("erase_everywhere", "erase",
        "{{ dag_run.conf['request_id'] }} {{ dag_run.conf['customer_id'] }} {{ dag_run.conf['customer_hash'] }} {{ dag_run.conf['meter_id'] }}",
        limit="800m", pool="default_pool")  # delta-rs, no JVM: runs at once, even during a batch recompute
