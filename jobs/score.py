"""Batch layer, step 5 — score every customer with the MLflow champion -> gold.risk_scores.

Also closes the Lambda loop: realtime rows in gold.speed_scores that the batch view now
covers (as_of <= batch as_of) are discarded.
"""
import json

import mlflow
import mlflow.spark
import pandas as pd
from delta.tables import DeltaTable
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F
from pyspark.sql import types as T

from gridguard import features as gf
from gridguard.config import MLFLOW, MODEL_NAME, path
from gridguard.lake import exists, read, spark_session, write


def main():
    spark = spark_session("score")
    mlflow.set_tracking_uri(MLFLOW)
    client = mlflow.MlflowClient()
    v = client.get_model_version_by_alias(MODEL_NAME, "champion")
    importance = json.loads(client.get_run(v.run_id).data.params["importance"])
    model = mlflow.spark.load_model(f"models:/{MODEL_NAME}@champion")
    feats = read(spark, "gold.features")
    as_of = feats.select("as_of").first()[0]
    scored = model.transform(feats).withColumn("score", F.round(vector_to_array("probability")[1], 4))

    def explain(batches):
        for pdf in batches:
            pdf["reasons"] = [json.dumps(gf.reasons(r, importance, s), ensure_ascii=False) for r, s in zip(pdf[gf.FEATURES].to_dict("records"), pdf["score"])]
            yield pdf[["customer_hash", "reasons"]]

    reasons = scored.select("customer_hash", "score", *gf.FEATURES).mapInPandas(explain, "customer_hash string, reasons string")
    out = (scored.select("customer_hash", "district_id", "tariff", "score", "kind", "start", "duration", "magnitude", "series", "as_of")
           .join(reasons, "customer_hash")
           .withColumn("model_version", F.lit(str(v.version)))
           .withColumn("scored_at", F.current_timestamp()))
    write(out, "gold.risk_scores")
    if exists(spark, "gold.speed_scores"):
        DeltaTable.forPath(spark, path("gold.speed_scores")).delete(F.col("as_of") <= F.lit(as_of))
    top = read(spark, "gold.risk_scores").orderBy(F.desc("score")).limit(5).select("customer_hash", "score", "reasons").collect()
    print("gold.risk_scores ok, model version", v.version, "as of", as_of)
    for r in top:
        print(" ", r.customer_hash, r.score, r.reasons)


if __name__ == "__main__":
    main()
