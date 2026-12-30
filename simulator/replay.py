"""Smart-meter and feeder simulator (the live source of the speed layer).

1. Replays the last STREAM_DAYS days of SGCC, which the batch bootstrap held back,
   one simulated day every DAY_SECONDS seconds, to the `meter-readings` topic.
2. Then keeps going past the dataset: each new day repeats the same weekday a year
   earlier with noise, and some customers start new frauds (zeros, drops, flat lines),
   so alerts keep arriving during a live demo.

It also publishes one synthetic feeder reading per district and tariff and day
(`feeder-readings`): the energy injected into the network, which is what makes
losses (injected - billed) measurable.
"""
import json
import os
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
import psycopg
from confluent_kafka import Producer
from deltalake import DeltaTable

from gridguard.config import DELTA_STORAGE, KAFKA, PG_DSN, SGCC_LAST, SHIFT_DAYS, STREAM_DAYS, TECH_LOSS, TOPIC_FEEDERS, TOPIC_READINGS, path, theft_ratio

DAY_SECONDS = float(os.getenv("DAY_SECONDS", "20"))
CSV = "/data/raw/data.csv"
rng = np.random.default_rng(int(os.getenv("SIM_SEED", "11")))


def load():
    # Only the last year is needed (replay window + "same weekday a year earlier"): read just those columns.
    header = pd.read_csv(CSV, nrows=0).columns
    dates = pd.to_datetime(header[2:], format="%Y/%m/%d")
    order = np.argsort(dates.values)[-365:]
    cols = ["CONS_NO", "FLAG", *header[2:][order]]
    df = pd.read_csv(CSV, usecols=cols, dtype={c: "float32" for c in cols[2:]})[cols].drop_duplicates("CONS_NO")
    X = df.iloc[:, 2:].to_numpy(np.float32)
    days = [d.date() + timedelta(days=SHIFT_DAYS) for d in dates[order]]
    with psycopg.connect(PG_DSN) as c:
        ref = pd.DataFrame(c.execute("SELECT contract_no, meter_id, district_id, tariff FROM customers").fetchall(),
                           columns=["contract_no", "meter_id", "district_id", "tariff"])
    meta = df[["CONS_NO", "FLAG"]].rename(columns={"CONS_NO": "contract_no", "FLAG": "flag"}).reset_index(drop=True)
    keep = meta["contract_no"].isin(ref["contract_no"]).to_numpy()
    meta = meta[keep].merge(ref, on="contract_no", how="left")
    X = X[keep]
    pos = np.where(X > 0, X, np.nan)
    meta["baseline"] = np.nan_to_num(np.nanmedian(pos, 1), nan=1.0)
    meta["ratio"] = [theft_ratio(c) if f else 0.0 for c, f in zip(meta["contract_no"], meta["flag"])]
    return meta, X, days


def last_published():
    """Latest day already in Bronze (the lake is the source of truth), so a restarted simulator resumes
    where the platform stands instead of replaying from the start."""
    try:
        dt = DeltaTable(path("bronze.meter_readings", "s3"), storage_options=DELTA_STORAGE)
    except Exception:
        return None
    month = max(p["reading_month"] for p in dt.partitions())
    days = dt.to_pyarrow_table(columns=["reading_date"], partitions=[("reading_month", "=", month)])["reading_date"]
    return max(days.to_pylist()) if len(days) else None


def true_kwh(kwh, meta):
    """Real consumption behind each valid reading (simulation ground truth, same rule as the batch ingest).
    Missing or out-of-range readings count for nothing on either side of the balance."""
    valid = ~np.isnan(kwh) & (kwh <= 500)
    metered = np.where(valid, kwh, 0.0)
    fraud = meta["ratio"].to_numpy() > 0
    stolen_base = np.where(metered > 0, metered, meta["baseline"].to_numpy())
    return np.where(valid, np.where(fraud, stolen_base / (1 - meta["ratio"].to_numpy()), metered), 0.0)


def main():
    meta, X, days = load()
    n = len(meta)
    print(f"simulator: {n} meters, replaying {days[-STREAM_DAYS]} → {days[-1]} then continuing, {DAY_SECONDS}s per day", flush=True)
    p = Producer({"bootstrap.servers": KAFKA, "linger.ms": 50, "batch.num.messages": 10000, "compression.type": "lz4", "queue.buffering.max.messages": 200000})
    meters = meta["meter_id"].to_numpy()
    groups = meta.groupby(["district_id", "tariff"]).indices
    history = X[:, -365:].copy()  # rolling year used to invent days past the dataset
    anomaly_left = np.zeros(n, int)
    anomaly_kind = np.zeros(n, int)  # 0 none, 1 zeros, 2 drop, 3 flat
    flat_value = np.zeros(n)
    flags = meta["flag"].to_numpy() == 1

    def active():
        """Meters still in the customer base: an erased (RGPD) or terminated customer stops sending."""
        with psycopg.connect(PG_DSN) as c:
            live = {r[0] for r in c.execute("SELECT meter_id FROM customers")}
        return np.array([m in live for m in meters])

    def emit(day, kwh):
        ts = datetime.now(timezone.utc).isoformat()
        iso = day.isoformat()
        kwh = np.where(active(), kwh, np.nan)
        for i in np.flatnonzero(~np.isnan(kwh)):
            p.produce(TOPIC_READINGS, key=meters[i], value=json.dumps({"meter_id": meters[i], "reading_date": iso, "kwh": round(float(kwh[i]), 3), "emitted_at": ts}))
            if i % 5000 == 0:
                p.poll(0)
        real = true_kwh(kwh, meta) * (1 + TECH_LOSS)
        for (district, tariff), idx in groups.items():
            p.produce(TOPIC_FEEDERS, key=district, value=json.dumps({"district_id": district, "tariff": tariff, "reading_date": iso, "injected_kwh": round(float(real[idx].sum()), 2), "emitted_at": ts}))
        p.flush()

    resume = last_published()
    if resume:
        print("resuming after", resume, flush=True)

    # 1. Replay the held-back days.
    for k in range(STREAM_DAYS, 0, -1):
        if resume and days[-k] <= resume:
            continue
        t0 = time.time()
        emit(days[-k], X[:, -k])
        print("replayed", days[-k], flush=True)
        time.sleep(max(0, DAY_SECONDS - (time.time() - t0)))

    # 2. Continue past the dataset.
    day = days[-1]
    while True:
        t0 = time.time()
        day += timedelta(days=1)
        ref = history[:, 1]  # same weekday, one year (364 days) earlier
        fallback = np.nanmedian(history[:, -28:], 1)
        kwh = np.where(np.isnan(ref), fallback, ref) * rng.normal(1, 0.08, n)
        kwh = np.where(rng.random(n) < 0.01, np.nan, np.maximum(kwh, 0))  # 1 % of readings lost
        start = (anomaly_left == 0) & (rng.random(n) < np.where(flags, 1 / 120, 1 / 6000))
        kinds = rng.integers(1, 4, n)
        anomaly_kind = np.where(start, kinds, anomaly_kind)
        anomaly_left = np.where(start, rng.integers(8, 40, n), anomaly_left)
        flat_value = np.where(start, np.nan_to_num(fallback) * 0.55, flat_value)
        on = anomaly_left > 0
        kwh = np.where(on & (anomaly_kind == 1), 0.0, kwh)
        kwh = np.where(on & (anomaly_kind == 2), kwh * 0.35, kwh)
        kwh = np.where(on & (anomaly_kind == 3), flat_value, kwh)
        anomaly_left = np.maximum(anomaly_left - 1, 0)
        history = np.concatenate([history[:, 1:], kwh[:, None]], 1)
        if resume and day <= resume:  # already published before a restart: advance silently
            continue
        emit(day, np.round(kwh, 3))
        print("live day", day, "new anomalies:", int(start.sum()), flush=True)
        time.sleep(max(0, DAY_SECONDS - (time.time() - t0)))


if __name__ == "__main__":
    assert SGCC_LAST.isoformat() == "2016-10-31"
    main()
