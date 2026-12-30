-- GridGuard operational database (the "source system" captured by Debezium).
CREATE DATABASE airflow;

\connect gridguard

CREATE TABLE districts (
  id   text PRIMARY KEY,
  name text NOT NULL,
  lon  double precision NOT NULL,
  lat  double precision NOT NULL
);

CREATE TABLE customers (
  customer_id text PRIMARY KEY CHECK (customer_id ~ '^C-[0-9A-F]{6}$'),
  contract_no text UNIQUE NOT NULL,          -- SGCC CONS_NO
  meter_id    text UNIQUE NOT NULL,
  first_name  text NOT NULL,
  last_name   text NOT NULL,
  street      text NOT NULL,
  district_id text NOT NULL REFERENCES districts(id),
  tariff      text NOT NULL CHECK (tariff IN ('Résidentiel social', 'Résidentiel', 'Professionnel')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now()
);
-- Deletes must carry the whole row so the lake can find what to erase.
ALTER TABLE customers REPLICA IDENTITY FULL;

CREATE TABLE inspections (
  id          bigserial PRIMARY KEY,
  customer_id text NOT NULL,
  planned_at  timestamptz NOT NULL DEFAULT now(),
  outcome     text CHECK (outcome IN ('fraude', 'conforme')),
  recorded_at timestamptz
);
CREATE UNIQUE INDEX inspections_open ON inspections (customer_id) WHERE outcome IS NULL;
ALTER TABLE inspections REPLICA IDENTITY FULL;

-- RGPD / loi 09-08 register of data-subject requests.
CREATE TABLE rgpd_requests (
  id            bigserial PRIMARY KEY,
  customer_id   text NOT NULL,
  customer_hash text NOT NULL,
  kind          text NOT NULL DEFAULT 'effacement',
  status        text NOT NULL DEFAULT 'reçue',
  steps         jsonb NOT NULL DEFAULT '[]',
  requested_at  timestamptz NOT NULL DEFAULT now(),
  completed_at  timestamptz
);

-- Great Expectations results, one row per expectation per run.
CREATE TABLE dq_results (
  run_id        text NOT NULL,
  run_at        timestamptz NOT NULL,
  table_name    text NOT NULL,
  expectation   text NOT NULL,
  column_name   text NOT NULL,
  severity      text NOT NULL,
  success       boolean NOT NULL,
  unexpected    bigint NOT NULL,
  element_count bigint NOT NULL
);
