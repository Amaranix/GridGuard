# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Next.js (React) + Tailwind CSS. The interface lives in `frontend/` and will later read the Gold layer through a FastAPI API (REST for KPIs, the cube, clients and scores; WebSocket for live alerts). Until the pipeline exists, it runs on labelled synthetic data.

## Users

Primary user: **the fraud analyst** at a Moroccan electricity distributor (SRM or Lydec type). They work at an office desk on a large screen all day. Their job is to watch incoming alerts, understand why a meter looks suspicious, and decide which customers the field investigators should inspect first.

Secondary audience: the module's jury. They watch the analyst's workflow during a live, projected demo and judge whether the whole Big Data chain is visible and convincing, from ingestion to decision.

## Product Purpose

GridGuard is the decision interface of a Big Data platform that detects non-technical losses (meter tampering, illegal connections) on the low-voltage network. It turns meter readings, customer data (CDC) and a Spark MLlib risk score into a **prioritised list of inspections**, and it monitors network consumption in real time.

Success means the analyst picks better targets than random inspections (the reference figure is a ~9 % fraud rate in the SGCC dataset), and the jury can see every layer of the pipeline working.

## Positioning

Fraud detection in Morocco still relies mostly on field investigations. GridGuard ranks customers by a score whose reasons can be explained (consumption drop, zero-days, gap to neighbourhood median). It never decides on its own: a human always decides. It is built on a fully open-source stack that can be hosted in Morocco, in line with law 09-08 and the CNDP.

## Operating Context

- Academic project for the EMSI module "Processus Decisionnel BigData", 5th year, AI/Data engineering track. Team of two: Ismail Amrani, Ishak Lamzouri.
- Architecture: Lambda (a nightly batch layer plus a speed layer in Spark Structured Streaming), on a Delta Lake medallion (Bronze, Silver, Gold) stored on MinIO. Ingestion goes through Kafka Connect and Debezium CDC. Quality is checked with Great Expectations at the entrance of Silver. Airflow orchestrates, MLflow tracks the models, and Grafana handles real-time monitoring alongside this app.
- Final deliverable: a live demo of the whole chain, from ingestion to dashboard. The app is projected on a video projector during the defence.

## Capabilities and Constraints

Six screens:

1. **Overview**: KPIs, losses by district, live alerts.
2. **Live pipeline**: the Lambda architecture, the medallion layers and their counters.
3. **Alerts**: the real-time stream.
4. **Inspections**: a prioritised list, with a customer page showing the consumption curve and the score's reasons.
5. **Exploration**: the Spark SQL cube, with drill-down by district, month and tariff.
6. **Governance and GDPR**: Great Expectations results, the catalogue and lineage, role-based access, and a live right-to-erasure demo.

Terminology: pertes non techniques, score de risque, contrôle terrain, enquêteur, quartier, Bronze / Silver / Gold, CDC.

## Brand Commitments

- Name: **GridGuard**.
- Interface language: French.
- Context: Casablanca districts and Moroccan distributors (ONEE, Lydec, SRM).

## Evidence on Hand

Real facts that can be cited:

- SGCC dataset: 42,372 customers × 1,035 days, about 9 % labelled as fraud.
- ONEE: about 1 billion DH of losses per year (press).
- SRM Rabat-Salé-Kénitra: 1,199 fraud cases and 26 million DH of damage, January–May 2026 (press).

Everything else in the UI (customer identities, live figures, scores) is **synthetic** until the pipeline runs and must be labelled as such. Do not invent customers, partners, or real deployment claims.

## Product Principles

1. **Decision support, never sanction.** Every score shows its reasons, and the human decides.
2. **Make the pipeline visible.** The jury must be able to see data move through each layer.
3. **Privacy by default.** Identities are pseudonymised, and revealing one depends on the user's role.
4. **Prioritise, don't just display.** Every screen answers "what should I inspect next?".

## Accessibility & Inclusion

The app must stay readable when projected on a video projector, which lowers contrast. Target WCAG AA contrast. The live views offer a pause control, and every animation respects reduced motion.
