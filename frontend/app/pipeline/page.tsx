"use client";

import Link from "next/link";
import { motion } from "motion/react";
import { PipelineFlow } from "@/components/PipelineFlow";
import { Button, PageHead, Rolling, SectionTitle } from "@/components/ui";
import { useLive } from "@/lib/live";
import { EXPECTATIONS } from "@/lib/data";
import { int } from "@/lib/format";

const TASKS = ["ingest_bronze", "ge_validate", "build_silver", "build_gold", "train_gbt", "evaluate", "register_model", "score_customers"];

export default function Pipeline() {
  const { counters, paused, batch, runBatch, mode } = useLive();
  const running = batch.status === "running";
  const passed = EXPECTATIONS.filter((e) => e.passPct === 100).length;
  const rejected = mode === "api" ? counters.quarantine : EXPECTATIONS.reduce((s, e) => s + e.rejected, 0) + (counters.quarantine - 1284);
  const real = mode === "api" && batch.tasks.length > 0;
  const tasks = real ? batch.tasks.map((t) => t.id) : TASKS;
  const gePct = `${((1 - rejected / counters.bronze) * 100).toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })} %`;
  const current = running ? Math.min(tasks.length - 1, Math.floor((batch.progress / 100) * tasks.length)) : -1;
  const stateOf = (i: number) => {
    if (!real) return running ? (i < current ? "ok" : i === current ? "run" : "wait") : "ok";
    const st = batch.tasks[i].state;
    return st === "success" ? "ok" : st === "running" ? "run" : st === "failed" || st === "upstream_failed" ? "fail" : running ? "wait" : "ok";
  };

  return (
    <>
      <PageHead title="Pipeline en direct" issued="Architecture Lambda · médaillon Delta Lake sur MinIO · orchestré par Airflow">
        <Button onClick={runBatch} disabled={running}>
          {running ? `Recalcul batch · ${batch.progress} %` : batch.status === "failed" ? "Recalcul en échec · relancer" : "Lancer le recalcul batch"}
        </Button>
      </PageHead>

      <dl className="mb-8 grid grid-cols-2 border-y-2 border-ink sm:grid-cols-3 xl:grid-cols-6">
        {[
          ["Événements par seconde", <Rolling key="e" value={counters.eps} />],
          ["Lignes en Bronze", <Rolling key="b" value={counters.bronze} />],
          ["Lignes en Silver", <Rolling key="s" value={counters.silver} />],
          ["En quarantaine", <Rolling key="q" value={counters.quarantine} />],
          ["Scores en Gold", <span key="g" className="num">{int(counters.gold)}</span>],
          ["Dernier recalcul batch", <span key="l" className="num">{batch.lastRun}</span>],
        ].map(([label, value], i) => (
          <div key={i} className="border-rule p-3 [&:not(:last-child)]:border-r">
            <dt className="text-[13px] text-muted">{label}</dt>
            <dd className="font-display text-[26px] font-bold leading-tight">{value}</dd>
          </div>
        ))}
      </dl>

      <section aria-labelledby="schema-titre">
        <SectionTitle id="schema-titre" aside={paused ? "Flux en pause" : "Chaque point est un lot de relevés en mouvement"}>
          Du compteur au tableau de bord
        </SectionTitle>
        <div className="overflow-x-auto border-2 border-ink bg-panel p-2">
          <div className="min-w-[900px]">
            <PipelineFlow paused={paused} batchRunning={running} counters={counters} gePct={gePct} />
          </div>
        </div>
      </section>

      <div className="mt-10 grid gap-x-10 gap-y-8 lg:grid-cols-3">
        <section aria-labelledby="speed-titre">
          <SectionTitle id="speed-titre">Couche speed</SectionTitle>
          <p className="max-w-[60ch] text-[15px]">
            Spark Structured Streaming lit Kafka en continu, écrit Bronze, valide puis nettoie vers Silver et met à jour les agrégats
            temps réel de Gold. Les alertes de l&apos;écran Bulletin en sortent avec quelques secondes de latence.
          </p>
        </section>
        <section aria-labelledby="batch-titre">
          <SectionTitle id="batch-titre">Couche batch</SectionTitle>
          <p className="max-w-[60ch] text-[15px]">
            Chaque nuit, Spark recalcule tout l&apos;historique : profils de consommation, features et scores. La même bibliothèque{" "}
            <code className="bg-band px-1 text-[14px]">gridguard.features</code> sert aux deux couches, donc la logique métier n&apos;est écrite qu&apos;une fois.
          </p>
        </section>
        <section aria-labelledby="qualite-titre">
          <SectionTitle id="qualite-titre" aside={<Link href="/gouvernance" className="font-semibold text-ink">Détail</Link>}>
            Qualité à l&apos;entrée de Silver
          </SectionTitle>
          <p className="text-[15px]">
            <b className="num">{passed}</b> attentes Great Expectations sur <b className="num">{EXPECTATIONS.length}</b> passent à 100 %.
            Les lignes rejetées partent en quarantaine au lieu de bloquer le flux.
          </p>
        </section>
      </div>

      <section aria-labelledby="dag-titre" className="mt-10">
        <SectionTitle id="dag-titre" aside={running ? "Exécution en cours" : `Dernière exécution réussie à ${batch.lastRun}`}>
          DAG Airflow · gridguard_daily
        </SectionTitle>
        <ol className="flex flex-wrap items-center gap-y-3">
          {tasks.map((t, i) => {
            const state = stateOf(i);
            return (
              <li key={t} className="flex items-center">
                <div
                  className={`relative overflow-hidden border-2 px-3 py-2 font-mono text-[13px] ${
                    state === "ok" ? "border-vig-green bg-vig-green/10" : state === "run" ? "border-data bg-data/10" : state === "fail" ? "border-vig-red bg-vig-red/10" : "border-rule bg-panel text-muted"
                  }`}
                >
                  {state === "run" && (
                    <motion.span
                      aria-hidden="true"
                      className="absolute inset-y-0 left-0 w-full bg-data/15"
                      initial={{ x: "-100%" }}
                      animate={{ x: "100%" }}
                      transition={{ duration: 1.1, repeat: Infinity, ease: "linear" }}
                    />
                  )}
                  <span className="relative">{t}</span>
                  <span className="sr-only">{state === "ok" ? " : réussie" : state === "run" ? " : en cours" : state === "fail" ? " : en échec" : " : en attente"}</span>
                </div>
                {i < tasks.length - 1 && <span aria-hidden="true" className="mx-1.5 h-0.5 w-5 bg-ink/40" />}
              </li>
            );
          })}
        </ol>
      </section>
    </>
  );
}
