"use client";

import Link from "next/link";
import { useId, useMemo, useState } from "react";
import { LossMap } from "@/components/LossMap";
import { Button, PageHead, SectionTitle, Vigilance } from "@/components/ui";
import { useLive } from "@/lib/live";
import { CUSTOMERS, DATA_SOURCE, DISTRICTS, DISTRICT_BY_ID, hitProbability, MODEL } from "@/lib/data";
import { scoreLevel } from "@/lib/vigilance";
import { dec1, dec2, int } from "@/lib/format";

const BASE_RATE = 0.09; // share of fraudsters in SGCC, the "random inspection" baseline

export default function Controles() {
  const live = useLive();
  const capId = useId();
  const [capacity, setCapacity] = useState(50);
  const [district, setDistrict] = useState("");
  const [hover, setHover] = useState<string | null>(null);

  const ranked = useMemo(
    () => CUSTOMERS.filter((c) => !live.erased[c.id] && (!district || c.district === district)),
    [live.erased, district],
  );
  const k = Math.max(1, Math.min(capacity || 1, 200));
  const round = ranked.slice(0, k);
  const expected = round.reduce((s, c) => s + hitProbability(c.score), 0);
  const unplanned = round.filter((c) => !live.planned[c.id]);

  return (
    <>
      <PageHead title="Contrôles" issued="Tournée de la semaine · classement du modèle GBT · le score aide à décider, l'enquêteur décide">
        <Button onClick={() => unplanned.forEach((c) => live.plan(c.id))} disabled={unplanned.length === 0}>
          {unplanned.length ? `Planifier les ${int(unplanned.length)} contrôles de la tournée` : "Tournée planifiée"}
        </Button>
      </PageHead>

      <div className="grid gap-x-8 gap-y-8 xl:grid-cols-[minmax(0,1fr)_440px]">
        <section aria-labelledby="liste-titre" className="min-w-0">
          <div className="mb-4 flex flex-wrap items-end gap-x-6 gap-y-3">
            <label htmlFor={capId} className="flex flex-col gap-1.5 text-[13px] font-medium text-muted">
              Contrôles possibles cette semaine
              <input
                id={capId}
                type="number"
                min={1}
                max={200}
                value={capacity}
                onChange={(e) => setCapacity(Number(e.target.value))}
                className="num h-10 w-28 rounded-sm border border-ink/30 bg-panel px-2 text-[15px] text-ink"
              />
            </label>
            <label className="flex flex-col gap-1.5 text-[13px] font-medium text-muted">
              Quartier
              <select value={district} onChange={(e) => setDistrict(e.target.value)} className="h-10 min-w-48 rounded-sm border border-ink/30 bg-panel px-2 text-[15px] text-ink">
                <option value="">Tous les quartiers</option>
                {DISTRICTS.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </label>
          </div>

          <SectionTitle id="liste-titre" aside={`${int(round.length)} premiers sur ${int(ranked.length)} clients scorés`}>
            Tournée prioritaire
          </SectionTitle>
          <div className="overflow-x-auto border-t-2 border-ink">
            <table className="w-full min-w-[760px] border-collapse text-[14px]">
              <thead>
                <tr className="border-b border-ink text-left text-[12px] uppercase tracking-[0.06em] text-muted">
                  <th className="py-2.5 pr-3 font-semibold">Rang</th>
                  <th className="py-2.5 pr-3 font-semibold">Client</th>
                  <th className="py-2.5 pr-3 font-semibold">Quartier</th>
                  <th className="py-2.5 pr-3 font-semibold">Score</th>
                  <th className="py-2.5 pr-3 font-semibold">Raison principale</th>
                  <th className="py-2.5 font-semibold">Statut</th>
                </tr>
              </thead>
              <tbody>
                {round.map((c, i) => {
                  const result = live.results[c.id];
                  return (
                    <tr
                      key={c.id}
                      onMouseEnter={() => setHover(c.district)}
                      onMouseLeave={() => setHover(null)}
                      className="border-b border-rule transition-colors duration-150 hover:bg-band"
                    >
                      <td className="num py-2.5 pr-3 text-muted">{i + 1}</td>
                      <td className="py-2.5 pr-3">
                        <Link href={`/controles/${c.id}`} className="num font-semibold text-ink" onFocus={() => setHover(c.district)} onBlur={() => setHover(null)}>
                          {c.id}
                        </Link>
                      </td>
                      <td className="py-2.5 pr-3">{DISTRICT_BY_ID[c.district].name}</td>
                      <td className="py-2.5 pr-3">
                        <Vigilance level={scoreLevel(c.score)} size="sm"><span className="num">{dec2(c.score)}</span></Vigilance>
                      </td>
                      <td className="py-2.5 pr-3">{c.reasons[0].label}</td>
                      <td className="py-2 whitespace-nowrap">
                        {result ? (
                          <span className={`px-1.5 py-0.5 text-[13px] font-semibold ${result === "fraude" ? "bg-vig-red text-white" : "bg-vig-green/15 text-ink"}`}>{result === "fraude" ? "Fraude confirmée" : "Conforme"}</span>
                        ) : live.planned[c.id] ? (
                          <span className="bg-vig-green/15 px-1.5 py-0.5 text-[13px] font-semibold text-ink">Planifié</span>
                        ) : (
                          <button type="button" onClick={() => live.plan(c.id)} className="h-8 rounded-sm border border-ink/25 px-2.5 text-[13px] font-semibold hover:border-ink hover:bg-panel">
                            Planifier
                          </button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {ranked.length === 0 && <p className="py-8 text-center text-muted">Aucun client scoré dans ce quartier.</p>}
        </section>

        <aside className="flex flex-col gap-6 xl:sticky xl:top-24 xl:self-start" aria-label="Rendement de la tournée">
          <section aria-labelledby="rend-titre" className="border-y-2 border-ink py-4">
            <SectionTitle id="rend-titre">Rendement attendu</SectionTitle>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <div className="text-[13px] text-muted">Avec GridGuard</div>
                <div className="font-display text-[34px] font-bold leading-tight text-vig-green">
                  <span className="num">{dec1(expected)}</span>
                </div>
                <div className="text-[13px] text-muted">fraudes attendues sur {int(k)} contrôles</div>
              </div>
              <div>
                <div className="text-[13px] text-muted">Au hasard</div>
                <div className="font-display text-[34px] font-bold leading-tight text-muted">
                  <span className="num">{dec1(k * BASE_RATE)}</span>
                </div>
                <div className="text-[13px] text-muted">avec 9 % de fraudeurs</div>
              </div>
            </div>
            <div className="mt-4 space-y-1.5" aria-hidden="true">
              <div className="h-3 bg-vig-green" style={{ width: `${Math.min(100, (expected / k) * 100)}%`, transition: "width 600ms var(--ease-out-expo)" }} />
              <div className="h-3 bg-[#8C99A5]" style={{ width: `${BASE_RATE * 100}%` }} />
            </div>
            <p className="mt-3 text-[14px]">
              Le classement multiplie les fraudes trouvées par <b className="num">{dec1(expected / (k * BASE_RATE))}</b> à effort égal.
            </p>
            <p className="mt-1 text-[13px] text-muted">
              {DATA_SOURCE === "api"
                ? `Estimation calibrée sur le jeu de test du modèle v${MODEL.version} : ${Math.round((MODEL.precision_at_100 ?? 0) * 100)} % de fraudeurs parmi ses 100 premiers.`
                : "Estimation calibrée sur les 412 contrôles déjà réalisés (38 % de fraudes confirmées). Valeurs simulées."}
            </p>
          </section>
          <section aria-labelledby="mini-carte">
            <SectionTitle id="mini-carte" aside="Survolez une ligne">Où va la tournée</SectionTitle>
            <div className="border-2 border-ink">
              <LossMap bumps={live.bumps} alerts={[]} highlight={hover} onHover={setHover} now={live.now} />
            </div>
          </section>
        </aside>
      </div>
    </>
  );
}
