"""RGPD / loi 09-08 — right to erasure across the whole lakehouse.

Usage: python -m jobs.erase <request_id> <customer_id> <customer_hash> <meter_id>
Deletes the person's rows from every Bronze, Silver and Gold table, then VACUUMs with
zero retention so Delta time travel cannot bring them back. Each step is written to
rgpd_requests.steps so the governance screen can follow the erasure live.

Runs on delta-rs (Rust) rather than Spark: a few hundred MB of RAM, so an erasure can run
while the whole live stack is up. Kafka keeps raw messages for at most its retention
period (12 h), then they expire.
"""
import json
import sys
import time
from datetime import datetime, timezone

import psycopg
from deltalake import DeltaTable

from gridguard.config import DELTA_STORAGE, PG_DSN, path

PLAN = [
    ("bronze", [("bronze.meter_readings", "meter_id"), ("bronze.cdc_events", "customer_id")]),
    ("silver", [("silver.readings", "customer_hash"), ("silver.labels", "customer_hash"), ("silver.quarantine", "meter_id"),
                ("silver.customers", "customer_hash"), ("silver.identities", "customer_hash"), ("silver.inspections", "customer_hash")]),
    ("gold", [("gold.features", "customer_hash"), ("gold.risk_scores", "customer_hash"), ("gold.speed_scores", "customer_hash"), ("gold.alerts", "customer_hash")]),
]
LABELS = {"bronze": "Bronze : relevés bruts et événements CDC supprimés", "silver": "Silver : identité, relevés et étiquettes supprimés",
          "gold": "Gold : features, scores et alertes supprimés"}


def open_table(name):
    try:
        return DeltaTable(path(name, "s3"), storage_options=DELTA_STORAGE)
    except Exception:  # table not created yet
        return None


def delete_with_retry(name, predicate, tries=8) -> int:
    """The speed layer keeps appending to live tables: a delete whose commit conflicts is retried on a fresh snapshot."""
    for k in range(tries):
        try:
            return int(open_table(name).delete(predicate).get("num_deleted_rows", 0))
        except Exception as e:
            if ("onflict" not in str(e) and "Commit" not in type(e).__name__) or k == tries - 1:
                raise
            print(f"{name}: concurrent commit, retrying ({type(e).__name__})", flush=True)
            time.sleep(2 + 2 * k)
    return 0


def erase_rows(name, column, value) -> int:
    dt = open_table(name)
    if dt is None:
        return -1
    cond = f"{column} = '{value}'"
    if "reading_month" not in dt.metadata().partition_columns:
        return delete_with_retry(name, cond)
    # One month at a time: closed months never conflict with the stream, the live month retries cheaply.
    months = sorted({p["reading_month"] for p in dt.partitions()})
    return sum(delete_with_retry(name, f"reading_month = '{m}' AND {cond}") for m in months)


def main(request_id: int, customer_id: str, customer_hash: str, meter: str):
    for v in (customer_id, customer_hash, meter):  # values are interpolated into predicates
        assert v.replace("-", "").isalnum(), v
    values = {"customer_id": customer_id, "customer_hash": customer_hash, "meter_id": meter}
    conn = psycopg.connect(PG_DSN, autocommit=True)

    def step(label, detail, status="en cours"):
        entry = {"label": label, "detail": detail, "at": datetime.now(timezone.utc).isoformat()}
        conn.execute("UPDATE rgpd_requests SET status = %s, steps = steps || %s::jsonb, completed_at = CASE WHEN %s = 'exécutée' THEN now() END WHERE id = %s",
                     (status, json.dumps([entry]), status, request_id))
        print(label, "—", detail, flush=True)

    # A retried run starts over from the API's first step, so the screen shows each step once.
    conn.execute("UPDATE rgpd_requests SET status = 'en cours', steps = jsonb_build_array(steps->0) WHERE id = %s", (request_id,))
    touched = []
    for layer, tables in PLAN:
        deleted = []
        for name, column in tables:
            n = erase_rows(name, column, values[column])
            if n >= 0:
                deleted.append(f"{name}: {n}")
                touched.append(name)
        step(LABELS[layer], ", ".join(deleted))
    for name in touched:  # zero retention: the deleted files become unrecoverable
        open_table(name).vacuum(retention_hours=0, enforce_retention_duration=False, dry_run=False)
    step("Historique Delta purgé (time travel)", f"VACUUM RETAIN 0 HOURS sur {len(touched)} tables")
    step("Effacement consigné au registre", f"demande n° {request_id}", status="exécutée")


if __name__ == "__main__":
    main(int(sys.argv[1]), *sys.argv[2:5])
