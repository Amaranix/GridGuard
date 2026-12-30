"""Lakehouse maintenance — compact the small files the speed layer writes, then drop unreferenced files.

The stream appends a small file to Bronze every few seconds; OPTIMIZE rewrites them into large
files (it only conflicts with deletes, so the stream keeps appending meanwhile). VACUUM keeps a
week of history for time travel (the RGPD erasure job purges with zero retention on its own).
"""
from gridguard.config import path
from gridguard.lake import exists, spark_session

TABLES = ["bronze.meter_readings", "bronze.feeder_readings", "bronze.cdc_events", "gold.speed_scores", "gold.alerts"]


def main():
    spark = spark_session("maintenance")
    for t in TABLES:
        if exists(spark, t):
            m = spark.sql(f"OPTIMIZE delta.`{path(t)}`").select("metrics.numFilesAdded", "metrics.numFilesRemoved").first()
            spark.sql(f"VACUUM delta.`{path(t)}` RETAIN 168 HOURS")
            print(f"{t}: {m[1]} files compacted into {m[0]}", flush=True)


if __name__ == "__main__":
    main()
