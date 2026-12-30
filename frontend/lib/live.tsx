"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { applySnapshot, CUSTOMERS, CUSTOMER_BY_ID, mulberry32, type Role, type Snapshot } from "./data";
import { scoreLevel, type Level } from "./vigilance";

export type Alert = { id: number; customerId: string; district: string; score: number; reason: string; level: Level; at: number };
export type Outcome = "fraude" | "conforme";
export type EraseStep = { label: string; detail: string; at: string };
export type EraseJob = { request: number; target: string; status: string; steps: EraseStep[] };
export type BatchTask = { id: string; state: string | null };
type Counters = { eps: number; bronze: number; silver: number; quarantine: number; gold: number; alertsHour: number; lossDH: number };

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Live = {
  ready: boolean;
  mode: "demo" | "api";
  apiError: string | null;
  now: number;
  tick: number;
  paused: boolean;
  togglePause: () => void;
  alerts: Alert[];
  bumps: Record<string, number>;
  counters: Counters;
  role: Role;
  setRole: (r: Role) => void;
  planned: Record<string, number>;
  plan: (id: string) => void;
  results: Record<string, Outcome>;
  record: (id: string, o: Outcome) => void;
  erased: Record<string, number>;
  erase: (id: string) => void;
  eraseJob: EraseJob | null;
  inspections: { done: number; confirmed: number };
  batch: { status: "idle" | "running" | "done" | "failed"; progress: number; lastRun: string; tasks: BatchTask[] };
  runBatch: () => void;
  api: (path: string, init?: RequestInit) => Promise<Response>;
};

const Ctx = createContext<Live | null>(null);
const ALERT_EVERY_MS = 2500;
const DEMO_COUNTERS: Counters = { eps: 2300, bronze: 43_912_406, silver: 43_611_020, quarantine: 1284, gold: 42_372, alertsHour: 182, lossDH: 4_816_230 };
const without = <T,>(m: Record<string, T>, id: string) => Object.fromEntries(Object.entries(m).filter(([k]) => k !== id));
const hhmm = (d: Date) => d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });

export function LiveProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(false);
  const [mode, setMode] = useState<"demo" | "api">("demo");
  const [apiError, setApiError] = useState<string | null>(null);
  const [version, setVersion] = useState(0);
  const [now, setNow] = useState(0);
  const [paused, setPaused] = useState(false);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [bumps, setBumps] = useState<Record<string, number>>({});
  const [tick, setTick] = useState(0);
  const [role, setRole] = useState<Role>("Analyste");
  const [planned, setPlanned] = useState<Record<string, number>>({});
  const [results, setResults] = useState<Record<string, Outcome>>({});
  const [erased, setErased] = useState<Record<string, number>>({});
  const [eraseJob, setEraseJob] = useState<EraseJob | null>(null);
  const [baseInspections, setBaseInspections] = useState({ done: 412, confirmed: 157 });
  const [counters, setCounters] = useState<Counters>(DEMO_COUNTERS);
  const [batch, setBatch] = useState<Live["batch"]>({ status: "idle", progress: 0, lastRun: "02:00", tasks: [] });
  const rnd = useRef(mulberry32(7));
  const nextId = useRef(1);
  const erasedRef = useRef(erased);
  const pausedRef = useRef(paused);
  useEffect(() => {
    erasedRef.current = erased;
    pausedRef.current = paused;
  }, [erased, paused]);

  const api = useCallback(
    (path: string, init?: RequestInit) =>
      fetch(`${API_URL}${path}`, { ...init, headers: { "Content-Type": "application/json", "X-Role": encodeURIComponent(role), ...(init?.headers ?? {}) } }),
    [role], // a new function per role, so screens that depend on it refetch with the new rights
  );

  const pushAlert = useCallback((a: Alert) => {
    setAlerts((prev) => [a, ...prev.filter((x) => x.id !== a.id)].slice(0, 60));
    setBumps((prev) => {
      const next: Record<string, number> = {};
      for (const [k, v] of Object.entries(prev)) if (v * 0.82 > 0.05) next[k] = v * 0.82;
      next[a.district] = (next[a.district] ?? 0) + 0.9;
      return next;
    });
    setTick((t) => t + 1);
  }, []);

  /* ---------- demo mode: synthetic alerts, used only when the API is unreachable ---------- */
  const makeAlert = useCallback((at: number): Alert => {
    const r = rnd.current;
    const pool = CUSTOMERS.slice(0, 600);
    let c = pool[Math.floor(Math.pow(r(), 1.8) * pool.length)];
    for (let guard = 0; erasedRef.current[c.id] && guard < 20; guard++) c = pool[Math.floor(r() * pool.length)];
    return { id: nextId.current++, customerId: c.id, district: c.district, score: c.score, reason: c.reasons[0].label, level: scoreLevel(c.score), at };
  }, []);

  // Mount: try the API; fall back to the demo data set if it does not answer.
  useEffect(() => {
    let cancelled = false;
    let source: EventSource | null = null;
    (async () => {
      try {
        const r = await fetch(`${API_URL}/api/snapshot`, { cache: "no-store" });
        if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail ?? `HTTP ${r.status}`);
        const s: Snapshot & { planned: Record<string, number>; results: Record<string, Outcome>; erased: Record<string, number>; inspections: { done: number; confirmed: number }; counters: Counters } = await r.json();
        if (cancelled) return;
        applySnapshot(s);
        setPlanned(s.planned);
        setResults(s.results);
        setErased(s.erased);
        setBaseInspections({ done: s.inspections.done - Object.keys(s.results).length, confirmed: s.inspections.confirmed - Object.values(s.results).filter((v) => v === "fraude").length });
        setCounters(s.counters);
        setMode("api");
        setVersion((v) => v + 1);
        setNow(Date.now());
        setReady(true);
        source = new EventSource(`${API_URL}/api/stream`);
        source.addEventListener("history", (e) => setAlerts(JSON.parse((e as MessageEvent).data)));
        source.addEventListener("alert", (e) => {
          if (!pausedRef.current) pushAlert(JSON.parse((e as MessageEvent).data));
        });
        source.addEventListener("counters", (e) => {
          const c = JSON.parse((e as MessageEvent).data);
          if (!pausedRef.current) setCounters(c);
        });
      } catch (e) {
        if (cancelled) return;
        setApiError(e instanceof Error ? e.message : String(e));
        const t = Date.now();
        setNow(t);
        setAlerts(Array.from({ length: 8 }, (_, i) => makeAlert(t - (8 - i) * ALERT_EVERY_MS)).reverse());
        setReady(true);
      }
    })();
    return () => {
      cancelled = true;
      source?.close();
    };
  }, [makeAlert, pushAlert]);

  // Clock: always runs, even when the feed is paused.
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);

  // Demo feed only.
  useEffect(() => {
    if (paused || !ready || mode === "api") return;
    const id = setInterval(() => {
      pushAlert(makeAlert(Date.now()));
      setCounters((c) => ({ ...c, eps: 2300 + Math.round(260 * Math.random()), bronze: c.bronze + 6045, silver: c.silver + 6031, alertsHour: c.alertsHour + 1, lossDH: c.lossDH + 1370 }));
    }, ALERT_EVERY_MS);
    return () => clearInterval(id);
  }, [paused, ready, mode, makeAlert, pushAlert]);

  // Follow an erasure run by Airflow, step by step.
  useEffect(() => {
    if (!eraseJob || eraseJob.status === "exécutée" || mode !== "api") return;
    const id = setInterval(async () => {
      const r = await api("/api/rgpd/requests").catch(() => null);
      if (!r?.ok) return;
      const req = ((await r.json()) as { id: number; status: string; steps: EraseStep[] }[]).find((x) => x.id === eraseJob.request);
      if (req) setEraseJob((j) => (j ? { ...j, status: req.status, steps: req.steps } : j));
    }, 1500);
    return () => clearInterval(id);
  }, [eraseJob, mode, api]);

  // Follow the batch DAG while it runs.
  useEffect(() => {
    if (batch.status !== "running" || mode !== "api") return;
    const id = setInterval(async () => {
      const r = await api("/api/batch/status").catch(() => null);
      if (!r?.ok) return;
      const s: { state: string; end?: string; tasks: BatchTask[] } = await r.json();
      const done = s.tasks.filter((t) => t.state === "success").length;
      const progress = s.tasks.length ? Math.round((done / s.tasks.length) * 100) : 5;
      if (s.state === "success") setBatch({ status: "done", progress: 100, lastRun: hhmm(new Date(s.end ?? Date.now())), tasks: s.tasks });
      else if (s.state === "failed") setBatch((b) => ({ ...b, status: "failed", tasks: s.tasks }));
      else setBatch((b) => ({ ...b, progress, tasks: s.tasks }));
    }, 3000);
    return () => clearInterval(id);
  }, [batch.status, mode, api]);

  useEffect(() => {
    if (mode !== "api") return;
    api("/api/batch/status")
      .then((r) => r.json())
      .then((s: { state: string; end?: string; tasks: BatchTask[] }) => {
        if (s.state === "running" || s.state === "queued") setBatch({ status: "running", progress: 0, lastRun: "—", tasks: s.tasks });
        else if (s.end) setBatch({ status: "idle", progress: 0, lastRun: hhmm(new Date(s.end)), tasks: s.tasks });
      })
      .catch(() => undefined);
  }, [mode, api]);

  const runBatch = useCallback(() => {
    setBatch((b) => (b.status === "running" ? b : { ...b, status: "running", progress: 0 }));
    if (mode === "api") {
      const failed = () => setBatch((b) => ({ ...b, status: "failed" }));
      api("/api/batch/run", { method: "POST" }).then((r) => {
        if (!r.ok) failed();
      }, failed);
      return;
    }
    let p = 0;
    const id = setInterval(() => {
      p += 4;
      if (p >= 100) {
        clearInterval(id);
        setBatch((b) => ({ ...b, status: "done", progress: 100, lastRun: hhmm(new Date()) }));
      } else setBatch((b) => ({ ...b, progress: p }));
    }, 160);
  }, [mode, api]);

  const plan = useCallback(
    (id: string) => {
      setPlanned((p) => ({ ...p, [id]: Date.now() }));
      if (mode !== "api") return;
      const undo = () => setPlanned((p) => without(p, id));
      api(`/api/inspections/${id}/plan`, { method: "POST" }).then((r) => {
        if (!r.ok) undo();
      }, undo);
    },
    [mode, api],
  );

  const record = useCallback(
    (id: string, o: Outcome) => {
      setResults((r) => ({ ...r, [id]: o }));
      if (mode !== "api") return;
      const undo = () => setResults((r) => without(r, id));
      api(`/api/inspections/${id}/result`, { method: "POST", body: JSON.stringify({ outcome: o }) }).then((r) => {
        if (!r.ok) undo();
      }, undo);
    },
    [mode, api],
  );

  const erase = useCallback(
    (id: string) => {
      if (mode !== "api") {
        setErased((e) => ({ ...e, [id]: Date.now() }));
        return;
      }
      api(`/api/rgpd/erase/${id}`, { method: "POST" }).then(async (r) => {
        if (!r.ok) {
          setApiError((await r.json().catch(() => null))?.detail ?? "Effacement refusé");
          return;
        }
        const { request } = await r.json();
        setErased((e) => ({ ...e, [id]: Date.now() }));
        setEraseJob({ request, target: id, status: "reçue", steps: [] });
      });
    },
    [mode, api],
  );

  const value: Live = useMemo(
    () => ({
      ready,
      mode,
      apiError,
      now,
      tick,
      paused,
      togglePause: () => setPaused((p) => !p),
      alerts: alerts.filter((a) => !erased[a.customerId] && a.customerId),
      bumps,
      counters,
      role,
      setRole,
      planned,
      plan,
      results,
      record,
      erased,
      erase,
      eraseJob,
      inspections: (() => {
        const vals = Object.values(results);
        return { done: baseInspections.done + vals.length, confirmed: baseInspections.confirmed + vals.filter((v) => v === "fraude").length };
      })(),
      batch,
      runBatch,
      api,
    }),
    [ready, mode, apiError, now, tick, paused, alerts, erased, bumps, counters, role, planned, plan, results, record, erase, eraseJob, baseInspections, batch, runBatch, api],
  );

  // Remount the screens once real data replaces the demo set, so every memo recomputes.
  return (
    <Ctx.Provider value={value}>
      <div key={version} className="contents">
        {children}
      </div>
    </Ctx.Provider>
  );
}

export function useLive() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useLive must be used inside <LiveProvider>");
  return v;
}

export const customerOf = (id: string) => CUSTOMER_BY_ID[id];
