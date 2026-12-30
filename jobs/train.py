"""Batch layer, step 4 — train and compare three Spark MLlib models, tracked in MLflow.

Labels: SGCC historical inspection outcomes, overridden by every result an inspector
recorded in GridGuard (silver.inspections, arrived through Debezium): the feedback loop.
The best model by area under the precision-recall curve becomes the `champion` alias
of the registered model; the speed layer and the scoring job both load that alias.
"""
import json

import mlflow
import mlflow.spark
import numpy as np
from pyspark.ml import Pipeline
from pyspark.ml.classification import GBTClassifier, LogisticRegression, RandomForestClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import StandardScaler, VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F

from gridguard.config import MLFLOW, MODEL_NAME
from gridguard.features import FEATURES
from gridguard.lake import exists, read, spark_session


def labels(spark):
    base = read(spark, "silver.labels").select("customer_hash", F.col("flag").alias("label"))
    if not exists(spark, "silver.inspections"):
        return base
    field = (read(spark, "silver.inspections").where(F.col("outcome").isNotNull())
             .groupBy("customer_hash").agg(F.max_by("outcome", "recorded_at").alias("outcome"))
             .select("customer_hash", (F.col("outcome") == "fraude").cast("int").alias("field_label")))
    return (base.join(field, "customer_hash", "full")
            .select("customer_hash", F.coalesce("field_label", "label").alias("label")))


def precision_at(pdf, k):
    return float(pdf.nlargest(k, "p")["label"].mean())


def main():
    spark = spark_session("train")
    mlflow.set_tracking_uri(MLFLOW)
    mlflow.set_experiment("gridguard-fraud")
    feats = read(spark, "gold.features")
    as_of = str(feats.select("as_of").first()[0])
    data = feats.join(labels(spark), "customer_hash").select("customer_hash", *FEATURES, F.col("label").cast("double"))
    pos_rate = data.agg(F.avg("label")).first()[0]
    data = data.withColumn("w", F.when(F.col("label") == 1, 0.5 / pos_rate).otherwise(0.5 / (1 - pos_rate)))
    train, test = data.randomSplit([0.8, 0.2], seed=42)
    train.cache()
    test.cache()
    assembler = VectorAssembler(inputCols=FEATURES, outputCol="features", handleInvalid="keep")
    candidates = {
        "gbt": [assembler, GBTClassifier(labelCol="label", weightCol="w", maxIter=80, maxDepth=5, stepSize=0.1, subsamplingRate=0.8, seed=42)],
        "random_forest": [assembler, RandomForestClassifier(labelCol="label", weightCol="w", numTrees=120, maxDepth=10, seed=42)],
        "logistic_regression": [assembler, StandardScaler(inputCol="features", outputCol="scaled"),
                                LogisticRegression(labelCol="label", weightCol="w", featuresCol="scaled", regParam=0.01, elasticNetParam=0.0)],
    }
    roc = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderROC")
    pr = BinaryClassificationEvaluator(labelCol="label", metricName="areaUnderPR")
    best = None
    for name, stages in candidates.items():
        with mlflow.start_run(run_name=name) as run:
            model = Pipeline(stages=stages).fit(train)
            pred = model.transform(test)
            pdf = pred.select(vector_to_array("probability")[1].alias("p"), "label").toPandas()
            last = model.stages[-1]
            raw = last.featureImportances.toArray() if hasattr(last, "featureImportances") else np.abs(last.coefficients.toArray())
            importance = {f: round(float(v / raw.sum()), 4) for f, v in zip(FEATURES, raw)}
            metrics = {
                "auc_roc": roc.evaluate(pred), "auc_pr": pr.evaluate(pred),
                "precision_at_100": precision_at(pdf, 100), "precision_at_1000": precision_at(pdf, 1000),
                "base_rate": float(pdf["label"].mean()),
                "mean_score_top_100": float(pdf.nlargest(100, "p")["p"].mean()),
            }
            mlflow.log_params({"algorithm": name, "as_of": as_of, "n_train": train.count(), "n_test": len(pdf),
                               "features": ",".join(FEATURES), "importance": json.dumps(importance)})
            mlflow.log_params({k.name: str(v) for k, v in last.extractParamMap().items() if k.name in ("maxIter", "maxDepth", "numTrees", "regParam", "stepSize")})
            mlflow.log_metrics(metrics)
            mlflow.log_dict(importance, "feature_importance.json")
            mlflow.spark.log_model(model, "model")
            print(f"{name}: " + ", ".join(f"{k}={v:.3f}" for k, v in metrics.items()), flush=True)
            if best is None or metrics["auc_pr"] > best[1]:
                best = (run.info.run_id, metrics["auc_pr"], name)

    v = mlflow.register_model(f"runs:/{best[0]}/model", MODEL_NAME)
    client = mlflow.MlflowClient()
    client.set_registered_model_alias(MODEL_NAME, "champion", v.version)
    client.update_model_version(MODEL_NAME, v.version, description=f"{best[2]}, AUC-PR {best[1]:.3f}, données au {as_of}")
    print(f"champion: {best[2]} (version {v.version}, AUC-PR {best[1]:.3f})")


if __name__ == "__main__":
    main()
