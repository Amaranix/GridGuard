"use client";

import Link from "next/link";
import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Button, PageHead, SectionTitle } from "@/components/ui";
import { useLive } from "@/lib/live";
import { ACCESS, CATALOG, CUSTOMERS, CUSTOMER_BY_ID, DATA_SOURCE, EXPECTATIONS, EXPECTATIONS_AT, ROLES, type CatalogTable } from "@/lib/data";
import { dec2, int } from "@/lib/format";

const LAYER_BAND = { Bronze: "#9A5B24", Silver: "#6B7A88", Gold: "#B8901B" } as const;

function lineage(name: string) {
  const up = new Set<string>();
  const down = new Set<string>();
  const walkUp = (n: string) => CATALOG.find((t) => t.name === n)?.from.forEach((f) => !up.has(f) && (up.add(f), walkUp(f)));
  const walkDown = (n: string) => CATALOG.filter((t) => t.from.includes(n)).forEach((t) => !down.has(t.name) && (down.add(t.name), walkDown(t.name)));
  walkUp(name);
  walkDown(name);
  return new Set([name, ...up, ...down]);
}

const ERASE_STEPS = (hash: string) => [
  { label: "Demande vérifiée et horodatée", code: `INSERT INTO rgpd.requests VALUES ('${hash}', 'effacement', now())` },
  { label: "Bronze : relevés et événements CDC supprimés", code: `DELETE FROM bronze.meter_readings WHERE customer_hash = '${hash}'` },
  { label: "Silver : identité et relevés nettoyés supprimés", code: `DELETE FROM silver.identities WHERE customer_hash = '${hash}'` },
  { label: "Gold : features et scores supprimés", code: `DELETE FROM gold.risk_scores WHERE customer_hash = '${hash}'` },
  { label: "Historique Delta purgé (time travel)", code: "VACUUM bronze.meter_readings RETAIN 0 HOURS" },
  { label: "Effacement consigné au registre", code: "rgpd.journal ← effacement exécuté" },
];

export default function Gouvernance() {
  const live = useLive();
  const [selected, setSelected] = useState<string | null>(null);
  const related = selected ? lineage(selected) : null;
  const [target, setTarget] = useState(CUSTOMERS[3].id);
  const [step, setStep] = useState(-1);
  const canErase = live.role === "Responsable RGPD";
  const hash = Math.abs([...target].reduce((h, ch) => (h * 31 + ch.charCodeAt(0)) | 0, 7)).toString(16).padStart(8, "0").slice(0, 8);
  const job = live.mode === "api" && live.eraseJob?.target === target ? live.eraseJob : null;
  // API mode: the steps are the real ones written by the Airflow erasure job; demo mode: a timed replay.
  const steps = ERASE_STEPS(hash).map((s, i) => (job?.steps[i] ? { ...s, code: job.steps[i].detail } : s));
  const known = Boolean(CUSTOMER_BY_ID[target]);
  const already = job ? job.status === "exécutée" : Boolean(live.erased[target]);
  const shown = job ? (already ? steps.length : job.steps.length) : step;

  const runErase = () => {
    if (live.mode === "api") {
      live.erase(target);
      return;
    }
    setStep(0);
    let i = 0;
    const id = setInterval(() => {
      i += 1;
      setStep(i);
      if (i >= steps.length) {
        clearInterval(id);
        live.erase(target);
      }
    }, 700);
  };

  return (
    <>
      <PageHead title="Gouvernance et RGPD" issued="Qualité des données, catalogue, droits d'accès et droit à l'effacement · RGPD et loi 09-08 (CNDP)" />

      <nav aria-label="Sections" className="mb-8 flex flex-wrap gap-2 text-[14px] font-semibold">
        {[
          ["#qualite", "Qualité"],
          ["#catalogue", "Catalogue et lignage"],
          ["#acces", "Accès par rôle"],
          ["#effacement", "Droit à l'effacement"],
        ].map(([h, l]) => (
          <a key={h} href={h} className="border border-ink/25 bg-panel px-3 py-2 text-ink no-underline hover:border-ink">{l}</a>
        ))}
      </nav>

      <section id="qualite" aria-labelledby="q-titre" className="scroll-mt-24">
        <SectionTitle id="q-titre" aside={`Great Expectations · appliqué à l'entrée de Silver · ${EXPECTATIONS_AT ? `dernier lot validé le ${new Date(EXPECTATIONS_AT).toLocaleString("fr-FR")}` : "lot du jour"}`}>Qualité</SectionTitle>
        <div className="overflow-x-auto border-t-2 border-ink">
          <table className="w-full min-w-[860px] border-collapse text-[14px]">
            <thead>
              <tr className="border-b border-ink text-left text-[12px] uppercase tracking-[0.06em] text-muted">
                <th className="py-2.5 pr-3 font-semibold">Attente</th>
                <th className="py-2.5 pr-3 font-semibold">Table · colonne</th>
                <th className="py-2.5 pr-3 font-semibold">Gravité</th>
                <th className="w-56 py-2.5 pr-3 font-semibold">Réussite</th>
                <th className="py-2.5 text-right font-semibold">Rejetées</th>
              </tr>
            </thead>
            <tbody>
              {EXPECTATIONS.map((e) => (
                <tr key={e.name + e.column} className="border-b border-rule">
                  <td className="py-2.5 pr-3 font-mono text-[13px]">{e.name}</td>
                  <td className="py-2.5 pr-3">{e.table} · {e.column}</td>
                  <td className="py-2.5 pr-3">{e.severity}</td>
                  <td className="py-2.5 pr-3">
                    {/* every rate sits above 99.5 %, so a bar would say nothing: state + exact rate instead */}
                    <span className="inline-flex items-center gap-2">
                      <span
                        className={`px-1.5 text-[12px] font-semibold ${e.passPct === 100 ? "bg-vig-green text-ink" : "bg-vig-orange text-ink"}`}
                      >
                        {e.passPct === 100 ? "Réussie" : "Partielle"}
                      </span>
                      <span className="num font-semibold">{e.passPct.toLocaleString("fr-FR")} %</span>
                    </span>
                  </td>
                  <td className="num py-2.5 text-right">{e.rejected ? int(e.rejected) : "0"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-2 text-[13px] text-muted">Une attente bloquante qui échoue envoie la ligne en quarantaine ; une attente d&apos;alerte notifie sans bloquer.</p>
      </section>

      <section id="catalogue" aria-labelledby="c-titre" className="mt-12 scroll-mt-24">
        <SectionTitle id="c-titre" aside={selected ? <button type="button" onClick={() => setSelected(null)} className="font-semibold text-ink underline">Effacer la sélection</button> : "Choisissez une table pour suivre son lignage"}>
          Catalogue et lignage
        </SectionTitle>
        <div className="grid gap-6 lg:grid-cols-3">
          {(["Bronze", "Silver", "Gold"] as const).map((layer) => (
            <div key={layer}>
              <h3 className="mb-2 border-b-[6px] pb-1 font-display text-[17px] font-bold uppercase tracking-[0.04em]" style={{ borderColor: LAYER_BAND[layer] }}>
                {layer}
              </h3>
              <ul className="space-y-3">
                {CATALOG.filter((t) => t.layer === layer).map((t: CatalogTable) => {
                  const on = !related || related.has(t.name);
                  return (
                    <li key={t.name}>
                      <button
                        type="button"
                        aria-pressed={selected === t.name}
                        onClick={() => setSelected(selected === t.name ? null : t.name)}
                        className={`w-full border-2 bg-panel p-3 text-left transition-[opacity,border-color] duration-300 ${selected === t.name ? "border-ink" : "border-rule hover:border-ink/50"} ${on ? "opacity-100" : "opacity-35"}`}
                      >
                        <span className="block font-mono text-[14px] font-semibold">{t.name}</span>
                        <span className="mt-0.5 block text-[13px] text-muted">
                          {t.rows} lignes · conservation {t.retention} · depuis {t.from.join(", ")}
                        </span>
                        <span className="mt-2 flex flex-wrap gap-1.5">
                          {t.columns.map((col) => (
                            <span
                              key={col.name}
                              className={`px-1.5 py-0.5 font-mono text-[12px] ${col.pii === "directe" ? "bg-vig-red text-white" : col.pii === "indirecte" ? "bg-vig-orange/25 text-ink" : "bg-band text-ink"}`}
                            >
                              {col.name}
                            </span>
                          ))}
                        </span>
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
        <p className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-muted">
          <span className="inline-flex items-center gap-2"><span className="h-3 w-5 bg-vig-red" aria-hidden="true" />Donnée personnelle directe</span>
          <span className="inline-flex items-center gap-2"><span className="h-3 w-5 bg-vig-orange/25" aria-hidden="true" />Donnée personnelle indirecte (pseudonymisée)</span>
          <span>{DATA_SOURCE === "api" ? "Volumes, versions et schémas lus en direct dans le journal Delta de chaque table." : "Catalogue de démonstration."}</span>
        </p>
      </section>

      <section id="acces" aria-labelledby="a-titre" className="mt-12 scroll-mt-24">
        <SectionTitle id="a-titre" aside={`Votre rôle actuel : ${live.role}`}>Accès par rôle</SectionTitle>
        <div className="overflow-x-auto border-t-2 border-ink">
          <table className="w-full min-w-[760px] border-collapse text-[14px]">
            <thead>
              <tr className="border-b border-ink text-left text-[12px] uppercase tracking-[0.06em] text-muted">
                <th className="py-2.5 pr-3 font-semibold">Ressource</th>
                {ROLES.map((r) => (
                  <th key={r} className={`px-3 py-2.5 font-semibold ${r === live.role ? "bg-vig-yellow/35 text-ink" : ""}`}>{r}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {ACCESS.map((a) => (
                <tr key={a.resource} className="border-b border-rule">
                  <th scope="row" className="py-2.5 pr-3 text-left font-semibold">{a.resource}</th>
                  {ROLES.map((r) => (
                    <td key={r} className={`px-3 py-2.5 ${r === live.role ? "bg-vig-yellow/20" : ""} ${a.rights[r] === "aucun" ? "text-muted" : "font-semibold"}`}>
                      {a.rights[r]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section id="effacement" aria-labelledby="e-titre" className="mt-12 scroll-mt-24">
        <SectionTitle id="e-titre" aside="Article 17 du RGPD · loi 09-08">Droit à l&apos;effacement</SectionTitle>
        <div className="grid gap-8 lg:grid-cols-[360px_minmax(0,1fr)]">
          <div className="space-y-3">
            <label className="flex flex-col gap-1.5 text-[13px] font-medium text-muted">
              Client concerné
              <input
                value={target}
                onChange={(e) => {
                  setTarget(e.target.value.trim().toUpperCase());
                  setStep(-1);
                }}
                className="num h-10 rounded-sm border border-ink/30 bg-panel px-2 text-[15px] text-ink"
                aria-describedby="erase-help"
              />
            </label>
            <Button variant="danger" className="w-full" disabled={!canErase || !known || already || Boolean(job) || (step >= 0 && step < steps.length)} onClick={runErase}>
              Exécuter l&apos;effacement
            </Button>
            <p id="erase-help" className="text-[13px] text-muted" aria-live="polite">
              {!known
                ? "Identifiant inconnu : saisissez un identifiant de la forme C-7F3A21."
                : already
                  ? "Ce client a déjà été effacé : il a disparu des alertes, de la tournée et des scores."
                  : canErase
                    ? `Score actuel ${dec2(CUSTOMER_BY_ID[target].score)}. L'effacement retire le client de toutes les couches et de l'application.`
                    : "Seul le rôle Responsable RGPD peut exécuter un effacement. Pour la démonstration, changez de rôle dans la barre du haut (sur grand écran)."}
            </p>
            {already && (
              <Link href={`/controles/${target}`} className="inline-block text-[14px] font-semibold text-ink">
                Vérifier le dossier du client
              </Link>
            )}
          </div>

          <ol className="border-l-2 border-ink" aria-label="Étapes de l'effacement">
            {steps.map((s, i) => {
              const done = already || shown > i;
              const doing = !already && shown === i;
              return (
                <li key={s.label} className="relative py-2.5 pl-6">
                  <span
                    aria-hidden="true"
                    className={`absolute -left-[7px] top-[18px] h-3 w-3 rounded-full border-2 transition-colors duration-300 ${done ? "border-vig-green bg-vig-green" : doing ? "border-vig-red bg-panel" : "border-rule bg-panel"}`}
                  />
                  <div className={`font-semibold transition-colors duration-300 ${done ? "text-ink" : doing ? "text-vig-red" : "text-muted"}`}>
                    {s.label}
                    <span className="sr-only">{done ? " : terminé" : doing ? " : en cours" : " : en attente"}</span>
                  </div>
                  <AnimatePresence>
                    {(done || doing) && (
                      <motion.code
                        initial={{ opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: "auto" }}
                        className="mt-1 block overflow-hidden bg-ink px-2 py-1 font-mono text-[13px] text-[#E6EDF3]"
                      >
                        {s.code}
                      </motion.code>
                    )}
                  </AnimatePresence>
                </li>
              );
            })}
          </ol>
        </div>

        {Object.keys(live.erased).length > 0 && (
          <div className="mt-6">
            <h3 className="font-display text-[17px] font-bold uppercase">Journal des effacements</h3>
            <ul className="mt-2 divide-y divide-rule border-y border-rule text-[14px]">
              {Object.entries(live.erased).map(([id, at]) => (
                <li key={id} className="flex justify-between py-2">
                  <span className="num font-semibold">{id}</span>
                  <span className="text-muted">{new Date(at).toLocaleString("fr-FR")}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </>
  );
}
