/**
 * Synthetic demonstration data. Everything here stands in for the Gold layer
 * until the FastAPI service exists; every screen labels it "Données simulées".
 * Real figures quoted in the UI (SGCC size, ~9 % fraud rate) come from PRODUCT.md.
 */

export function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export type District = { id: string; name: string; lon: number; lat: number; loss: number; customers: number };

export let DISTRICTS: District[] = [
  { id: "anfa", name: "Anfa", lon: -7.655, lat: 33.585, loss: 6.1, customers: 2100 },
  { id: "bourgogne", name: "Bourgogne", lon: -7.636, lat: 33.597, loss: 5.2, customers: 1700 },
  { id: "sidi-belyout", name: "Sidi Belyout", lon: -7.614, lat: 33.597, loss: 8.3, customers: 2400 },
  { id: "maarif", name: "Maârif", lon: -7.638, lat: 33.574, loss: 4.8, customers: 2500 },
  { id: "mers-sultan", name: "Mers Sultan", lon: -7.603, lat: 33.584, loss: 8.7, customers: 2300 },
  { id: "al-fida", name: "Al Fida", lon: -7.588, lat: 33.572, loss: 12.6, customers: 2900 },
  { id: "hay-mohammadi", name: "Hay Mohammadi", lon: -7.565, lat: 33.594, loss: 14.6, customers: 3100 },
  { id: "ain-sebaa", name: "Aïn Sebaâ", lon: -7.538, lat: 33.601, loss: 13.5, customers: 2600 },
  { id: "sidi-bernoussi", name: "Sidi Bernoussi", lon: -7.498, lat: 33.607, loss: 16.8, customers: 3400 },
  { id: "sidi-moumen", name: "Sidi Moumen", lon: -7.515, lat: 33.574, loss: 18.7, customers: 3700 },
  { id: "ben-msick", name: "Ben M'Sick", lon: -7.575, lat: 33.553, loss: 14.2, customers: 3000 },
  { id: "sbata", name: "Sbata", lon: -7.556, lat: 33.541, loss: 13.9, customers: 2600 },
  { id: "moulay-rachid", name: "Moulay Rachid", lon: -7.528, lat: 33.548, loss: 17.3, customers: 2172 },
  { id: "ain-chock", name: "Aïn Chock", lon: -7.602, lat: 33.538, loss: 9.4, customers: 2300 },
  { id: "hay-hassani", name: "Hay Hassani", lon: -7.668, lat: 33.556, loss: 11.2, customers: 3200 },
  { id: "oulfa", name: "Oulfa", lon: -7.697, lat: 33.545, loss: 10.4, customers: 2400 },
];

export let DISTRICT_BY_ID = Object.fromEntries(DISTRICTS.map((d) => [d.id, d])) as Record<string, District>;
export let TOTAL_CUSTOMERS = DISTRICTS.reduce((s, d) => s + d.customers, 0); // 42 372, as in SGCC

export const TARIFFS = ["Résidentiel social", "Résidentiel", "Professionnel"] as const;
export type Tariff = (typeof TARIFFS)[number];

export type AnomalyKind = "zeros" | "chute" | "plate" | "rupture" | "muet";
export type Reason = { label: string; weight: number };

export type Customer = {
  id: string;
  source?: "batch" | "speed";
  seed: number;
  district: string;
  tariff: Tariff;
  score: number;
  kind: AnomalyKind;
  start: number; // day index of the anomaly onset, 0..179
  duration: number; // exact length in days
  magnitude: number; // 0..1
  reasons: Reason[];
  firstName: string;
  lastName: string;
  street: string;
  meter: string;
};

const FIRST = ["Youssef", "Fatima Zahra", "Mohamed", "Khadija", "Hamza", "Salma", "Omar", "Imane", "Karim", "Nadia", "Mehdi", "Sara", "Rachid", "Hind", "Anas", "Meryem", "Ayoub", "Houda", "Adil", "Loubna"];
const LAST = ["El Idrissi", "Benali", "Alaoui", "Bennani", "Tazi", "Chraibi", "Berrada", "El Fassi", "Lahlou", "Ouazzani", "Kettani", "Benjelloun", "Zniber", "Sebti", "El Mansouri", "Haddad", "Naciri", "Bouzidi", "Lazrak", "Tahiri"];
const STREETS = ["Rue", "Rue", "Boulevard", "Avenue", "Impasse", "Derb"];

export const SERIES_DAYS = 180;
export let SERIES_END = new Date(2026, 10, 20); // 20 Nov 2026, "today" in the demo
export function dayDate(i: number) {
  const d = new Date(SERIES_END);
  d.setDate(d.getDate() - (SERIES_DAYS - 1 - i));
  return d;
}

function reasonsFor(kind: AnomalyKind, duration: number, magnitude: number): Reason[] {
  const m = Math.round(magnitude * 100);
  switch (kind) {
    case "zeros":
      return [
        { label: `${duration} jours à zéro ce mois-ci`, weight: 0.46 },
        { label: "Écart à la médiane du quartier", weight: 0.28 },
        { label: "Tendance sur 30 jours", weight: 0.14 },
      ];
    case "chute":
      return [
        { label: `Chute de ${m} % par rapport à sa moyenne sur 90 jours`, weight: 0.44 },
        { label: "Écart à la médiane du quartier", weight: 0.31 },
        { label: "Ratio semaine / week-end", weight: 0.12 },
      ];
    case "plate":
      return [
        { label: "Consommation anormalement constante", weight: 0.39 },
        { label: "Coefficient de variation très bas", weight: 0.33 },
        { label: "Écart à la médiane du quartier", weight: 0.15 },
      ];
    case "rupture":
      return [
        { label: "Rupture juste après une intervention sur le compteur", weight: 0.48 },
        { label: `Baisse de ${m} % depuis l'intervention`, weight: 0.29 },
        { label: "Historique de contrôles du quartier", weight: 0.09 },
      ];
    case "muet":
      return [
        { label: `${duration} jours sans aucun relevé`, weight: 0.45 },
        { label: "Écart à la médiane du quartier", weight: 0.2 },
      ];
  }
}

function pickWeighted<T>(items: T[], weight: (t: T) => number, r: number) {
  const total = items.reduce((s, t) => s + weight(t), 0);
  let x = r * total;
  for (const t of items) {
    x -= weight(t);
    if (x <= 0) return t;
  }
  return items[items.length - 1];
}

function makeCustomers(n: number): Customer[] {
  const rnd = mulberry32(20261120);
  const kinds: AnomalyKind[] = ["zeros", "chute", "plate", "rupture"];
  const out: Customer[] = [];
  const used = new Set<string>();
  for (let i = 0; i < n; i++) {
    const d = pickWeighted(DISTRICTS, (x) => x.loss * x.customers, rnd());
    let id = "";
    do id = "C-" + Math.floor(rnd() * 0xffffff).toString(16).toUpperCase().padStart(6, "0");
    while (used.has(id));
    used.add(id);
    const kind = kinds[Math.floor(rnd() * kinds.length)];
    const magnitude = 0.35 + rnd() * 0.45;
    const start = kind === "zeros" ? 150 + Math.floor(rnd() * 12) : 60 + Math.floor(rnd() * 90);
    const duration = kind === "zeros" ? 7 + Math.floor(rnd() * 10) : kind === "plate" ? 25 + Math.floor(rnd() * 35) : SERIES_DAYS - start;
    const lossBoost = (d.loss - 4.8) / 14;
    const score = Math.min(0.985, 0.42 + 0.5 * Math.pow(rnd(), 0.55) * (0.88 + 0.14 * lossBoost));
    const tr = rnd();
    out.push({
      id,
      seed: Math.floor(rnd() * 1e9),
      district: d.id,
      tariff: tr < 0.42 ? "Résidentiel social" : tr < 0.88 ? "Résidentiel" : "Professionnel",
      score: Math.round(score * 100) / 100,
      kind,
      start,
      duration: Math.min(duration, SERIES_DAYS - start),
      magnitude,
      reasons: reasonsFor(kind, Math.min(duration, SERIES_DAYS - start), magnitude),
      firstName: FIRST[Math.floor(rnd() * FIRST.length)],
      lastName: LAST[Math.floor(rnd() * LAST.length)],
      street: `${STREETS[Math.floor(rnd() * STREETS.length)]} ${1 + Math.floor(rnd() * 140)}`,
      meter: "CPT-" + (100000 + Math.floor(rnd() * 899999)),
    });
  }
  return out.sort((a, b) => b.score - a.score);
}

/** Customers scored by the model. Only the flagged tail of the 42 372 is materialised. */
export let CUSTOMERS = makeCustomers(1800);
export let CUSTOMER_BY_ID = Object.fromEntries(CUSTOMERS.map((c) => [c.id, c])) as Record<string, Customer>;
export let HIGH_RISK = CUSTOMERS.filter((c) => c.score >= 0.7).length;

/**
 * The GBT score ranks; it is not a probability. Calibrated on the 412 past inspections
 * (38 % confirmed), the top of the ranking converts at roughly 0.44 × score.
 */
let HIT_CALIBRATION = 0.44;
export const hitProbability = (score: number) => Math.min(1, HIT_CALIBRATION * score);

const BASE_KWH: Record<Tariff, number> = { "Résidentiel social": 4.2, Résidentiel: 7.4, Professionnel: 21 };

/** Daily consumption for one customer, with its anomaly injected over its exact duration. */
export function seriesFor(c: Customer) {
  const rnd = mulberry32(c.seed);
  const base = BASE_KWH[c.tariff] * (0.8 + rnd() * 0.4);
  return Array.from({ length: SERIES_DAYS }, (_, i) => {
    const date = dayDate(i);
    const dow = date.getDay();
    const season = 1 + 0.18 * Math.cos(((i - 40) / 180) * Math.PI * 2);
    const weekly = dow === 0 || dow === 6 ? 1.12 : 1;
    const expected = base * season * weekly;
    let kwh = expected * (0.86 + rnd() * 0.28);
    const inside = i >= c.start && i < c.start + c.duration;
    if (inside) {
      if (c.kind === "zeros") kwh = 0;
      if (c.kind === "chute") kwh *= 1 - c.magnitude * Math.min(1, (i - c.start + 6) / 18);
      if (c.kind === "rupture") kwh *= 1 - c.magnitude;
      if (c.kind === "plate") kwh = base * 0.62;
    }
    return { i, date, kwh: Math.max(0, kwh), expected };
  });
}

/* ---------- Cube (gold.loss_cube) ---------- */

export let MONTHS = ["Janv.", "Févr.", "Mars", "Avr.", "Mai", "Juin", "Juil.", "Août", "Sept.", "Oct.", "Nov."];
const TARIFF_FACTOR: Record<Tariff, number> = { "Résidentiel social": 1.17, Résidentiel: 1, Professionnel: 0.66 };
const KWH_PER_CUSTOMER_MONTH: Record<Tariff, number> = { "Résidentiel social": 128, Résidentiel: 226, Professionnel: 640 };
const TARIFF_SHARE: Record<Tariff, number> = { "Résidentiel social": 0.42, Résidentiel: 0.46, Professionnel: 0.12 };
export const DH_PER_KWH = 1.18; // average low-voltage tariff used to value losses (estimate)

export type CubeCell = { district: string; month: number; tariff: Tariff; lossPct: number; injectedMWh: number; lostMWh: number; lostDH: number };

export let CUBE: CubeCell[] = (() => {
  const rnd = mulberry32(42);
  const cells: CubeCell[] = [];
  for (const d of DISTRICTS)
    for (let m = 0; m < MONTHS.length; m++)
      for (const t of TARIFFS) {
        const season = 1 + 0.16 * Math.sin(((m - 2) / 12) * Math.PI * 2) + (m / 10) * 0.06;
        const lossPct = Math.max(1.5, d.loss * TARIFF_FACTOR[t] * season * (0.93 + rnd() * 0.14));
        const injectedMWh = (d.customers * TARIFF_SHARE[t] * KWH_PER_CUSTOMER_MONTH[t] * (0.95 + rnd() * 0.1)) / 1000;
        const lostMWh = (injectedMWh * lossPct) / 100;
        cells.push({ district: d.id, month: m, tariff: t, lossPct, injectedMWh, lostMWh, lostDH: lostMWh * 1000 * DH_PER_KWH });
      }
  return cells;
})();

/* ---------- Governance ---------- */

export type Expectation = { name: string; table: string; column: string; passPct: number; rejected: number; severity: "bloquante" | "alerte" };
export let EXPECTATIONS: Expectation[] = [
  { name: "expect_column_values_to_not_be_null", table: "silver.readings", column: "meter_id", passPct: 100, rejected: 0, severity: "bloquante" },
  { name: "expect_column_values_to_be_between", table: "silver.readings", column: "kwh (0 à 500)", passPct: 99.97, rejected: 1284, severity: "bloquante" },
  { name: "expect_compound_columns_to_be_unique", table: "silver.readings", column: "meter_id, reading_ts", passPct: 99.81, rejected: 8352, severity: "bloquante" },
  { name: "expect_column_values_to_be_dateutil_parseable", table: "silver.readings", column: "reading_ts", passPct: 100, rejected: 0, severity: "bloquante" },
  { name: "expect_column_values_to_match_regex", table: "silver.customers", column: "customer_id ^C-[0-9A-F]{6}$", passPct: 100, rejected: 0, severity: "bloquante" },
  { name: "expect_column_values_to_be_in_set", table: "silver.customers", column: "tariff", passPct: 99.6, rejected: 171, severity: "alerte" },
  { name: "expect_column_mean_to_be_between", table: "silver.readings", column: "kwh moyen (3 à 25)", passPct: 100, rejected: 0, severity: "alerte" },
  { name: "expect_table_row_count_to_be_between", table: "silver.readings", column: "lot quotidien", passPct: 100, rejected: 0, severity: "alerte" },
];

export type Pii = "directe" | "indirecte" | null;
export type CatalogTable = { name: string; layer: "Bronze" | "Silver" | "Gold"; rows: string; retention: string; from: string[]; columns: { name: string; type: string; pii: Pii }[] };

export let CATALOG: CatalogTable[] = [
  { name: "bronze.meter_readings", layer: "Bronze", rows: "43,9 M", retention: "90 jours", from: ["Kafka · topic meter-readings"], columns: [{ name: "meter_id", type: "string", pii: "indirecte" }, { name: "kwh", type: "double", pii: "indirecte" }, { name: "reading_ts", type: "timestamp", pii: null }, { name: "_ingested_at", type: "timestamp", pii: null }, { name: "_source", type: "string", pii: null }] },
  { name: "bronze.cdc_customers", layer: "Bronze", rows: "42 372", retention: "90 jours", from: ["Debezium · postgres.public.customers"], columns: [{ name: "customer_id", type: "string", pii: "directe" }, { name: "full_name", type: "string", pii: "directe" }, { name: "address", type: "string", pii: "directe" }, { name: "op", type: "string", pii: null }, { name: "_ingested_at", type: "timestamp", pii: null }] },
  { name: "silver.readings", layer: "Silver", rows: "43,6 M", retention: "3 ans", from: ["bronze.meter_readings"], columns: [{ name: "customer_hash", type: "string", pii: "indirecte" }, { name: "kwh", type: "double", pii: "indirecte" }, { name: "day", type: "date", pii: null }] },
  { name: "silver.customers", layer: "Silver", rows: "42 372", retention: "durée du contrat", from: ["bronze.cdc_customers"], columns: [{ name: "customer_hash", type: "string", pii: "indirecte" }, { name: "district", type: "string", pii: null }, { name: "tariff", type: "string", pii: null }] },
  { name: "silver.identities", layer: "Silver", rows: "42 372", retention: "durée du contrat", from: ["bronze.cdc_customers"], columns: [{ name: "customer_hash", type: "string", pii: "indirecte" }, { name: "full_name", type: "string", pii: "directe" }, { name: "address", type: "string", pii: "directe" }] },
  { name: "gold.features", layer: "Gold", rows: "42 372", retention: "1 an", from: ["silver.readings", "silver.customers"], columns: [{ name: "customer_hash", type: "string", pii: "indirecte" }, { name: "drop_90d", type: "double", pii: null }, { name: "zero_days_30d", type: "int", pii: null }, { name: "cv_30d", type: "double", pii: null }, { name: "gap_district_median", type: "double", pii: null }] },
  { name: "gold.risk_scores", layer: "Gold", rows: "42 372", retention: "1 an", from: ["gold.features", "MLflow · gbt-fraud v7"], columns: [{ name: "customer_hash", type: "string", pii: "indirecte" }, { name: "score", type: "double", pii: null }, { name: "top_reasons", type: "array", pii: null }] },
  { name: "gold.loss_cube", layer: "Gold", rows: "528", retention: "5 ans", from: ["silver.readings", "silver.customers"], columns: [{ name: "district", type: "string", pii: null }, { name: "month", type: "date", pii: null }, { name: "tariff", type: "string", pii: null }, { name: "loss_pct", type: "double", pii: null }] },
];

export const ROLES = ["Analyste", "Enquêteur", "Data engineer", "Responsable RGPD"] as const;
export type Role = (typeof ROLES)[number];
export const ACCESS: { resource: string; rights: Record<Role, "lecture" | "écriture" | "aucun"> }[] = [
  { resource: "Scores et raisons (Gold)", rights: { Analyste: "lecture", Enquêteur: "lecture", "Data engineer": "lecture", "Responsable RGPD": "lecture" } },
  { resource: "Identité et adresse", rights: { Analyste: "aucun", Enquêteur: "lecture", "Data engineer": "aucun", "Responsable RGPD": "lecture" } },
  { resource: "Résultats de contrôle", rights: { Analyste: "lecture", Enquêteur: "écriture", "Data engineer": "aucun", "Responsable RGPD": "lecture" } },
  { resource: "Tables Bronze brutes", rights: { Analyste: "aucun", Enquêteur: "aucun", "Data engineer": "écriture", "Responsable RGPD": "lecture" } },
  { resource: "Effacement RGPD", rights: { Analyste: "aucun", Enquêteur: "aucun", "Data engineer": "aucun", "Responsable RGPD": "écriture" } },
];

/* ---------- Live data from the GridGuard API ---------- */

/** "demo" until the API answers; then every export above is replaced by real Gold data. */
export let DATA_SOURCE: "demo" | "api" = "demo";
export type ModelInfo = { version?: string; algorithm?: string; as_of?: string; auc_roc?: number; auc_pr?: number; precision_at_100?: number; precision_at_1000?: number; base_rate?: number };
export let MODEL: ModelInfo = {};
export let LOSS_MONTH: string | null = null;
export let EXPECTATIONS_AT: string | null = null;
export let ENERGY: { day: string; a: number; b: number }[] = [];

export type Snapshot = {
  asOf: string;
  lossMonth: string | null;
  districts: District[];
  customers: Omit<Customer, "seed" | "firstName" | "lastName" | "street" | "meter">[];
  highRisk: number;
  totalCustomers: number;
  cube: CubeCell[];
  months: string[];
  expectations: Expectation[];
  expectationsAt: string | null;
  catalog: CatalogTable[];
  model: ModelInfo;
  hitCalibration: number;
  energy: { day: string; a: number; b: number }[];
};

// shortcut: module-level live bindings swapped once per snapshot; the provider remounts the tree after each swap.
export function applySnapshot(s: Snapshot) {
  DATA_SOURCE = "api";
  DISTRICTS = s.districts;
  DISTRICT_BY_ID = Object.fromEntries(DISTRICTS.map((d) => [d.id, d]));
  TOTAL_CUSTOMERS = s.totalCustomers;
  SERIES_END = new Date(`${s.asOf}T12:00:00`);
  CUSTOMERS = s.customers.map((c) => ({ ...c, seed: 0, firstName: "", lastName: "", street: "", meter: "" }) as Customer);
  CUSTOMER_BY_ID = Object.fromEntries(CUSTOMERS.map((c) => [c.id, c]));
  HIGH_RISK = s.highRisk;
  CUBE = s.cube;
  MONTHS = s.months;
  EXPECTATIONS = s.expectations;
  EXPECTATIONS_AT = s.expectationsAt;
  CATALOG = s.catalog;
  MODEL = s.model;
  LOSS_MONTH = s.lossMonth;
  HIT_CALIBRATION = s.hitCalibration || HIT_CALIBRATION;
  ENERGY = s.energy;
}

/** Full file of one customer (series, expected profile, identity when the role allows it). */
export type CustomerFile = Customer & { asOf: string; series: (number | null)[]; expected: number[]; modelVersion: string };
