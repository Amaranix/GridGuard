"""Build the operational customer base in PostgreSQL from SGCC, then start Debezium CDC.

SGCC gives anonymous contract numbers with daily kWh and a fraud flag. We attach each
contract to a synthetic Casablanca customer (name, street, district, tariff, meter).
The fraud flag is NOT stored here: the operator does not know who cheats. It reaches
the lake as historical inspection labels (see jobs/ingest_sgcc.py).
"""
import json
import os
import time

import httpx
import numpy as np
import pandas as pd
import psycopg

from confluent_kafka.admin import AdminClient, NewTopic

from gridguard.config import KAFKA, PG_DSN, TOPIC_ALERTS, TOPIC_FEEDERS, TOPIC_READINGS, meter_id
from gridguard.geo import DISTRICTS, FIRST, LAST, STREETS, TARIFFS

CSV = "/data/raw/data.csv"


def wait_pg():
    for _ in range(60):
        try:
            return psycopg.connect(PG_DSN, autocommit=True)
        except psycopg.OperationalError:
            time.sleep(2)
    raise SystemExit("PostgreSQL unreachable")


def build_customers() -> pd.DataFrame:
    df = pd.read_csv(CSV)
    kwh = df.drop(columns=["CONS_NO", "FLAG"])
    out = pd.DataFrame({"contract_no": df["CONS_NO"].astype(str), "flag": df["FLAG"].astype(int), "mean": kwh.mean(axis=1, skipna=True).fillna(0)})
    out = out.drop_duplicates("contract_no").reset_index(drop=True)
    rng = np.random.default_rng(2026)

    # Districts: honour each district's customer count; place fraudsters by weight.
    caps = np.array([d[4] for d in DISTRICTS], float)
    caps *= len(out) / caps.sum()
    caps = np.floor(caps).astype(int)
    caps[np.argmax(caps)] += len(out) - caps.sum()
    weights = np.array([d[4] * d[5] for d in DISTRICTS], float)
    district = np.full(len(out), -1)
    for i in rng.permutation(np.flatnonzero(out["flag"] == 1)):
        p = np.where(caps > 0, weights, 0)
        d = rng.choice(len(DISTRICTS), p=p / p.sum())
        district[i], caps[d] = d, caps[d] - 1
    slots = rng.permutation(np.repeat(np.arange(len(DISTRICTS)), caps))
    district[district == -1] = slots
    assert (district >= 0).all()
    out["district_id"] = [DISTRICTS[d][0] for d in district]

    q42, q88 = out["mean"].quantile([0.42, 0.88])
    out["tariff"] = np.where(out["mean"] < q42, TARIFFS[0], np.where(out["mean"] > q88, TARIFFS[2], TARIFFS[1]))

    # Public id C-XXXXXX from the contract number; resolve the rare collisions deterministically.
    used, ids = set(), []
    for c in out["contract_no"]:
        n = int(c[-6:], 16)
        while f"C-{n:06X}" in used:
            n = (n + 1) % 0x1000000
        used.add(f"C-{n:06X}")
        ids.append(f"C-{n:06X}")
    out["customer_id"] = ids
    out["meter_id"] = out["contract_no"].map(meter_id)
    assert out["meter_id"].is_unique
    out["first_name"] = rng.choice(FIRST, len(out))
    out["last_name"] = rng.choice(LAST, len(out))
    out["street"] = [f"{rng.choice(STREETS)} {rng.integers(1, 160)} n° {rng.integers(1, 90)}" for _ in range(len(out))]
    return out


def register_connector():
    url = os.getenv("CONNECT_URL", "http://connect:8083")
    cfg = json.load(open("/connect/pg-connector.json"))
    for _ in range(60):
        try:
            r = httpx.put(f"{url}/connectors/{cfg['name']}/config", json=cfg["config"], timeout=10)
            r.raise_for_status()
            print("Debezium connector registered:", r.status_code)
            return
        except httpx.HTTPError as e:
            print("waiting for Kafka Connect…", e)
            time.sleep(3)
    raise SystemExit("Kafka Connect unreachable")


def create_topics():
    admin = AdminClient({"bootstrap.servers": KAFKA})
    want = [NewTopic(TOPIC_READINGS, 3, 1, config={"retention.bytes": str(1 << 30)}), NewTopic(TOPIC_FEEDERS, 1, 1), NewTopic(TOPIC_ALERTS, 1, 1),
            NewTopic("pg.public.customers", 1, 1), NewTopic("pg.public.inspections", 1, 1)]  # pre-created so the stream can subscribe
    existing = admin.list_topics(timeout=20).topics
    missing = [t for t in want if t.topic not in existing]
    if not missing:  # restart: everything already exists, and create_topics rejects an empty list
        return
    for t, f in admin.create_topics(missing).items():
        f.result()
        print("topic created:", t)


def main():
    create_topics()
    conn = wait_pg()
    if conn.execute("SELECT count(*) FROM customers").fetchone()[0] == 0:
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO districts VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING", [d[:4] for d in DISTRICTS])
            c = build_customers()
            cols = ["customer_id", "contract_no", "meter_id", "first_name", "last_name", "street", "district_id", "tariff"]
            with cur.copy(f"COPY customers ({', '.join(cols)}) FROM STDIN") as cp:
                for row in c[cols].itertuples(index=False):
                    cp.write_row(row)
        print("customers seeded:", conn.execute("SELECT count(*) FROM customers").fetchone()[0])
    else:
        print("customers already seeded")
    register_connector()


if __name__ == "__main__":
    main()
