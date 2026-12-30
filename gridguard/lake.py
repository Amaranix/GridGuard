"""Spark session wired to Delta Lake on MinIO (S3A), plus small helpers for the medallion tables."""
import os

from .config import S3_ENDPOINT, S3_KEY, S3_SECRET, path


def spark_session(app: str):
    from pyspark.sql import SparkSession

    b = (
        SparkSession.builder.appName(f"gridguard-{app}")
        .master(os.getenv("SPARK_MASTER", "local[4]"))
        .config("spark.driver.memory", os.getenv("SPARK_DRIVER_MEMORY", "2g"))
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        .config("spark.hadoop.fs.s3a.endpoint", S3_ENDPOINT)
        .config("spark.hadoop.fs.s3a.access.key", S3_KEY)
        .config("spark.hadoop.fs.s3a.secret.key", S3_SECRET)
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", "false")
        .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
        .config("spark.sql.shuffle.partitions", os.getenv("SHUFFLE_PARTITIONS", "16"))
        .config("spark.sql.execution.arrow.pyspark.enabled", "true")
        .config("spark.sql.session.timeZone", "Africa/Casablanca")
        # RGPD erasure needs VACUUM ... RETAIN 0 HOURS (see jobs/erase.py).
        .config("spark.databricks.delta.retentionDurationCheck.enabled", "false")
        .config("spark.ui.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
    )
    spark = b.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def exists(spark, table: str) -> bool:
    from delta.tables import DeltaTable

    return DeltaTable.isDeltaTable(spark, path(table))


def read(spark, table: str):
    return spark.read.format("delta").load(path(table))


def write(df, table: str, mode: str = "overwrite", partition_by: list[str] | None = None):
    w = df.write.format("delta").mode(mode).option("overwriteSchema", "true" if mode == "overwrite" else "false")
    if partition_by:
        w = w.partitionBy(*partition_by)
    w.save(path(table))
