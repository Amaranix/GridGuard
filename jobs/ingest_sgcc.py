"""Batch layer, step 1 — SGCC history (landing zone) -> Bronze.

Writes three Bronze tables, all append-only master data:
  bronze.meter_readings  one row per meter and day (the same table the speed layer appends to)
  bronze.feeder_readings energy injected per district, tariff and day (synthetic feeder meters)
  bronze.sgcc_labels     historical inspection outcomes (SGCC FLAG)
The last STREAM_DAYS days are held back: the simulator replays them live through Kafka.
"""
import sys

from pyspark.sql import functions as F

from gridguard.config import BATCH_END, BUCKET, PG_JDBC, PG_PASSWORD, PG_USER, SHIFT_DAYS, TECH_LOSS, THEFT_MIN, THEFT_SPAN
from gridguard.lake import spark_session, write

KWH_MAX = 500.0  # same bound as the Silver quality gate

SRC = f"s3a://{BUCKET}/landing/sgcc/data.csv"


def main():
    spark = spark_session("ingest-sgcc")
    spark.conf.set("spark.sql.files.maxPartitionBytes", str(16 * 1024 * 1024))
    raw = spark.read.option("header", True).option("inferSchema", False).csv(SRC).dropDuplicates(["CONS_NO"])
    date_cols = [c for c in raw.columns if c not in ("CONS_NO", "FLAG")]
    now = F.current_timestamp()

    labels = raw.select(
        F.col("CONS_NO").alias("contract_no"),
        F.concat(F.lit("CPT-"), F.upper(F.substring("CONS_NO", 1, 10))).alias("meter_id"),
        F.col("FLAG").cast("int").alias("flag"),
        now.alias("_ingested_at"),
        F.lit("sgcc").alias("_source"),
    )
    only_feeders = sys.argv[1:] == ["feeders"]  # rebuild the synthetic feeders only
    if not only_feeders:
        write(labels, "bronze.sgcc_labels")

    long = (
        raw.select("CONS_NO", *[F.col(f"`{c}`").cast("double").alias(c.replace("/", "_")) for c in date_cols])
        .unpivot(["CONS_NO"], [c.replace("/", "_") for c in date_cols], "raw_date", "kwh")
        .withColumn("reading_date", F.date_add(F.to_date("raw_date", "yyyy_M_d"), SHIFT_DAYS))
        .where(F.col("reading_date") <= F.lit(BATCH_END))
        .drop("raw_date")
    )
    long.persist()

    readings = long.where(F.col("kwh").isNotNull()).select(
        F.concat(F.lit("CPT-"), F.upper(F.substring("CONS_NO", 1, 10))).alias("meter_id"),
        "reading_date",
        "kwh",
        F.date_format("reading_date", "yyyy-MM").alias("reading_month"),
        F.lit("sgcc-batch").alias("_source"),
        now.alias("_ingested_at"),
    )
    if not only_feeders:
        write(readings, "bronze.meter_readings", partition_by=["reading_month"])

    # Synthetic feeder meters: real consumption (fraudsters' hidden share added back) + technical losses.
    # Only days with a valid reading count: a missing day is a meter not yet installed or not read.
    customers = (
        spark.read.format("jdbc")
        .option("url", PG_JDBC).option("user", PG_USER).option("password", PG_PASSWORD)
        .option("dbtable", "(SELECT contract_no, district_id, tariff FROM customers) c")
        .load()
    )
    flags = labels.select("contract_no", "flag")
    baseline = long.where("kwh > 0").groupBy("CONS_NO").agg(F.percentile_approx("kwh", 0.5).alias("baseline"))
    ratio = F.lit(THEFT_MIN) + F.lit(THEFT_SPAN) * F.conv(F.substring("CONS_NO", 1, 8), 16, 10).cast("double") / F.lit(0xFFFFFFFF)  # = config.theft_ratio
    metered = F.col("kwh")
    true_kwh = F.when(
        F.col("flag") == 1,
        F.when(metered > 0, metered).otherwise(F.col("baseline")) / (F.lit(1) - ratio),
    ).otherwise(metered)
    feeders = (
        long.where(F.col("kwh").between(0, KWH_MAX))
        .join(baseline, "CONS_NO", "left")
        .withColumn("baseline", F.coalesce("baseline", F.lit(1.0)))
        .join(flags.withColumnRenamed("contract_no", "CONS_NO"), "CONS_NO")
        .join(F.broadcast(customers.withColumnRenamed("contract_no", "CONS_NO")), "CONS_NO")
        .groupBy("district_id", "tariff", "reading_date")
        .agg((F.sum(true_kwh) * (1 + TECH_LOSS)).alias("injected_kwh"))
        .withColumn("_source", F.lit("sgcc-batch"))
        .withColumn("_ingested_at", now)
    )
    write(feeders, "bronze.feeder_readings")
    long.unpersist()
    print("bronze ok:", spark.read.format("delta").load(f"s3a://{BUCKET}/bronze/meter_readings").count(), "readings")


if __name__ == "__main__":
    main()
