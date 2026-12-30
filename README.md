# GridGuard

Plateforme Big Data de détection de la fraude électrique (pertes non techniques) pour un réseau basse tension marocain.
Projet du module **Processus Décisionnel BigData** (EMSI, 5e année IA & Data), par **Ismail Amrani** et **Ishak Lamzouri**.

Données : le jeu public **SGCC** (State Grid Corporation of China) avec 42 372 compteurs, 1 034 jours de consommation et environ 8,5 % de fraudes étiquetées.
Les dates sont décalées pour finir le 20 novembre 2026. Les noms, les adresses, les quartiers de Casablanca et les compteurs de tête sont synthétiques.

## Architecture (Lambda, médaillon Delta Lake)

```
PostgreSQL (clients, contrôles) ──Debezium CDC──┐
Simulateur de compteurs ──────────────────────── Kafka ──► Spark Structured Streaming (couche speed)
                                                   │          ├─ bronze.* (append)  ├─ silver.customers/identities (MERGE CDC)
                                                   │          └─ scoring temps réel ──► gold.speed_scores, gold.alerts, topic fraud-alerts
SGCC (landing MinIO) ──► Spark batch (Airflow) ──► Bronze ──► Great Expectations ──► Silver ──► Gold
                                                     features ─► MLlib (GBT / RF / LR) ─► MLflow (champion) ─► gold.risk_scores
                                                     Spark SQL CUBE ─► gold.loss_cube
FastAPI (couche de service, delta-rs) ──► Tableau de bord Next.js · Prometheus ──► Grafana · Ollama (note de visite)
```

| Exigence du cahier des charges | Où |
|---|---|
| Ingestion : Kafka, Debezium | `docker-compose.yml` (kafka, connect), `infra/connect/pg-connector.json`, `simulator/replay.py` |
| Stockage et qualité : Delta Lake, Great Expectations | `gridguard/lake.py`, `jobs/ingest_sgcc.py`, `jobs/silver.py` |
| Cube Spark SQL | `jobs/cube.py` (`GROUP BY CUBE(quartier, mois, tarif)`) |
| Spark MLlib | `jobs/features.py`, `jobs/train.py`, `jobs/score.py`, `gridguard/features.py` |
| Airflow et MLflow | `airflow/dags/gridguard.py`, service `mlflow` |
| Visualisation : dashboard et Grafana | `frontend/`, `infra/grafana/` |
| Gouvernance et RGPD | `api/catalog.py`, `api/main.py` (droits par rôle), `jobs/erase.py` (effacement et VACUUM) |
| Architecture Lambda | `jobs/streaming.py` (speed), DAG `gridguard_daily` (batch), `api/store.py` (service) |

## Lancer le projet

Prérequis : Docker Desktop avec au moins 8 Go de RAM (voir plus bas), environ 15 Go de disque libre, et Ollama sur l'hôte (facultatif, pour la note de visite).

```bash
# 1. Données : le jeu SGCC est en 3 parties (data.zip, data.z01, data.z02) sur
#    https://github.com/henryRDlab/ElectricityTheftDetection. Extraire data.csv dans data/raw/.
# 2. Construire les images
docker compose build
# 3. Socle, base clients et CDC
docker compose up -d postgres kafka connect minio minio-init
docker compose up seed
# 4. Couche speed (elle construit silver.customers à partir du snapshot Debezium)
docker compose up -d spark-streaming
# 5. MLOps, orchestration, chargement initial
docker compose up -d mlflow airflow
#    Airflow (http://localhost:8081, admin/admin) : déclencher le DAG gridguard_bootstrap (~25 min)
# 6. Service, supervision et tableau de bord
docker compose up -d api prometheus grafana kafka-exporter frontend
# 7. Flux temps réel : rejoue les 60 derniers jours, puis continue
docker compose --profile live up -d simulator
```

| Interface | URL |
|---|---|
| Tableau de bord GridGuard | http://localhost:3000 |
| API (OpenAPI) | http://localhost:8000/docs |
| Airflow | http://localhost:8081 (admin / admin) |
| MLflow | http://localhost:5000 |
| Grafana | http://localhost:3001 (admin / admin) |
| MinIO | http://localhost:9001 (gridguard / gridguard-secret) |
| Kafka Connect | http://localhost:8083/connectors |

Pour lancer un job batch à la main : `docker compose run --rm spark-job jobs.<ingest_sgcc|silver|features|train|score|cube|maintenance>`.

## Fonctionner dans 8 Go de RAM

Toute la pile partage la mémoire de la machine virtuelle Docker (8 Go par défaut sur une machine de 16 Go). Trois règles en découlent :

- **Un seul job Spark batch à la fois** : le pool Airflow `spark` n'a qu'une place.
- **Le batch met la couche speed en pause** : les DAG `gridguard_daily` et `gridguard_retrain` arrêtent le simulateur et le streaming au début, puis les relancent à la fin, même en cas d'échec. Kafka garde les messages en attente et le streaming repart de son checkpoint : rien n'est perdu, les alertes reprennent après le recalcul (environ 25 minutes).
- **L'effacement RGPD utilise delta-rs**, sans JVM et avec quelques centaines de Mo : il tourne pendant que tout le reste est actif.

Avec plus de mémoire, par exemple `memory=12GB` dans `%UserProfile%\.wslconfig` puis `wsl --shutdown`, on peut retirer les tâches `pause_speed_layer` et `resume_speed_layer`.

## Démonstration

1. Avant la séance : la pile est lancée, le simulateur tourne depuis quelques minutes et des alertes arrivent.
2. Le simulateur **accélère le temps** : un jour simulé toutes les 20 s (`DAY_SECONDS`). Il rejoue d'abord les 60 derniers jours de SGCC, puis invente la suite avec de nouvelles fraudes. Après un redémarrage, il reprend au dernier jour présent dans Bronze.
3. Le bouton « Lancer le recalcul batch » de l'écran Pipeline déclenche `gridguard_daily` et suit ses tâches. Pendant ce temps, le flux est en pause.
4. Rôles : le sélecteur « Rôle » de la barre du haut change les droits. L'identité n'apparaît que pour Enquêteur et Responsable RGPD, l'effacement n'est possible que pour Responsable RGPD.
5. Note de visite : il faut Ollama sur l'hôte avec le modèle `llama3.2:3b` (`ollama pull llama3.2:3b`). La première génération est plus lente, le temps de charger le modèle.

## Tests

Sans Docker, depuis la racine du projet :

```bash
pip install -r services/requirements.txt pytest
python -m pytest tests
```

## Limites connues

- Les jeux de données sont SGCC (réel) plus des données synthétiques : identités, quartiers et compteurs de tête.
- Plusieurs moteurs (Spark streaming, Spark batch, delta-rs) écrivent dans les mêmes tables Delta sur MinIO, sans gestionnaire de verrous de commit. En production, on utiliserait un *LogStore* avec verrou (DynamoDB) ou un seul écrivain par table. Ici, les conflits détectés sont rejoués.
- Le rôle est passé dans un en-tête HTTP, ce qui suffit pour la démonstration. En production, il viendrait d'un SSO.

## Arborescence

```
gridguard/   bibliothèque partagée : config, features (communes batch et speed), lakehouse
jobs/        jobs Spark : ingestion, Silver avec GE, features, entraînement, scoring, cube, streaming, effacement
simulator/   base clients synthétique (seed) et simulateur de compteurs (replay)
api/         FastAPI : couche de service, SSE des alertes, RBAC, RGPD, métriques Prometheus, Ollama
airflow/     DAG d'orchestration
infra/       PostgreSQL, Debezium, Prometheus, Grafana
frontend/    tableau de bord Next.js « Bulletin météo des pertes »
tests/       tests de la bibliothèque de features, de la couche de service et de l'API
livrables/   fiches, rapport, présentation
```
