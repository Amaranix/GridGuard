"""Speed layer — one Spark Structured Streaming query over four Kafka topics.

  pg.public.customers / pg.public.inspections (Debezium CDC)
      -> bronze.cdc_events (raw, append) and MERGE into silver.customers,
         silver.identities (the only table holding names) and silver.inspections
  meter-readings -> bronze.meter_readings (append, the master data the batch layer recomputes from)
  feeder-readings -> bronze.feeder_readings (append)

Real-time scoring: the driver keeps the last WINDOW days of every meter in memory. When a
simulated day is complete it runs the shared feature library and the MLflow champion
model, then writes the realtime view gold.speed_scores (only scores that moved) and
publishes alerts to the `fraud-alerts` topic and gold.alerts.
"""
import json
import time
from datetime import date, datetime, timedelta, timezone

import mlflow
import mlflow.spark
import numpy as np
import pandas as pd
from delta.tables import DeltaTable
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F
from pyspark.sql import types as T
from pyspark.sql.window import Window

from gridguard import features as gf
from gridguard.config import (ALERT_SCORE, ALERTS_PER_DAY, CDC_TOPICS, KAFKA, MLFLOW, MODEL_NAME, SALT, SERIES_DAYS, TOPIC_ALERTS, TOPIC_FEEDERS,
                              TOPIC_READINGS, WINDOW, path)
from gridguard.lake import exists, read, spark_session

spark = spark_session("speed")
mlflow.set_tracking_uri(MLFLOW)

CUSTOMER = T.StructType([T.StructField(c, T.StringType()) for c in
                         ["customer_id", "contract_no", "meter_id", "first_name", "last_name", "street", "district_id", "tariff", "updated_at"]])
INSPECTION = T.StructType([T.StructField("id", T.LongType()), T.StructField("customer_id", T.StringType()), T.StructField("planned_at", T.StringType()),
                           T.StructField("outcome", T.StringType()), T.StructField("recorded_at", T.StringType())])


def envelope(row_schema):
    return T.StructType([T.StructField("before", row_schema), T.StructField("after", row_schema), T.StructField("op", T.StringType()), T.StructField("ts_ms", T.LongType())])


HASH = f"substr(sha2(concat('{SALT}', customer_id), 256), 1, 16)"


def merge(df, table, key, update_cols, delete_col="_deleted"):
    """Upsert the latest change per key; delete when the source row was deleted."""
    if not exists(spark, table):
        df.where(~F.col(delete_col)).drop(delete_col).write.format("delta").save(path(table))
        return
    (DeltaTable.forPath(spark, path(table)).alias("t")
     .merge(df.alias("s"), f"t.{key} = s.{key}")
     .whenMatchedDelete(condition=f"s.{delete_col}")
     .whenMatchedUpdate(set={c: f"s.{c}" for c in update_cols})
     .whenNotMatchedInsert(condition=f"NOT s.{delete_col}", values={c: f"s.{c}" for c in [key, *update_cols]})
     .execute())


def latest(df, key):
    w = F.row_number().over(Window.partitionBy(key).orderBy(F.desc("ts_ms")))
    return df.withColumn("_rn", w).where("_rn = 1").drop("_rn")


def apply_cdc(batch):
    now = F.current_timestamp()
    cust = batch.where(F.col("topic") == "pg.public.customers")
    if not cust.isEmpty():
        e = cust.select(F.from_json("v", envelope(CUSTOMER)).alias("e")).select("e.*")
        e = e.select(F.coalesce("after.customer_id", "before.customer_id").alias("customer_id"), "op", "ts_ms", F.to_json("after").alias("payload"),
                     F.when(F.col("op") == "d", F.col("before")).otherwise(F.col("after")).alias("r"))
        (e.select("customer_id", "op", "ts_ms", "payload", F.lit("pg.public.customers").alias("_topic"), now.alias("_ingested_at"))
         .write.format("delta").mode("append").save(path("bronze.cdc_events")))
        cur = latest(e, "customer_id").select(
            F.expr(HASH).alias("customer_hash"), "customer_id", "r.meter_id", "r.district_id", "r.tariff",
            "r.first_name", "r.last_name", "r.street", (F.col("op") == "d").alias("_deleted"), now.alias("updated_at"))
        cur.persist()
        merge(cur.select("customer_hash", "meter_id", "district_id", "tariff", "updated_at", "_deleted"), "silver.customers", "customer_hash",
              ["meter_id", "district_id", "tariff", "updated_at"])
        merge(cur.select("customer_hash", "customer_id", "first_name", "last_name", "street", "district_id", "updated_at", "_deleted"), "silver.identities",
              "customer_hash", ["customer_id", "first_name", "last_name", "street", "district_id", "updated_at"])
        for r in cur.where("_deleted").select("customer_hash").collect():
            STATE.erased.add(r.customer_hash)
        cur.unpersist()

    insp = batch.where(F.col("topic") == "pg.public.inspections")
    if not insp.isEmpty():
        e = insp.select(F.from_json("v", envelope(INSPECTION)).alias("e")).select("e.*")
        e = e.select(F.coalesce("after.id", "before.id").alias("id"), "op", "ts_ms", F.to_json("after").alias("payload"),
                     F.when(F.col("op") == "d", F.col("before")).otherwise(F.col("after")).alias("r"))
        (e.select(F.col("r.customer_id").alias("customer_id"), "op", "ts_ms", "payload", F.lit("pg.public.inspections").alias("_topic"), now.alias("_ingested_at"))
         .write.format("delta").mode("append").save(path("bronze.cdc_events")))
        cur = latest(e, "id").select(
            "id", F.expr(HASH.replace("customer_id", "r.customer_id")).alias("customer_hash"), F.to_timestamp("r.planned_at").alias("planned_at"),
            F.col("r.outcome").alias("outcome"), F.to_timestamp("r.recorded_at").alias("recorded_at"), (F.col("op") == "d").alias("_deleted"))
        merge(cur, "silver.inspections", "id", ["customer_hash", "planned_at", "outcome", "recorded_at"])


class State:
    """Last WINDOW(+margin) days of every customer, in the driver's memory."""

    def __init__(self):
        self.ready = False
        self.erased: set[str] = set()
        self.model, self.version, self.importance = None, None, {}
        self.prev: np.ndarray | None = None
        self.last_model_check = 0.0
        self.scored_through: date | None = None
        self.long: pd.DataFrame | None = None
        self.long_version = None

    def init(self):
        """Start from the batch view: gold.features holds each customer's last WINDOW days as of the
        last batch run; only the days Bronze received since then are read back."""
        if not exists(spark, "silver.customers") or not exists(spark, "gold.features"):
            return
        cust = read(spark, "silver.customers").select("customer_hash", "meter_id", "district_id", "tariff").toPandas()
        g = read(spark, "gold.features").select("customer_hash", "as_of", "window", *gf.LONG).toPandas().set_index("customer_hash")
        if cust.empty or g.empty:
            return
        self.hash = cust["customer_hash"].to_numpy()
        self.district = cust["district_id"].to_numpy()
        self.tariff = cust["tariff"].to_numpy()
        self.row = {m: i for i, m in enumerate(cust["meter_id"])}
        self.width = WINDOW + 7
        self.end = g["as_of"].iloc[0]
        self.M = np.full((len(self.hash), self.width), np.nan, np.float32)
        win = g["window"].reindex(self.hash)
        has = win.notna().to_numpy()
        self.M[has, -WINDOW:] = np.vstack(win[has].to_numpy()).astype(np.float32)
        self.long = g[gf.LONG].reindex(self.hash).fillna(0.0)
        self.long_version = DeltaTable.forPath(spark, path("gold.features")).history(1).select("version").first()[0]
        newer = (read(spark, "bronze.meter_readings")
                 .where((F.col("reading_month") >= self.end.strftime("%Y-%m")) & (F.col("reading_date") > F.lit(self.end)))  # partition pruning
                 .groupBy("meter_id", "reading_date").agg(F.max_by("kwh", "_ingested_at").alias("kwh")).toPandas())
        if len(newer):
            self.add(newer)
        self.ready = True
        print(f"speed state: {len(self.hash)} customers, batch view as of {g['as_of'].iloc[0]}, window now ends {self.end}", flush=True)
        self.refresh_model(force=True)
        if self.model is not None:
            done = self.end - timedelta(days=1) if len(newer) else self.end  # the latest streamed day may be partial
            self.prev = self.score(done)[0]
            self.scored_through = done

    def refresh_model(self, force=False):
        if not force and time.time() - self.last_model_check < 120:
            return
        self.last_model_check = time.time()
        try:
            v = mlflow.MlflowClient().get_model_version_by_alias(MODEL_NAME, "champion")
        except Exception:
            return
        self.refresh_long()
        if v.version != self.version:
            self.model = mlflow.spark.load_model(f"models:/{MODEL_NAME}@champion")
            run = mlflow.get_run(v.run_id)
            self.importance = json.loads(run.data.params.get("importance", "{}")) or {f: 1.0 for f in gf.FEATURES}
            self.version = v.version
            print("speed layer now uses model version", v.version, flush=True)

    def refresh_long(self):
        """Whole-history features come from the latest batch view (gold.features)."""
        if not exists(spark, "gold.features"):
            return
        v = DeltaTable.forPath(spark, path("gold.features")).history(1).select("version").first()[0]
        if v == self.long_version:
            return
        g = read(spark, "gold.features").select("customer_hash", *gf.LONG).toPandas().set_index("customer_hash")
        self.long = g.reindex(self.hash).fillna(0.0)
        self.long_version = v
        print("speed layer reuses gold.features version", v, flush=True)

    def add(self, pdf: pd.DataFrame):
        for day, g in pdf.groupby("reading_date"):
            shift = (day - self.end).days
            if shift > 0:  # roll the window forward
                self.M = np.concatenate([self.M[:, shift:], np.full((len(self.M), min(shift, self.width)), np.nan, np.float32)], 1)[:, -self.width:]
                self.end = day
            col = self.width - 1 - (self.end - day).days
            if col < 0:
                continue
            idx = g["meter_id"].map(self.row)
            ok = idx.notna()
            self.M[idx[ok].astype(int).to_numpy(), col] = g.loc[ok, "kwh"].to_numpy()

    def window(self, as_of):
        stop = self.width - (self.end - as_of).days
        return self.M[:, stop - WINDOW:stop].astype(float)

    def score(self, as_of):
        X = self.window(as_of)
        f = gf.compute(X, self.district)
        for k in gf.LONG:
            f[k] = self.long[k].to_numpy() if self.long is not None else np.zeros(len(X))
        pdf = pd.DataFrame({k: f[k] for k in gf.FEATURES})
        pred = self.model.transform(spark.createDataFrame(pdf)).select(vector_to_array("probability")[1].alias("p")).toPandas()
        return pred["p"].to_numpy(), f, X


STATE = State()


def score_day(as_of):
    scores, f, X = STATE.score(as_of)
    prev = STATE.prev if STATE.prev is not None else scores
    STATE.prev = scores
    live = np.array([h not in STATE.erased for h in STATE.hash])
    moved = live & (np.abs(scores - prev) >= 0.05) & (np.maximum(scores, prev) >= 0.5)
    crossed = live & (scores >= ALERT_SCORE) & (prev < ALERT_SCORE)
    zero_run = live & (f["max_zero_run"] >= 7) & (X[:, -1] == 0) & (np.nan_to_num(X[:, -8]) > 0) & (scores >= 0.5)
    alert_idx = np.flatnonzero(crossed | zero_run)
    alert_idx = alert_idx[np.argsort(-scores[alert_idx])][:ALERTS_PER_DAY]
    idx = np.union1d(np.flatnonzero(moved), alert_idx)
    if len(idx) == 0:
        return 0, 0
    kind, start, dur, mag = gf.anomalies(X[idx])
    now = datetime.now(timezone.utc)
    rows, alerted = [], set(alert_idx.tolist())
    for j, i in enumerate(idx):
        reasons = gf.reasons({k: f[k][i] for k in gf.FEATURES}, STATE.importance, float(scores[i]))
        rows.append({
            "customer_hash": STATE.hash[i], "district_id": STATE.district[i], "tariff": STATE.tariff[i], "score": float(scores[i]),
            "prev_score": float(prev[i]), "reasons": json.dumps(reasons, ensure_ascii=False), "kind": str(kind[j]), "start": int(start[j]),
            "duration": int(dur[j]), "magnitude": float(mag[j]),
            "series": np.round(np.nan_to_num(X[i, -SERIES_DAYS:], nan=-1.0), 3).astype("float32").tolist(),
            "as_of": as_of, "scored_at": now, "model_version": str(STATE.version),
            "alert": bool(i in alerted),
        })
    df = spark.createDataFrame(pd.DataFrame(rows))
    df.drop("alert").write.format("delta").mode("append").save(path("gold.speed_scores"))
    alerts = df.where("alert").select(
        F.concat_ws("-", "customer_hash", F.col("as_of").cast("string")).alias("alert_id"), "customer_hash", "district_id", "score", "prev_score",
        F.get_json_object("reasons", "$[0].label").alias("reason"), "kind", "as_of", "scored_at", "model_version")
    if not alerts.isEmpty():
        alerts.write.format("delta").mode("append").save(path("gold.alerts"))
        (alerts.select(F.col("customer_hash").alias("key"), F.to_json(F.struct("*")).alias("value"))
         .write.format("kafka").option("kafka.bootstrap.servers", KAFKA).option("topic", TOPIC_ALERTS).save())
    return len(idx), len(alert_idx)


def process(batch, batch_id):
    batch.persist()
    apply_cdc(batch)
    now = F.current_timestamp()
    feeders = batch.where(F.col("topic") == TOPIC_FEEDERS)
    if not feeders.isEmpty():
        f = feeders.select(F.from_json("v", "district_id string, tariff string, reading_date date, injected_kwh double").alias("f")).select("f.*")
        f.withColumn("_source", F.lit("kafka")).withColumn("_ingested_at", now).write.format("delta").mode("append").save(path("bronze.feeder_readings"))

    readings = batch.where(F.col("topic") == TOPIC_READINGS)
    if not readings.isEmpty():
        r = (readings.select(F.from_json("v", "meter_id string, reading_date date, kwh double").alias("r")).select("r.*")
             .withColumn("reading_month", F.date_format("reading_date", "yyyy-MM")).withColumn("_source", F.lit("kafka")).withColumn("_ingested_at", now))
        r.write.format("delta").mode("append").partitionBy("reading_month").save(path("bronze.meter_readings"))
        if not STATE.ready:
            STATE.init()
        else:
            STATE.add(r.select("meter_id", "reading_date", "kwh").toPandas())
        if STATE.ready:
            STATE.refresh_model()
            yesterday = STATE.end - timedelta(days=1)
            if STATE.model is not None and STATE.scored_through is None:  # model arrived after start: baseline, no alerts
                STATE.prev, STATE.scored_through = STATE.score(yesterday)[0], yesterday
            # A day is complete once the next one starts arriving: score every completed day once.
            while STATE.model is not None and STATE.scored_through < STATE.end - timedelta(days=1):
                day = STATE.scored_through + timedelta(days=1)
                t0 = time.time()
                n, a = score_day(day)
                STATE.scored_through = day
                print(f"speed: scored {day} in {time.time() - t0:.1f}s, {n} scores moved, {a} alerts", flush=True)
    batch.unpersist()


def main():
    src = (spark.readStream.format("kafka").option("kafka.bootstrap.servers", KAFKA)
           .option("subscribe", ",".join([TOPIC_READINGS, TOPIC_FEEDERS, *CDC_TOPICS]))
           .option("startingOffsets", "earliest").option("maxOffsetsPerTrigger", 150000).option("failOnDataLoss", "false").load())
    q = (src.selectExpr("topic", "CAST(value AS STRING) v")
         .writeStream.foreachBatch(process)
         .option("checkpointLocation", path("_checkpoints.speed"))
         .trigger(processingTime="3 seconds").start())
    print("speed layer started", flush=True)
    q.awaitTermination()


if __name__ == "__main__":
    main()
