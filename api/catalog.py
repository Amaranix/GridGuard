"""Data catalogue: lineage, retention and personal-data tags, joined with live Delta metadata."""

LINEAGE = {
    "bronze.meter_readings": (["Kafka · meter-readings", "SGCC · landing/sgcc"], "90 jours (relevés bruts)"),
    "bronze.feeder_readings": (["Kafka · feeder-readings", "SGCC · landing/sgcc"], "90 jours"),
    "bronze.cdc_events": (["Debezium · pg.public.customers", "Debezium · pg.public.inspections"], "90 jours"),
    "bronze.sgcc_labels": (["SGCC · landing/sgcc"], "durée du projet"),
    "silver.readings": (["bronze.meter_readings", "silver.customers"], "3 ans"),
    "silver.quarantine": (["bronze.meter_readings"], "30 jours"),
    "silver.customers": (["bronze.cdc_events"], "durée du contrat"),
    "silver.identities": (["bronze.cdc_events"], "durée du contrat"),
    "silver.inspections": (["bronze.cdc_events"], "5 ans (contentieux)"),
    "silver.labels": (["bronze.sgcc_labels", "silver.customers"], "durée du projet"),
    "silver.feeder_daily": (["bronze.feeder_readings"], "5 ans"),
    "gold.features": (["silver.readings", "silver.customers"], "1 an"),
    "gold.risk_scores": (["gold.features", "MLflow · gridguard-fraud@champion"], "1 an"),
    "gold.speed_scores": (["bronze.meter_readings", "MLflow · gridguard-fraud@champion"], "jusqu'au recalcul batch"),
    "gold.alerts": (["gold.speed_scores"], "1 an"),
    "gold.loss_cube": (["silver.readings", "silver.customers", "silver.feeder_daily"], "5 ans"),
    "gold.network_daily": (["silver.readings", "silver.feeder_daily"], "5 ans"),
}
DIRECT = {"first_name", "last_name", "street", "payload", "customer_id", "contract_no"}
INDIRECT = {"customer_hash", "meter_id", "kwh", "series", "reasons", "score"}
HIDE = {"reading_month", "_source", "_ingested_at", "_topic"}


def human(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f} M".replace(".", ",")
    return f"{n:,}".replace(",", " ")


def catalog(meta: dict):
    out = []
    for name, (sources, retention) in LINEAGE.items():
        m = meta.get(name)
        if not m:
            continue
        cols = [{"name": c, "type": t, "pii": "directe" if c in DIRECT else "indirecte" if c in INDIRECT else None} for c, t in m["schema"] if c not in HIDE]
        out.append({"name": name, "layer": name.split(".")[0].capitalize(), "rows": human(m["rows"]), "version": m["version"],
                    "updated": m["updated"], "retention": retention, "from": sources, "columns": cols[:8]})
    return out
