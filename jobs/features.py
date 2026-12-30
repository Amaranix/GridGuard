"""Batch layer, step 3 — Silver -> gold.features.

For every customer, gathers the whole history of daily readings into one array and runs the
shared feature library (gridguard.features) on it through mapInPandas: the last WINDOW days
give the short-term features (the exact code the speed layer runs on its in-memory window),
the whole history gives the long-term profile the speed layer reuses from this table.
"""
import sys
from datetime import date

import numpy as np
import pandas as pd
from pyspark.sql import functions as F
from pyspark.sql import types as T

from gridguard import features as gf
from gridguard.config import FIRST_DAY, SERIES_DAYS, WINDOW
from gridguard.lake import read, spark_session, write

OUT = T.StructType(
    [T.StructField("customer_hash", T.StringType()), T.StructField("district_id", T.StringType()), T.StructField("tariff", T.StringType())]
    + [T.StructField(f, T.DoubleType()) for f in gf.FEATURES if f != "gap_district"]
    + [
        T.StructField("kind", T.StringType()),
        T.StructField("start", T.IntegerType()),
        T.StructField("duration", T.IntegerType()),
        T.StructField("magnitude", T.DoubleType()),
        T.StructField("series", T.ArrayType(T.FloatType())),
        T.StructField("window", T.ArrayType(T.FloatType())),  # last WINDOW days, NaN = missing: the speed layer starts from it
    ]
)


BUCKETS = 96  # ~440 customers per pandas group: bounded memory per Python worker


def _compute(pdf: pd.DataFrame, days: int) -> pd.DataFrame:
    """One bucket of customers, long format (customer_hash, i, kwh) -> one feature row per customer."""
    cust = pdf.drop_duplicates("customer_hash")[["customer_hash", "district_id", "tariff"]].reset_index(drop=True)
    row = pd.Series(np.arange(len(cust)), index=cust["customer_hash"])
    H = np.full((len(cust), days), np.nan, np.float32)
    ok = pdf["i"].notna()
    H[row[pdf.loc[ok, "customer_hash"]].to_numpy(), pdf.loc[ok, "i"].astype(int).to_numpy()] = pdf.loc[ok, "kwh"].to_numpy()
    X = H[:, -WINDOW:].astype(float)
    f = {**gf.compute(X), **gf.history(H)}
    kind, start, dur, mag = gf.anomalies(X)
    out = cust.copy()
    for name in gf.FEATURES:
        if name != "gap_district":
            out[name] = f[name]
    out["kind"], out["start"], out["duration"], out["magnitude"] = kind.astype(str), start.astype("int32"), dur.astype("int32"), mag
    out["series"] = [np.round(np.nan_to_num(r, nan=-1.0), 3).astype("float32").tolist() for r in X[:, -SERIES_DAYS:]]
    out["window"] = [r.astype("float32").tolist() for r in X]
    return out


def build(spark, as_of: date):
    start = FIRST_DAY
    days = (as_of - start).days + 1
    assert days >= WINDOW, days
    r = (read(spark, "silver.readings").where(F.col("reading_date").between(F.lit(start), F.lit(as_of)))
         .select("customer_hash", F.datediff("reading_date", F.lit(start)).alias("i"), "kwh"))
    cust = read(spark, "silver.customers").select("customer_hash", "district_id", "tariff")
    # Customers without any reading still get a row (all-NaN history).
    long = (cust.join(r, "customer_hash", "left")
            .withColumn("bucket", F.abs(F.hash("customer_hash")) % BUCKETS))
    feats = long.groupBy("bucket").applyInPandas(lambda pdf: _compute(pdf, days), OUT).persist()
    med = feats.groupBy("district_id").agg(F.percentile_approx("mean_kwh", 0.5).alias("_med"))
    return (
        feats.join(F.broadcast(med), "district_id")
        .withColumn("gap_district", F.when(F.col("_med") > 0, F.col("mean_kwh") / F.col("_med") - 1).otherwise(0.0))
        .drop("_med")
        .withColumn("as_of", F.lit(as_of))
    )


def main():
    spark = spark_session("features")
    as_of = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else read(spark, "silver.readings").agg(F.max("reading_date")).first()[0]
    write(build(spark, as_of), "gold.features")
    print("gold.features ok, as of", as_of, read(spark, "gold.features").count(), "customers")


if __name__ == "__main__":
    main()
