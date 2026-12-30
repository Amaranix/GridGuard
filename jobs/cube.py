"""Batch layer, step 6 — the OLAP loss cube (Spark SQL CUBE) -> gold.loss_cube.

Losses = energy injected by the feeders - energy billed to customers, by
district x month x tariff, with every subtotal precomputed by CUBE. grouping_id tells
the totals apart (0 = finest grain, 7 = grand total).
"""
from gridguard.config import path
from gridguard.lake import read, spark_session, write

DH_PER_KWH = 1.18  # average low-voltage tariff used to value losses (estimate)

DAILY = """
WITH billed AS (
  SELECT c.district_id, c.tariff, r.reading_date, SUM(r.kwh) AS billed_kwh
  FROM readings r JOIN customers c ON r.customer_hash = c.customer_hash
  GROUP BY c.district_id, c.tariff, r.reading_date
),
daily AS (
  SELECT f.district_id, f.tariff, f.reading_date, f.injected_kwh, COALESCE(b.billed_kwh, 0) AS billed_kwh
  FROM feeders f LEFT JOIN billed b
    ON f.district_id = b.district_id AND f.tariff = b.tariff AND f.reading_date = b.reading_date
)
SELECT * FROM daily
"""

SQL = f"""
SELECT district_id,
       date_format(reading_date, 'yyyy-MM') AS month,
       tariff,
       SUM(injected_kwh) / 1000                                      AS injected_mwh,
       SUM(billed_kwh) / 1000                                        AS billed_mwh,
       (SUM(injected_kwh) - SUM(billed_kwh)) / 1000                  AS lost_mwh,
       (SUM(injected_kwh) - SUM(billed_kwh)) / SUM(injected_kwh) * 100 AS loss_pct,
       (SUM(injected_kwh) - SUM(billed_kwh)) * {DH_PER_KWH}          AS lost_dh,
       grouping_id(district_id, date_format(reading_date, 'yyyy-MM'), tariff) AS grouping_level
FROM daily
GROUP BY CUBE (district_id, date_format(reading_date, 'yyyy-MM'), tariff)
"""


def main():
    spark = spark_session("cube")
    read(spark, "silver.readings").createOrReplaceTempView("readings")
    read(spark, "silver.customers").createOrReplaceTempView("customers")
    read(spark, "silver.feeder_daily").createOrReplaceTempView("feeders")
    spark.sql(DAILY).createOrReplaceTempView("daily")
    write(spark.sql(SQL), "gold.loss_cube")
    # Network-wide daily balance for the bulletin's energy chart.
    write(spark.sql("SELECT reading_date, SUM(injected_kwh) / 1000 AS injected_mwh, SUM(billed_kwh) / 1000 AS billed_mwh FROM daily GROUP BY reading_date"), "gold.network_daily")
    # grouping_level 3 = one row per district, all months and tariffs
    spark.sql(f"SELECT district_id, round(loss_pct, 1) AS loss_pct, round(lost_dh) AS lost_dh FROM delta.`{path('gold.loss_cube')}` WHERE grouping_level = 3 ORDER BY loss_pct DESC").show(20, False)


if __name__ == "__main__":
    main()
