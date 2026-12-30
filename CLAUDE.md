# CLAUDE.md

GridGuard : plateforme Big Data de détection de la fraude électrique (architecture Lambda, Delta Lake médaillon). Projet EMSI 5IIR AI/DATA, par AMRANI Ismail et LAMZOURI Ishak, encadré par Mme Fadwa FATHI. Voir `README.md` pour l'architecture complète et le lancement.

## Organisation

- `docker-compose.yml` : les 16 services (Kafka, Debezium, Spark, MinIO, Airflow, MLflow, FastAPI, Next.js, Prometheus, Grafana…).
- `gridguard/` : code partagé (config, accès au lake, features, géographie).
- `jobs/` : jobs Spark (ingestion SGCC, silver + Great Expectations, features, entraînement, scoring, cube, streaming, effacement RGPD).
- `airflow/dags/gridguard.py` : les 4 DAG (bootstrap, daily, retrain, rgpd_erase).
- `api/` : FastAPI (lecture Delta via delta-rs, SSE, droits par rôle via l'en-tête `X-Role`, note Ollama).
- `frontend/` : tableau de bord Next.js.
- `simulator/` : base clients (seed) et rejeu temps réel des compteurs.
- `infra/` : Postgres, connecteur Debezium, Prometheus, Grafana.
- `livrables/` : rapport, présentation, tutoriel et leurs sources (`livrables/src`).

## Repères

- Données : `data/raw/data.csv` (jeu SGCC, non versionné, voir README).
- Modèle : MLflow `gridguard-fraud`, alias `champion` (GBT, 27 features).
- Remise à zéro de la démo : `scripts\reset_demo.bat`.
- Machine limitée (~8 Go pour Docker) : ne pas lancer de services inutiles.
- Ne jamais toucher aux conteneurs `medimind-*` (autre projet).
