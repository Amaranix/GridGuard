"""Single source of configuration shared by the Spark jobs, the API and the simulator."""
import hashlib
import os
from datetime import date, timedelta

S3_ENDPOINT = os.getenv("S3_ENDPOINT", "http://minio:9000")
S3_KEY = os.getenv("AWS_ACCESS_KEY_ID", "gridguard")
S3_SECRET = os.getenv("AWS_SECRET_ACCESS_KEY", "gridguard-secret")
BUCKET = os.getenv("LAKE_BUCKET", "lakehouse")
KAFKA = os.getenv("KAFKA_BOOTSTRAP", "kafka:9092")
PG_DSN = os.getenv("PG_DSN", "postgresql://gridguard:gridguard@postgres:5432/gridguard")
PG_JDBC = "jdbc:postgresql://postgres:5432/gridguard"
PG_USER, PG_PASSWORD = "gridguard", "gridguard"
MLFLOW = os.getenv("MLFLOW_TRACKING_URI", "http://mlflow:5000")
SALT = os.getenv("PSEUDO_SALT", "gridguard-emsi-2026")

TOPIC_READINGS = "meter-readings"
TOPIC_FEEDERS = "feeder-readings"
TOPIC_ALERTS = "fraud-alerts"
TOPIC_CDC_CUSTOMERS = "pg.public.customers"
TOPIC_CDC_INSPECTIONS = "pg.public.inspections"
CDC_TOPICS = [TOPIC_CDC_CUSTOMERS, TOPIC_CDC_INSPECTIONS]

MODEL_NAME = "gridguard-fraud"

# SGCC covers 2014-01-01 .. 2016-10-31. We shift it so its last day is "today" in the demo.
SGCC_LAST = date(2016, 10, 31)
LAST_DAY = date(2026, 11, 20)
SHIFT_DAYS = (LAST_DAY - SGCC_LAST).days
FIRST_DAY = date(2014, 1, 1) + timedelta(days=SHIFT_DAYS)  # first day of history in the lake
STREAM_DAYS = 60  # the last 60 days are held back and replayed live by the simulator (speed layer)
BATCH_END = LAST_DAY - timedelta(days=STREAM_DAYS)

WINDOW = 365  # days of history the features look at
SERIES_DAYS = 180  # days of history shown in a customer's file
ALERT_SCORE = 0.8  # vigilance orange: a crossing triggers a live alert
ALERTS_PER_DAY = 12


def path(table: str, scheme: str = "s3a") -> str:
    """'silver.readings' -> s3a://lakehouse/silver/readings"""
    layer, name = table.split(".")
    return f"{scheme}://{BUCKET}/{layer}/{name}"


def customer_hash(customer_id: str) -> str:
    """Pseudonym used everywhere below Bronze. Salted so it cannot be reversed from the public id."""
    return hashlib.sha256((SALT + customer_id).encode()).hexdigest()[:16]


def meter_id(contract_no: str) -> str:
    return "CPT-" + contract_no[:10].upper()


def theft_ratio(contract_no: str) -> float:
    """Simulation ground truth only: share of real consumption a fraudster hides (15 to 45 %)."""
    return THEFT_MIN + THEFT_SPAN * int(contract_no[:8], 16) / 0xFFFFFFFF


THEFT_MIN, THEFT_SPAN = 0.15, 0.30


TECH_LOSS = 0.055  # technical losses of a low-voltage network, added on top of real consumption

DELTA_STORAGE = {
    "AWS_ENDPOINT_URL": S3_ENDPOINT,
    "AWS_ACCESS_KEY_ID": S3_KEY,
    "AWS_SECRET_ACCESS_KEY": S3_SECRET,
    "AWS_REGION": os.getenv("AWS_REGION", "us-east-1"),
    "AWS_ALLOW_HTTP": "true",
    "AWS_S3_ALLOW_UNSAFE_RENAME": "true",
}
