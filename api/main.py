"""GridGuard API — the serving layer between the lakehouse and the dashboard.

Reads Gold through delta-rs (no Spark), follows the `fraud-alerts` topic, writes
inspections and RGPD requests to PostgreSQL (Debezium carries them to the lake) and
triggers Airflow DAGs. Access rules are enforced here, by role (X-Role header; a real
deployment would take the role from SSO).
"""
import asyncio
import json
import os
import threading
import time
from datetime import datetime, timezone
from urllib.parse import unquote

import httpx
import numpy as np
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, StreamingResponse
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest
from pydantic import BaseModel

from gridguard.config import MLFLOW, customer_hash
from gridguard.geo import DISTRICTS

from .catalog import catalog
from .store import STORE, expected_profile, level

AIRFLOW = os.getenv("AIRFLOW_URL", "http://airflow:8080")
AIRFLOW_AUTH = ("admin", "admin")
OLLAMA = os.getenv("OLLAMA_URL", "http://host.docker.internal:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")

ROLES = ["Analyste", "Enquêteur", "Data engineer", "Responsable RGPD"]
ACCESS = [
    {"resource": "Scores et raisons (Gold)", "rights": {"Analyste": "lecture", "Enquêteur": "lecture", "Data engineer": "lecture", "Responsable RGPD": "lecture"}},
    {"resource": "Identité et adresse", "rights": {"Analyste": "aucun", "Enquêteur": "lecture", "Data engineer": "aucun", "Responsable RGPD": "lecture"}},
    {"resource": "Résultats de contrôle", "rights": {"Analyste": "lecture", "Enquêteur": "écriture", "Data engineer": "aucun", "Responsable RGPD": "lecture"}},
    {"resource": "Tables Bronze brutes", "rights": {"Analyste": "aucun", "Enquêteur": "aucun", "Data engineer": "écriture", "Responsable RGPD": "lecture"}},
    {"resource": "Effacement RGPD", "rights": {"Analyste": "aucun", "Enquêteur": "aucun", "Data engineer": "aucun", "Responsable RGPD": "écriture"}},
]


def right(role: str, resource: str) -> str:
    role = unquote(role)  # the browser sends the role URL-encoded (headers are ASCII-only)
    if role not in ROLES:
        raise HTTPException(400, "rôle inconnu")
    return next(a["rights"][role] for a in ACCESS if a["resource"] == resource)


app = FastAPI(title="GridGuard API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

G_ROWS = Gauge("gridguard_table_rows", "Rows per Delta table", ["table", "layer"])
G_EPS = Gauge("gridguard_readings_per_second", "Meter readings arriving in Kafka per second")
G_HIGH = Gauge("gridguard_high_risk_customers", "Customers with score >= 0.7")
G_ALERTS_HOUR = Gauge("gridguard_alerts_last_hour", "Alerts emitted by the speed layer in the last hour")
G_MODEL = Gauge("gridguard_model_metric", "Champion model metrics", ["metric"])
G_DQ = Gauge("gridguard_quality_pass_ratio", "Share of Great Expectations checks passing in the latest run")
G_LOSS = Gauge("gridguard_district_loss_pct", "Loss rate of the current month", ["district"])
G_AS_OF = Gauge("gridguard_scores_as_of_timestamp", "Day the freshest score refers to (unix time)")
G_FRESH = Gauge("gridguard_lake_refresh_seconds", "Duration of the last lakehouse refresh")


def background():
    while True:
        t0 = time.time()
        try:
            STORE.refresh_lake()
            STORE.refresh_model(MLFLOW)
            for name, m in STORE.table_meta.items():
                G_ROWS.labels(name, name.split(".")[0]).set(m["rows"])
            if not STORE.risk.empty:
                G_HIGH.set(int((STORE.risk["score"] >= 0.7).sum()))
                G_AS_OF.set(datetime.combine(STORE.as_of(), datetime.min.time()).timestamp())
            for k in ("auc_roc", "auc_pr", "precision_at_100", "precision_at_1000"):
                if k in STORE.model:
                    G_MODEL.labels(k).set(STORE.model[k])
            for d, v in STORE.district_loss()[0].items():
                G_LOSS.labels(d).set(v)
            exp, _ = STORE.expectations()
            if exp:
                G_DQ.set(sum(e["success"] for e in exp) / len(exp))
        except Exception as e:  # keep serving the last good view
            print("refresh failed:", repr(e), flush=True)
        G_FRESH.set(time.time() - t0)
        time.sleep(5)


@app.on_event("startup")
def start():
    threading.Thread(target=background, daemon=True).start()
    threading.Thread(target=STORE.follow_kafka, daemon=True).start()


def counters():
    meta = STORE.table_meta
    hour_ago = (time.time() - 3600) * 1000
    with STORE.lock:
        alerts_hour = sum(1 for a in STORE.alerts if a["at"] >= hour_ago)
    G_EPS.set(STORE.eps)
    G_ALERTS_HOUR.set(alerts_hour)
    cube = STORE.cube
    loss_dh = 0.0
    if not cube.empty:
        cur = STORE.complete_months()[-1]
        month = cube[(cube["grouping_level"] == 5) & (cube["month"] == cur)]
        loss_dh = float(month["lost_dh"].iloc[0]) if len(month) else 0.0
    return {
        "eps": round(STORE.eps),
        "bronze": meta.get("bronze.meter_readings", {}).get("rows", 0),
        "silver": meta.get("silver.readings", {}).get("rows", 0),
        "quarantine": meta.get("silver.quarantine", {}).get("rows", 0),
        "gold": meta.get("gold.risk_scores", {}).get("rows", 0),
        "alertsHour": alerts_hour,
        "lossDH": round(loss_dh),
    }


def ui_alert(a, id_of):
    return {"id": a["seq"], "customerId": id_of.get(a["customer_hash"]), "district": a["district_id"], "score": round(a["score"], 2),
            "reason": a.get("reason") or "", "level": level(a["score"]), "at": a["at"], "asOf": a.get("as_of")}


@app.get("/api/health")
def health():
    return {"ready": STORE.ready, "as_of": str(STORE.as_of()), "model": STORE.model.get("version")}


@app.get("/api/snapshot")
def snapshot():
    if not STORE.ready:
        raise HTTPException(503, "Les vues Gold ne sont pas encore construites : lancez le DAG gridguard_bootstrap.")
    id_of, _ = STORE.id_maps()
    risk = STORE.risk
    loss, month = STORE.district_loss()
    counts = risk.groupby("district_id").size().to_dict()
    erased = STORE.erased()
    planned, results = STORE.inspections()
    top = risk.head(1800)
    customers = [c for c in (STORE.customer_row(r, id_of) for r in top.itertuples()) if c["id"]]
    cells, months = STORE.cube_cells()
    exp, exp_at = STORE.expectations()
    m = STORE.model
    # Backtest on the held-out test set: the top 1 000 of the ranking, as if they had been inspected.
    p1000 = m.get("precision_at_1000", 0.0)
    return {
        "asOf": str(STORE.as_of()),
        "lossMonth": month,
        "districts": [{"id": d[0], "name": d[1], "lon": d[2], "lat": d[3], "loss": round(float(loss.get(d[0], 0.0)), 1), "customers": int(counts.get(d[0], 0))} for d in DISTRICTS],
        "customers": customers,
        "highRisk": int((risk["score"] >= 0.7).sum()),
        "totalCustomers": int(len(risk)),
        "cube": cells,
        "months": months,
        "expectations": exp,
        "expectationsAt": exp_at,
        "catalog": catalog(STORE.table_meta),
        "access": ACCESS,
        "roles": ROLES,
        "model": m,
        "hitCalibration": round(float(m.get("precision_at_100", 0.4)) / max(float(m.get("mean_score_top_100", 0.9)), 1e-6), 3),
        "inspections": {"done": 1000 + len(results), "confirmed": round(p1000 * 1000) + sum(v == "fraude" for v in results.values())},
        "planned": planned,
        "results": results,
        "erased": erased,
        "counters": counters(),
        "energy": [{"day": str(r.reading_date), "a": round(float(r.injected_mwh), 1), "b": round(float(r.billed_mwh), 1)} for r in STORE.network.itertuples()],
    }


@app.get("/api/customers/{customer_id}")
def customer(customer_id: str, x_role: str = Header("Analyste")):
    h = customer_hash(customer_id)
    rows = STORE.risk[STORE.risk["customer_hash"] == h]
    if rows.empty:
        raise HTTPException(404, "client inconnu ou effacé")
    r = next(rows.itertuples())
    c = STORE.customer_row(r, {h: customer_id})
    series = STORE.series[r.Index].astype(float)
    expected = expected_profile(series, int(r.start), r.as_of)
    c["asOf"] = str(r.as_of)
    c["series"] = [None if v < 0 else round(float(v), 3) for v in series]
    c["expected"] = [round(float(v), 3) for v in expected]
    c["modelVersion"] = r.model_version
    ident = STORE.ident[STORE.ident["customer_hash"] == h]
    c["meter"] = None
    if right(x_role, "Identité et adresse") != "aucun" and not ident.empty:
        i = ident.iloc[0]
        c.update(firstName=i["first_name"], lastName=i["last_name"], street=i["street"])
        with STORE.pg() as conn:
            m = conn.execute("SELECT meter_id FROM customers WHERE customer_id = %s", (customer_id,)).fetchone()
        c["meter"] = m[0] if m else None
    return c


@app.get("/api/stream")
async def stream(request: Request):
    """Server-sent events: the alert history, then each new alert, plus counters every 2 s."""
    async def gen():
        id_of, _ = STORE.id_maps()
        with STORE.lock:
            history = list(STORE.alerts)[:40]
        yield f"event: history\ndata: {json.dumps([ui_alert(a, id_of) for a in history])}\n\n"
        seen = STORE.alert_seq
        while not await request.is_disconnected():
            with STORE.lock:
                new = [a for a in STORE.alerts if a["seq"] > seen]
                seen = STORE.alert_seq
            if new:
                id_of, _ = STORE.id_maps()
            for a in reversed(new):
                yield f"event: alert\ndata: {json.dumps(ui_alert(a, id_of))}\n\n"
            yield f"event: counters\ndata: {json.dumps({**counters(), 'asOf': str(STORE.as_of())})}\n\n"
            await asyncio.sleep(2)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


class Outcome(BaseModel):
    outcome: str


@app.post("/api/inspections/{customer_id}/plan")
def plan(customer_id: str):
    with STORE.pg() as c:
        # inspections has no foreign key: without this check an erased customer's id would be written again.
        if not c.execute("SELECT 1 FROM customers WHERE customer_id = %s", (customer_id,)).fetchone():
            raise HTTPException(404, "client inconnu ou effacé")
        c.execute("INSERT INTO inspections (customer_id) VALUES (%s) ON CONFLICT DO NOTHING", (customer_id,))
    return {"planned": int(time.time() * 1000)}


@app.post("/api/inspections/{customer_id}/result")
def record(customer_id: str, body: Outcome, x_role: str = Header("Analyste")):
    if right(x_role, "Résultats de contrôle") != "écriture":
        raise HTTPException(403, "Seul le rôle Enquêteur peut saisir un résultat.")
    if body.outcome not in ("fraude", "conforme"):
        raise HTTPException(400, "résultat invalide")
    with STORE.pg() as c:
        n = c.execute("UPDATE inspections SET outcome = %s, recorded_at = now() WHERE customer_id = %s AND outcome IS NULL", (body.outcome, customer_id)).rowcount
    if not n:
        raise HTTPException(409, "aucun contrôle planifié pour ce client")
    return {"ok": True}


def trigger(dag: str, conf: dict | None = None):
    try:
        r = httpx.post(f"{AIRFLOW}/api/v1/dags/{dag}/dagRuns", json={"conf": conf or {}}, auth=AIRFLOW_AUTH, timeout=30)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"Airflow injoignable ({type(e).__name__}).")
    if r.status_code >= 300:
        raise HTTPException(502, f"Airflow a refusé le déclenchement : {r.text[:200]}")
    return r.json()["dag_run_id"]


@app.post("/api/rgpd/erase/{customer_id}")
def erase(customer_id: str, x_role: str = Header("Analyste")):
    if right(x_role, "Effacement RGPD") != "écriture":
        raise HTTPException(403, "Seul le Responsable RGPD peut exécuter un effacement.")
    with STORE.pg() as c:
        row = c.execute("SELECT meter_id FROM customers WHERE customer_id = %s", (customer_id,)).fetchone()
        if not row:
            raise HTTPException(404, "client inconnu ou déjà effacé")
        h = customer_hash(customer_id)
        rid = c.execute("INSERT INTO rgpd_requests (customer_id, customer_hash, steps) VALUES (%s, %s, %s) RETURNING id",
                        (customer_id, h, json.dumps([{"label": "Demande vérifiée et horodatée", "detail": f"rgpd_requests n° —", "at": datetime.now(timezone.utc).isoformat()}]))).fetchone()[0]
        # The source rows go first: Debezium turns these deletes into CDC events for the lake.
        c.execute("DELETE FROM inspections WHERE customer_id = %s", (customer_id,))
        c.execute("DELETE FROM customers WHERE customer_id = %s", (customer_id,))
        c.execute("UPDATE rgpd_requests SET steps = jsonb_set(steps, '{0,detail}', to_jsonb(%s::text)) WHERE id = %s",
                  (f"demande n° {rid}, source PostgreSQL supprimée (CDC)", rid))
    run = trigger("gridguard_rgpd_erase", {"request_id": rid, "customer_id": customer_id, "customer_hash": h, "meter_id": row[0]})
    return {"request": rid, "dagRun": run}


@app.get("/api/rgpd/requests")
def requests_(x_role: str = Header("Analyste")):
    with STORE.pg() as c:
        rs = c.execute("SELECT id, customer_id, customer_hash, status, steps, requested_at, completed_at FROM rgpd_requests ORDER BY id DESC LIMIT 50").fetchall()
    show_id = unquote(x_role) == "Responsable RGPD"
    return [{"id": r[0], "customerId": r[1] if show_id else None, "hash": r[2], "status": r[3], "steps": r[4], "requestedAt": r[5].isoformat(),
             "completedAt": r[6].isoformat() if r[6] else None} for r in rs]


@app.post("/api/batch/run")
def run_batch():
    return {"dagRun": trigger("gridguard_daily")}


@app.get("/api/batch/status")
def batch_status():
    try:
        runs = httpx.get(f"{AIRFLOW}/api/v1/dags/gridguard_daily/dagRuns", params={"order_by": "-execution_date", "limit": 1}, auth=AIRFLOW_AUTH, timeout=5).json()["dag_runs"]
        if not runs:
            return {"state": "none", "tasks": []}
        run = runs[0]
        tasks = httpx.get(f"{AIRFLOW}/api/v1/dags/gridguard_daily/dagRuns/{run['dag_run_id']}/taskInstances", auth=AIRFLOW_AUTH, timeout=5).json()["task_instances"]
        order = ["pause_speed_layer", "silver_quality_gate", "gold_features", "gold_loss_cube", "gold_score", "lake_maintenance", "resume_speed_layer"]
        tasks = sorted((t for t in tasks if t["task_id"] != "watcher"), key=lambda t: order.index(t["task_id"]) if t["task_id"] in order else 99)
        return {"state": run["state"], "start": run.get("start_date"), "end": run.get("end_date"),
                "tasks": [{"id": t["task_id"], "state": t["state"]} for t in tasks]}
    except Exception as e:
        return {"state": "unreachable", "tasks": [], "error": str(e)[:200]}


@app.get("/api/customers/{customer_id}/brief")
def brief(customer_id: str, x_role: str = Header("Analyste")):
    """Plain-French briefing for the inspector, written by a local LLM (Ollama). No personal data leaves the machine."""
    c = customer(customer_id, x_role="Analyste")  # the model never sees names or addresses
    reasons = "; ".join(f"{r['label']} (+{r['weight']})" for r in c["reasons"])
    kinds = {"zeros": "relevés à zéro", "chute": "baisse progressive", "rupture": "rupture brutale", "plate": "consommation anormalement constante"}
    prompt = (
        "Tu aides un enquêteur d'une régie d'électricité marocaine. Écris en français une note de visite de 3 phrases, 70 mots au plus, "
        "sans titre, sans liste, sans champ à compléter, pour un compteur signalé par un modèle de détection de fraude. "
        "Ne conclus jamais qu'il y a fraude : seul le contrôle sur place tranche. "
        f"Score de risque : {c['score']} sur 1. Anomalie : {kinds.get(c['kind'], c['kind'])} pendant {c['duration']} jours. "
        f"Raisons du modèle : {reasons}. Tarif : {c['tariff']}. Indique quoi vérifier sur place (scellés, branchements, index)."
    )
    try:
        r = httpx.post(f"{OLLAMA}/api/generate", json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "options": {"temperature": 0.3, "num_predict": 180}}, timeout=150)
        r.raise_for_status()
        return {"text": r.json()["response"].strip().strip("\"«» "), "model": OLLAMA_MODEL}
    except Exception as e:
        raise HTTPException(503, f"Ollama indisponible ({type(e).__name__}). Lancez Ollama sur la machine hôte.")


@app.get("/metrics")
def metrics():
    counters()
    return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)
