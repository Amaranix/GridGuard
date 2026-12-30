"use client";

import Link from "next/link";
import { useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { Button, PageHead, Vigilance } from "@/components/ui";
import { customerOf, useLive } from "@/lib/live";
import { DISTRICTS, DISTRICT_BY_ID } from "@/lib/data";
import { LEVELS, type Level } from "@/lib/vigilance";
import { dec2 } from "@/lib/format";

const ALL_LEVELS: Level[] = ["rouge", "orange", "jaune"];

export default function Alertes() {
  const { alerts, plan, planned, ready, paused, mode } = useLive();
  const reduce = useReducedMotion();
  const [levels, setLevels] = useState<Level[]>(ALL_LEVELS);
  const [district, setDistrict] = useState("");
  const [query, setQuery] = useState("");

  const shown = alerts.filter(
    (a) => levels.includes(a.level) && (!district || a.district === district) && (!query || a.customerId.toLowerCase().includes(query.trim().toLowerCase())),
  );
  const reset = () => {
    setLevels(ALL_LEVELS);
    setDistrict("");
    setQuery("");
  };
  const toggle = (l: Level) => setLevels((ls) => (ls.includes(l) ? ls.filter((x) => x !== l) : [...ls, l]));

  return (
    <>
      <PageHead title="Alertes" issued={`Flux temps réel de la couche speed · ${paused ? "en pause" : mode === "api" ? "alertes publiées à chaque jour simulé" : "une alerte toutes les 2,5 s"} · 60 dernières alertes conservées`} />

      <form className="mb-5 flex flex-wrap items-end gap-x-6 gap-y-4" onSubmit={(e) => e.preventDefault()} aria-label="Filtrer les alertes">
        <fieldset className="flex items-center gap-2">
          <legend className="mb-1.5 text-[13px] font-medium text-muted">Niveau</legend>
          {ALL_LEVELS.map((l) => {
            const on = levels.includes(l);
            return (
              <button
                key={l}
                type="button"
                aria-pressed={on}
                onClick={() => toggle(l)}
                className="h-10 rounded-sm border-2 px-3 text-[14px] font-semibold transition-colors duration-200"
                style={on ? { background: LEVELS[l].bg, color: LEVELS[l].fg, borderColor: LEVELS[l].bg } : { borderColor: "var(--color-rule)", color: "var(--color-muted)" }}
              >
                {LEVELS[l].label}
              </button>
            );
          })}
        </fieldset>
        <label className="flex flex-col gap-1.5 text-[13px] font-medium text-muted">
          Quartier
          <select value={district} onChange={(e) => setDistrict(e.target.value)} className="h-10 min-w-48 rounded-sm border border-ink/30 bg-panel px-2 text-[15px] text-ink">
            <option value="">Tous les quartiers</option>
            {DISTRICTS.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1.5 text-[13px] font-medium text-muted">
          Client
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="C-7F3A21"
            className="h-10 w-44 rounded-sm border border-ink/30 bg-panel px-2 text-[15px] text-ink placeholder:text-[#6B7884]"
          />
        </label>
        <p className="ml-auto text-[14px] text-muted" aria-live="polite">
          <b className="num text-ink">{shown.length}</b> alerte{shown.length > 1 ? "s" : ""} affichée{shown.length > 1 ? "s" : ""}
        </p>
      </form>

      <div className="overflow-x-auto border-t-2 border-ink">
        <table className="w-full min-w-[900px] border-collapse text-[14px]">
          <thead>
            <tr className="border-b border-ink text-left text-[12px] uppercase tracking-[0.06em] text-muted">
              <th className="py-2.5 pr-3 font-semibold">Heure</th>
              <th className="py-2.5 pr-3 font-semibold">Score</th>
              <th className="py-2.5 pr-3 font-semibold">Client</th>
              <th className="py-2.5 pr-3 font-semibold">Quartier</th>
              <th className="py-2.5 pr-3 font-semibold">Tarif</th>
              <th className="py-2.5 pr-3 font-semibold">Motif</th>
              <th className="py-2.5 font-semibold"><span className="sr-only">Action</span></th>
            </tr>
          </thead>
          <tbody>
            {!ready &&
              Array.from({ length: 8 }, (_, i) => (
                <tr key={i} aria-hidden="true">
                  <td colSpan={7} className="py-1"><div className="h-9 animate-pulse bg-band" /></td>
                </tr>
              ))}
            <AnimatePresence initial={false}>
              {shown.map((a) => {
                const c = customerOf(a.customerId);
                const isPlanned = Boolean(planned[a.customerId]);
                return (
                  <motion.tr
                    key={a.id}
                    layout="position"
                    initial={reduce ? false : { opacity: 0, backgroundColor: "rgba(242,194,48,0.4)" }}
                    animate={{ opacity: 1, backgroundColor: "rgba(242,194,48,0)" }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
                    className="border-b border-rule hover:bg-band"
                  >
                    <td className="num py-2.5 pr-3 text-muted">{new Date(a.at).toLocaleTimeString("fr-FR")}</td>
                    <td className="py-2.5 pr-3"><Vigilance level={a.level} size="sm"><span className="num">{dec2(a.score)}</span></Vigilance></td>
                    <td className="py-2.5 pr-3"><Link href={`/controles/${a.customerId}`} className="num font-semibold text-ink">{a.customerId}</Link></td>
                    <td className="py-2.5 pr-3">{DISTRICT_BY_ID[a.district].name}</td>
                    <td className="py-2.5 pr-3">{c?.tariff ?? "—"}</td>
                    <td className="py-2.5 pr-3">{a.reason}</td>
                    <td className="py-2 text-right">
                      <button
                        type="button"
                        disabled={isPlanned}
                        onClick={() => plan(a.customerId)}
                        className="h-8 whitespace-nowrap rounded-sm border border-ink/25 px-2.5 text-[13px] font-semibold transition-colors duration-200 hover:border-ink hover:bg-panel disabled:border-transparent disabled:bg-vig-green/15 disabled:text-ink"
                      >
                        {isPlanned ? "Planifié" : "Planifier le contrôle"}
                      </button>
                    </td>
                  </motion.tr>
                );
              })}
            </AnimatePresence>
          </tbody>
        </table>
      </div>

      {ready && shown.length === 0 && (
        <div className="border-b border-rule py-10 text-center">
          <p className="font-display text-[22px] font-bold uppercase">Aucune alerte avec ces filtres</p>
          <p className="mx-auto mt-1 max-w-[52ch] text-muted">
            Les alertes vertes ne sont jamais affichées : un score sous 0,70 ne justifie pas de contrôle. Élargissez le niveau ou le quartier.
          </p>
          <Button variant="ghost" className="mt-4" onClick={reset}>Réinitialiser les filtres</Button>
        </div>
      )}
    </>
  );
}
