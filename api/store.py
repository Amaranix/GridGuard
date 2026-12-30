"""In-memory serving views, refreshed from the lakehouse (delta-rs, no Spark) and PostgreSQL.

Lambda serving layer: a customer's current risk is the batch view (gold.risk_scores)
unless the speed layer has scored them since (gold.speed_scores, newer as_of).
"""
import json
import threading
import time
from collections import deque
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import psycopg
from confluent_kafka import Consumer, TopicPartition
from deltalake import DeltaTable

from gridguard.config import DELTA_STORAGE, KAFKA, PG_DSN, TOPIC_ALERTS, TOPIC_READINGS, path
from gridguard.geo import DISTRICTS

FR_MONTHS = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov.", "Déc."]
TABLES = ["bronze.meter_readings", "bronze.feeder_readings", "bronze.cdc_events", "bronze.sgcc_labels", "silver.readings", "silver.quarantine",
          "silver.customers", "silver.identities", "silver.inspections", "silver.labels", "silver.feeder_daily", "gold.features",
          "gold.risk_scores", "gold.speed_scores", "gold.alerts", "gold.loss_cube", "gold.network_daily"]


def table(name):
    try:
        return DeltaTable(path(name, "s3"), storage_options=DELTA_STORAGE)
    except Exception:
        return None


def rows(dt):
    return int(sum(a["num_records"] or 0 for a in dt.get_add_actions(flatten=True).to_pylist()))


def level(score):
    return "rouge" if score >= 0.9 else "orange" if score >= 0.8 else "jaune" if score >= 0.7 else "vert"


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        self.versions: dict[str, int] = {}
        self.risk = pd.DataFrame()
        self.series = np.zeros((0, 180), np.float32)
        self.ident = pd.DataFrame(columns=["customer_hash", "customer_id", "first_name", "last_name", "street"])
        self.cube = pd.DataFrame()
        self.network = pd.DataFrame()
        self.counts: dict[str, int] = {}
        self.table_meta: dict[str, dict] = {}
        self.alerts: deque = deque(maxlen=300)
        self.alert_seq = 0
        self.eps = 0.0
        self.model: dict = {}
        self.meta_at = 0.0
        self.ready = False

    # ---------- lakehouse ----------
    def changed(self, name):
        dt = table(name)
        if dt is None:
            return None
        v = dt.version()
        if self.versions.get(name) == v:
            return None
        self.versions[name] = v
        return dt

    def refresh_lake(self):
        dt = self.changed("silver.identities")
        if dt is not None:
            self.ident = dt.to_pandas(columns=["customer_hash", "customer_id", "first_name", "last_name", "street"])
        batch_dt, speed_dt = self.changed("gold.risk_scores"), self.changed("gold.speed_scores")
        if batch_dt is not None or speed_dt is not None:
            cols = ["customer_hash", "district_id", "tariff", "score", "kind", "start", "duration", "magnitude", "series", "reasons", "as_of", "model_version"]
            b = (batch_dt or table("gold.risk_scores"))
            if b is not None:
                risk = b.to_pandas(columns=cols).assign(source="batch")
                s = speed_dt or table("gold.speed_scores")
                if s is not None:
                    # Only the last 30 scored days: older realtime rows are superseded or fall back to the batch view.
                    ds = s.to_pyarrow_dataset()
                    latest = pc.max(ds.to_table(columns=["as_of"])["as_of"]).as_py()
                    flt = pc.field("as_of") >= pa.scalar(latest - timedelta(days=30)) if latest else None
                    sp = (ds.to_table(columns=cols + ["scored_at"], filter=flt).to_pandas()
                          .sort_values("scored_at").drop_duplicates("customer_hash", keep="last").drop(columns="scored_at"))
                    sp = sp[sp["as_of"] > risk["as_of"].max()].assign(source="speed")
                    risk = pd.concat([risk[~risk["customer_hash"].isin(sp["customer_hash"])], sp], ignore_index=True)
                risk = risk.sort_values("score", ascending=False).reset_index(drop=True)
                # 180-day series as one float32 matrix (row = risk index): ~30 MB instead of ~400 MB of Python lists.
                series = np.vstack(risk.pop("series").to_numpy()).astype(np.float32)
                self.series, self.risk = series, risk
        dt = self.changed("gold.loss_cube")
        if dt is not None:
            self.cube = dt.to_pandas()
        dt = self.changed("gold.network_daily")
        if dt is not None:
            self.network = dt.to_pandas().sort_values("reading_date").tail(90)
        if time.time() - self.meta_at < 30:  # volumes and schemas: every 30 s is plenty, and cheaper on many-file tables
            self.ready = len(self.risk) > 0
            return
        self.meta_at = time.time()
        for name in TABLES:
            dt = table(name)
            if dt is not None:
                v = dt.version()
                if self.table_meta.get(name, {}).get("version") != v:
                    self.table_meta[name] = {"version": v, "rows": rows(dt), "schema": [(f.name, getattr(f.type, "type", type(f.type).__name__.replace("Type", "").lower())) for f in dt.schema().fields],
                                             "updated": datetime.fromtimestamp(dt.history(1)[0]["timestamp"] / 1000, timezone.utc).isoformat()}
        self.ready = len(self.risk) > 0

    # ---------- model ----------
    def refresh_model(self, mlflow_url):
        import httpx
        try:
            v = httpx.get(f"{mlflow_url}/api/2.0/mlflow/registered-models/alias", params={"name": "gridguard-fraud", "alias": "champion"}, timeout=5).json()["model_version"]
            run = httpx.get(f"{mlflow_url}/api/2.0/mlflow/runs/get", params={"run_id": v["run_id"]}, timeout=5).json()["run"]
            metrics = {m["key"]: m["value"] for m in run["data"].get("metrics", [])}
            params = {p["key"]: p["value"] for p in run["data"].get("params", [])}
            self.model = {"version": v["version"], "algorithm": params.get("algorithm"), "as_of": params.get("as_of"), **metrics}
        except Exception:
            pass

    # ---------- Kafka ----------
    def follow_kafka(self):
        c = Consumer({"bootstrap.servers": KAFKA, "group.id": f"gridguard-api-{int(time.time())}", "auto.offset.reset": "earliest", "enable.auto.commit": False})
        c.subscribe([TOPIC_ALERTS])
        probe = Consumer({"bootstrap.servers": KAFKA, "group.id": "gridguard-api-probe"})
        samples: deque = deque(maxlen=13)  # (time, total offset) every 3 s: rate over ~36 s, smooths the simulator's daily bursts
        last_t = 0.0
        while True:
            msg = c.poll(1.0)
            if msg is not None and not msg.error():
                a = json.loads(msg.value())
                with self.lock:
                    self.alert_seq += 1
                    a["seq"] = self.alert_seq
                    a["at"] = int(datetime.fromisoformat(a["scored_at"]).timestamp() * 1000) if isinstance(a.get("scored_at"), str) else int(time.time() * 1000)
                    self.alerts.appendleft(a)
            if time.time() - last_t >= 3:
                try:
                    meta = probe.list_topics(TOPIC_READINGS, timeout=5).topics[TOPIC_READINGS].partitions
                    total = sum(probe.get_watermark_offsets(TopicPartition(TOPIC_READINGS, p), timeout=5)[1] for p in meta)
                    now = time.time()
                    samples.append((now, total))
                    if len(samples) > 1:
                        self.eps = (samples[-1][1] - samples[0][1]) / (samples[-1][0] - samples[0][0])
                    last_t = now
                except Exception:
                    last_t = time.time()

    # ---------- PostgreSQL ----------
    @staticmethod
    def pg():
        return psycopg.connect(PG_DSN, autocommit=True)

    def inspections(self):
        with self.pg() as c:
            rows_ = c.execute("SELECT customer_id, planned_at, outcome FROM inspections ORDER BY planned_at").fetchall()
        planned = {r[0]: int(r[1].timestamp() * 1000) for r in rows_}
        results = {r[0]: r[2] for r in rows_ if r[2]}
        return planned, results

    def erased(self):
        with self.pg() as c:
            return {r[0]: int(r[1].timestamp() * 1000) for r in c.execute("SELECT customer_id, requested_at FROM rgpd_requests").fetchall()}

    def expectations(self):
        with self.pg() as c:
            run = c.execute("SELECT run_id, run_at FROM dq_results ORDER BY run_at DESC LIMIT 1").fetchone()
            if not run:
                return [], None
            rs = c.execute("SELECT expectation, table_name, column_name, severity, success, unexpected, element_count FROM dq_results WHERE run_id = %s", (run[0],)).fetchall()
        out = []
        for exp, t, col, sev, ok, unexp, cnt in rs:
            pct = 100.0 if not cnt else max(0.0, 100 * (1 - unexp / cnt))
            out.append({"name": exp, "table": t, "column": col, "passPct": round(pct if not (not ok and pct == 100) else 0.0, 2), "rejected": unexp, "severity": sev, "success": ok})
        return out, run[1].isoformat()

    # ---------- views for the UI ----------
    def id_maps(self):
        ident = self.ident
        return dict(zip(ident["customer_hash"], ident["customer_id"])), dict(zip(ident["customer_id"], ident["customer_hash"]))

    def as_of(self) -> date | None:
        return None if self.risk.empty else self.risk["as_of"].max()

    def complete_months(self):
        """Months of the cube in order, dropping a last month that is still mostly empty (the stream just entered it)."""
        tot = self.cube[self.cube["grouping_level"] == 5].dropna(subset=["month"]).sort_values("month")
        months = tot["month"].tolist()
        inj = tot["injected_mwh"].tolist()
        if len(months) > 1 and inj[-1] < 0.6 * inj[-2]:
            months = months[:-1]
        return months

    def district_loss(self):
        c = self.cube
        if c.empty:
            return {}, None
        cur = self.complete_months()[-1]
        latest = c[(c["grouping_level"] == 1) & (c["month"] == cur)]
        return dict(zip(latest["district_id"], latest["loss_pct"])), cur

    def cube_cells(self):
        """The last 12 complete months at the finest grain (the simulator runs time forward past the dataset)."""
        c = self.cube
        if c.empty:
            return [], []
        months = self.complete_months()[-12:]
        fine = c[(c["grouping_level"] == 0) & c["month"].isin(months)]
        idx = {m: i for i, m in enumerate(months)}
        cells = [{"district": r.district_id, "month": idx[r.month], "tariff": r.tariff, "lossPct": float(r.loss_pct), "injectedMWh": float(r.injected_mwh),
                  "lostMWh": float(r.lost_mwh), "lostDH": float(r.lost_dh)} for r in fine.itertuples()]
        labels = [f"{FR_MONTHS[int(m[5:]) - 1]} {m[:4]}" if i == 0 or m.endswith("-01") else FR_MONTHS[int(m[5:]) - 1] for i, m in enumerate(months)]
        return cells, labels

    def customer_row(self, r, id_of):
        return {"id": id_of.get(r.customer_hash), "district": r.district_id, "tariff": r.tariff, "score": round(float(r.score), 2), "kind": r.kind,
                "start": int(r.start), "duration": int(r.duration), "magnitude": float(r.magnitude), "reasons": json.loads(r.reasons), "source": r.source}


def expected_profile(series: np.ndarray, start: int, as_of: date) -> np.ndarray:
    """What the customer would have consumed: their pre-anomaly level x their own weekday pattern."""
    s = np.where(series < 0, np.nan, series)
    pre = s[:max(start, 14)]
    pre = pre[~np.isnan(pre) & (pre > 0)]
    lvl = np.median(pre[-60:]) if len(pre) >= 7 else np.nanmedian(s[s > 0]) if np.any(s > 0) else 0.0
    days = [as_of - timedelta(days=len(s) - 1 - i) for i in range(len(s))]
    dow = np.array([d.weekday() for d in days])
    factor = np.ones(7)
    base = s[:max(start, 14)]
    for k in range(7):
        v = base[(dow[:len(base)] == k) & ~np.isnan(base) & (base > 0)]
        if len(v) >= 3 and lvl > 0:
            factor[k] = np.clip(np.median(v) / lvl, 0.7, 1.3)
    return lvl * factor[dow]


STORE = Store()
