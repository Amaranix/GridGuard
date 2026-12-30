"""Batch layer, step 2 — Bronze -> Silver, behind a Great Expectations quality gate.

Lambda: the batch layer recomputes Silver from the whole immutable Bronze master data
(SGCC history + everything the speed layer appended from Kafka), so any speed-layer
approximation is corrected at the next run.
  silver.readings     clean daily kWh per pseudonymised customer (customer_hash)
  silver.quarantine   rejected rows, with the rule they broke
  silver.feeder_daily injected energy per district, tariff and day
  silver.labels       historical inspection outcomes per customer_hash
silver.customers / silver.identities / silver.inspections are maintained by the CDC
stream (jobs/streaming.py) and only validated here.
"""
import sys
import uuid
from datetime import datetime, timezone

import great_expectations as gx
import great_expectations.expectations as gxe
import psycopg
from pyspark.sql import functions as F

from gridguard.config import PG_DSN
from gridguard.lake import read, spark_session, write

KWH_MAX = 500.0

READINGS_SUITE = [
    ("bloquante", "meter_id", gxe.ExpectColumnValuesToNotBeNull(column="meter_id")),
    ("bloquante", "reading_date", gxe.ExpectColumnValuesToNotBeNull(column="reading_date")),
    ("bloquante", "kwh (0 à 500)", gxe.ExpectColumnValuesToBeBetween(column="kwh", min_value=0, max_value=KWH_MAX)),
    # Kafka delivers at least once and the simulator may replay days: duplicates are expected in Bronze,
    # measured here, and removed below (latest ingested value wins), so Silver is unique by construction.
    ("alerte", "meter_id, reading_date (doublons dédoublonnés)", gxe.ExpectCompoundColumnsToBeUnique(column_list=["meter_id", "reading_date"])),
    ("alerte", "customer_hash (compteur connu)", gxe.ExpectColumnValuesToNotBeNull(column="customer_hash")),
    ("alerte", "kwh moyen (3 à 25)", gxe.ExpectColumnMeanToBeBetween(column="kwh", min_value=3, max_value=25)),
]
CUSTOMERS_SUITE = [
    ("bloquante", "customer_id ^C-[0-9A-F]{6}$", gxe.ExpectColumnValuesToMatchRegex(column="customer_id", regex=r"^C-[0-9A-F]{6}$")),
    ("bloquante", "customer_hash", gxe.ExpectColumnValuesToBeUnique(column="customer_hash")),
    ("alerte", "tariff", gxe.ExpectColumnValuesToBeInSet(column="tariff", value_set=["Résidentiel social", "Résidentiel", "Professionnel"])),
    ("alerte", "nombre de clients (40 000 à 45 000)", gxe.ExpectTableRowCountToBeBetween(min_value=40000, max_value=45000)),
]


def validate(context, df, name, suite_def):
    asset = context.data_sources.get("lake").add_dataframe_asset(name=name)
    batch = asset.add_batch_definition_whole_dataframe("lot").get_batch(batch_parameters={"dataframe": df})
    suite = context.suites.add(gx.ExpectationSuite(name=name))
    for _, _, e in suite_def:
        suite.add_expectation(e)
    res = batch.validate(suite)
    def key(cfg):  # GX does not return results in insertion order: match on type + column(s)
        kw = cfg.kwargs
        return cfg.type, str(kw.get("column") or kw.get("column_list") or "")

    by_key = {key(r.expectation_config): r for r in res.results}
    rows = []
    for severity, column, e in suite_def:
        r = by_key[key(e.configuration)]
        unexpected = int(r.result.get("unexpected_count") or 0)
        count = int(r.result.get("element_count") or r.result.get("observed_value") or 0) if r.result else 0
        rows.append((r.expectation_config.type, column, severity, bool(r.success), unexpected, count))
        print(f"  {'PASS' if r.success else 'FAIL'} {name}.{column} unexpected={unexpected}")
    return rows


def main():
    spark = spark_session("silver")
    context = gx.get_context(mode="ephemeral")
    context.data_sources.add_spark(name="lake")
    run_id, run_at = uuid.uuid4().hex[:12], datetime.now(timezone.utc)
    if sys.argv[1:] == ["feeders"]:  # rebuild silver.feeder_daily only
        write(read(spark, "bronze.feeder_readings").groupBy("district_id", "tariff", "reading_date").agg(F.max_by("injected_kwh", "_ingested_at").alias("injected_kwh")), "silver.feeder_daily")
        return

    customers = read(spark, "silver.customers")
    identities = read(spark, "silver.identities")
    results = [("silver.customers", r) for r in validate(context, customers.join(identities.select("customer_hash", "customer_id"), "customer_hash"), "silver_customers", CUSTOMERS_SUITE)]

    bronze = read(spark, "bronze.meter_readings")
    cand = bronze.join(F.broadcast(customers.select("meter_id", "customer_hash")), "meter_id", "left")
    results += [("silver.readings", r) for r in validate(context, cand, "silver_readings", READINGS_SUITE)]

    reason = (
        F.when(F.col("meter_id").isNull() | F.col("reading_date").isNull(), "clé manquante")
        .when(F.col("kwh").isNull() | (F.col("kwh") < 0) | (F.col("kwh") > KWH_MAX), "kwh hors plage")
        .when(F.col("customer_hash").isNull(), "compteur inconnu")
    )
    tagged = cand.withColumn("reason", reason)
    write(tagged.where(F.col("reason").isNotNull()).select("meter_id", "reading_date", "kwh", "reason", "_source", "_ingested_at"), "silver.quarantine")
    readings = (
        tagged.where(F.col("reason").isNull())
        .groupBy("customer_hash", "reading_date")  # duplicates: keep the latest ingested value
        .agg(F.max_by("kwh", "_ingested_at").alias("kwh"))
        .withColumn("reading_month", F.date_format("reading_date", "yyyy-MM"))
    )
    write(readings, "silver.readings", partition_by=["reading_month"])

    feeders = read(spark, "bronze.feeder_readings").groupBy("district_id", "tariff", "reading_date").agg(F.max_by("injected_kwh", "_ingested_at").alias("injected_kwh"))
    write(feeders, "silver.feeder_daily")

    labels = read(spark, "bronze.sgcc_labels").join(customers.select("meter_id", "customer_hash"), "meter_id").select("customer_hash", "flag")
    write(labels, "silver.labels")

    with psycopg.connect(PG_DSN) as conn:
        conn.cursor().executemany(
            "INSERT INTO dq_results VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
            [(run_id, run_at, t, exp, col, sev, ok, unexp, cnt) for t, (exp, col, sev, ok, unexp, cnt) in results],
        )
    blocking = [r for t, r in results if r[2] == "bloquante" and not r[3] and r[5] and r[4] / r[5] > 0.05]
    print("silver ok:", read(spark, "silver.readings").count(), "readings,", read(spark, "silver.quarantine").count(), "quarantined")
    if blocking:  # more than 5 % of a lot breaking a blocking rule stops the pipeline
        sys.exit(f"quality gate failed: {blocking}")


if __name__ == "__main__":
    main()
