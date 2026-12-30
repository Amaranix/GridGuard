"use client";

import Link from "next/link";
import { useState } from "react";
import { LossMap } from "@/components/LossMap";
import { AlertFeed } from "@/components/AlertFeed";
import { EnergyChart } from "@/components/EnergyChart";
import { PageHead, Rolling, SectionTitle, Vigilance } from "@/components/ui";
import { useLive } from "@/lib/live";
import { CUSTOMERS, DATA_SOURCE, DISTRICTS, ENERGY, HIGH_RISK, LOSS_MONTH, SERIES_END, TOTAL_CUSTOMERS, DISTRICT_BY_ID } from "@/lib/data";
import { LEVELS, lossLevel, scoreLevel, type Level } from "@/lib/vigilance";
import { dec2, int, longDate, pct } from "@/lib/format";

export default function Bulletin() {
  const live = useLive();
  const [hover, setHover] = useState<string | null>(null);
  const issued = live.ready ? new Date(live.now) : null;

  const byLevel = (["rouge", "orange", "jaune", "vert"] as Level[]).map((l) => ({
    level: l,
    districts: DISTRICTS.filter((d) => lossLevel(d.loss) === l).sort((a, b) => b.loss - a.loss),
  }));
  const rate = (live.inspections.confirmed / live.inspections.done) * 100;
  const lastMinute = live.alerts.filter((a) => live.now - a.at < 60_000);
  const counts = lastMinute.reduce<Record<string, number>>((m, a) => ({ ...m, [a.district]: (m[a.district] ?? 0) + 1 }), {});
  const top = Object.entries(counts).sort((a, b) => b[1] - a[1])[0];
  const busiest = top && top[1] > 1 ? `${DISTRICT_BY_ID[top[0]].name}, ${top[1]} alertes` : null;
  const priorities = CUSTOMERS.filter((c) => !live.erased[c.id]).slice(0, 6);
  const real = DATA_SOURCE === "api";
  const monthLabel = LOSS_MONTH ? new Date(`${LOSS_MONTH}-15`).toLocaleDateString("fr-FR", { month: "long", year: "numeric" }) : "";
  const front = byLevel[0].districts.length ? byLevel[0].districts : [...DISTRICTS].sort((a, b) => b.loss - a.loss).slice(0, 3);

  return (
    <>
      <PageHead
        title="Bulletin des pertes"
        issued={
          issued
            ? `Émis le ${longDate(issued)} à ${issued.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })} · réseau basse tension de Casablanca · ${int(TOTAL_CUSTOMERS)} compteurs`
            : "Réseau basse tension de Casablanca"
        }
      />

      <div className="grid gap-x-8 gap-y-8 xl:grid-cols-[minmax(0,1fr)_400px]">
        <section aria-labelledby="carte-titre" className="min-w-0 xl:col-start-1 xl:row-start-1">
          <SectionTitle id="carte-titre" aside={`Isolignes de pertes, en % de l'énergie injectée · ${real ? `mois ${monthLabel}, cube Gold` : "valeurs simulées"}`}>
            Pertes par quartier
          </SectionTitle>
          <p className="mb-3 max-w-[75ch] text-[16px] leading-snug">
            <b>Front de pertes actif sur l&apos;est de Casablanca :</b>{" "}
            {front.map((d, i, arr) => `${d.name} (${pct(d.loss)})${i < arr.length - 2 ? ", " : i === arr.length - 2 ? " et " : ""}`).join("")}{" "}
            {byLevel[0].districts.length ? "dépassent 15 %." : "sont les quartiers les plus touchés."}
            {busiest && <> Activité la plus forte depuis une minute : <b>{busiest}</b>.</>}{" "}
            {!real && <span className="text-[13px] text-muted">(valeurs simulées)</span>}
          </p>
          {/* Phones: the newest alert and its action come before the map; the full feed follows below. */}
          <div className="mb-4 xl:hidden">
            <AlertFeed limit={1} onHover={setHover} />
          </div>
          <div className="overflow-hidden border-2 border-ink bg-sea">
            <LossMap bumps={live.bumps} alerts={live.alerts} highlight={hover} onHover={setHover} now={live.now} />
          </div>
          <div className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-[13px]">
            <span className="font-semibold">Seuils de vigilance</span>
            {(
              [
                ["vert", "moins de 8 %"],
                ["jaune", "8 à 12 %"],
                ["orange", "12 à 15 %"],
                ["rouge", "15 % et plus"],
              ] as [Level, string][]
            ).map(([l, t]) => (
              <span key={l} className="inline-flex items-center gap-2">
                <span className="h-3 w-6" style={{ background: LEVELS[l].bg }} aria-hidden="true" />
                {t}
              </span>
            ))}
            <span className="inline-flex items-center gap-2">
              <svg width="34" height="12" viewBox="0 0 34 12" aria-hidden="true">
                <path d="M0 10h34" stroke="#B3261E" strokeWidth="2.4" />
                <path d="M4 10l5 -8 5 8ZM20 10l5 -8 5 8Z" fill="#B3261E" />
              </svg>
              Front de pertes (16 %)
            </span>
            <span className="text-muted">Carte schématique, cellules de quartier approximatives</span>
          </div>
        </section>

        <aside className="flex min-w-0 flex-col gap-7 xl:col-start-2 xl:row-span-2 xl:row-start-1" aria-label="Vigilance et alertes">
          <section aria-labelledby="vig-titre">
            <SectionTitle id="vig-titre">Vigilance</SectionTitle>
            <div className="grid grid-cols-4 gap-1">
              {byLevel.map(({ level, districts }) => (
                <div key={level} className="px-2.5 py-2" style={{ background: LEVELS[level].bg, color: LEVELS[level].fg }}>
                  <div className="font-display text-[30px] font-bold leading-none">{districts.length}</div>
                  <div className="text-[13px] font-semibold">{LEVELS[level].label}</div>
                </div>
              ))}
            </div>
            <ul className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-[13px]">
              {byLevel[0].districts.map((d) => (
                <li key={d.id}>
                  <button
                    type="button"
                    onMouseEnter={() => setHover(d.id)}
                    onMouseLeave={() => setHover(null)}
                    onFocus={() => setHover(d.id)}
                    onBlur={() => setHover(null)}
                    className="font-semibold text-vig-red underline decoration-vig-red/30 underline-offset-2 hover:decoration-vig-red"
                  >
                    {d.name} {pct(d.loss)}
                  </button>
                </li>
              ))}
            </ul>
          </section>

          <p className="-mb-5 text-[12px] text-muted">
            {real ? `Scores au ${SERIES_END.toLocaleDateString("fr-FR")} · contrôles : backtest sur le jeu de test` : "Indicateurs simulés en attendant le pipeline"}
          </p>
          <section aria-label="Indicateurs" className="grid grid-cols-2 border-y-2 border-ink">
            <div className="border-b border-r border-rule p-3">
              <div className="text-[13px] text-muted">Pertes estimées, {real ? monthLabel : "novembre"}</div>
              <div className="font-display text-[28px] font-bold leading-tight">
                <Rolling value={live.counters.lossDH} /> <span className="text-[17px]">DH</span>
              </div>
            </div>
            <div className="border-b border-rule p-3">
              <div className="text-[13px] text-muted">Clients à risque élevé</div>
              <div className="font-display text-[28px] font-bold leading-tight">
                <span className="num">{int(HIGH_RISK)}</span>
              </div>
            </div>
            <div className="border-r border-rule p-3">
              <div className="text-[13px] text-muted">Contrôles réussis</div>
              <div className="font-display text-[28px] font-bold leading-tight text-vig-green">
                <span className="num">{pct(rate)}</span>
              </div>
              <div className="text-[12px] text-muted">contre 9 % au hasard</div>
            </div>
            <div className="p-3">
              <div className="text-[13px] text-muted">Alertes, dernière heure</div>
              <div className="font-display text-[28px] font-bold leading-tight">
                <Rolling value={live.counters.alertsHour} />
              </div>
            </div>
          </section>

          <section aria-labelledby="alertes-titre">
            <SectionTitle id="alertes-titre" aside={<Link href="/alertes" className="font-semibold text-ink">Toutes les alertes</Link>}>
              Alertes en direct
            </SectionTitle>
            <AlertFeed limit={6} onHover={setHover} />
          </section>
        </aside>

        <section aria-labelledby="energie-titre" className="min-w-0 xl:col-start-1 xl:row-start-2">
          <SectionTitle id="energie-titre" aside={real ? "MWh par jour, tout le réseau · gold.network_daily" : "MWh par pas de 10 min · couche speed"}>
            Énergie injectée et facturée
          </SectionTitle>
          {real && ENERGY.length > 1 ? (
            <EnergyChart tick={live.tick} data={ENERGY} from={new Date(ENERGY[0].day).toLocaleDateString("fr-FR", { day: "numeric", month: "short" })} to={new Date(ENERGY[ENERGY.length - 1].day).toLocaleDateString("fr-FR", { day: "numeric", month: "short" })} />
          ) : (
            <EnergyChart tick={live.tick} />
          )}
        </section>
      </div>

      <div className="mt-10">
        <section aria-labelledby="prio-titre">
          <SectionTitle id="prio-titre" aside={<Link href="/controles" className="font-semibold text-ink">Planifier la tournée</Link>}>
            À contrôler en priorité
          </SectionTitle>
          <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] border-collapse text-[14px]">
            <thead>
              <tr className="border-b-2 border-ink text-left text-[12px] uppercase tracking-[0.06em] text-muted">
                <th className="py-2 pr-3 font-semibold">Client</th>
                <th className="py-2 pr-3 font-semibold">Quartier</th>
                <th className="py-2 pr-3 font-semibold">Score</th>
                <th className="py-2 font-semibold">Raison principale</th>
              </tr>
            </thead>
            <tbody>
              {priorities.map((c) => (
                <tr
                  key={c.id}
                  className="border-b border-rule transition-colors duration-150 hover:bg-band"
                  onMouseEnter={() => setHover(c.district)}
                  onMouseLeave={() => setHover(null)}
                >
                  <td className="whitespace-nowrap py-2.5 pr-3">
                    <Link href={`/controles/${c.id}`} className="num font-semibold text-ink">{c.id}</Link>
                  </td>
                  <td className="py-2.5 pr-3">{DISTRICT_BY_ID[c.district].name}</td>
                  <td className="py-2.5 pr-3">
                    <Vigilance level={scoreLevel(c.score)} size="sm"><span className="num">{dec2(c.score)}</span></Vigilance>
                  </td>
                  <td className="py-2.5">{c.reasons[0].label}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </section>
      </div>
    </>
  );
}
