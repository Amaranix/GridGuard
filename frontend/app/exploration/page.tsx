"use client";

import { useMemo, useState } from "react";
import { motion, useReducedMotion } from "motion/react";
import { PageHead, SectionTitle } from "@/components/ui";
import { CUBE, DATA_SOURCE, DISTRICTS, MONTHS, TARIFFS, type CubeCell, type Tariff } from "@/lib/data";
import { dec1, int } from "@/lib/format";

type Measure = "lossPct" | "lostMWh" | "lostDH";
type Rows = "district" | "tariff";

const MEASURES: Record<Measure, { label: string; unit: string; fmt: (n: number) => string; sql: string }> = {
  lossPct: { label: "Taux de pertes", unit: "%", fmt: dec1, sql: "SUM(lost_mwh) / SUM(injected_mwh) * 100 AS loss_pct" },
  lostMWh: { label: "Énergie perdue", unit: "MWh", fmt: int, sql: "SUM(lost_mwh) AS lost_mwh" },
  lostDH: { label: "Montant perdu", unit: "DH", fmt: int, sql: "SUM(lost_mwh) * 1000 * 1.18 AS lost_dh" },
};

const RAMP = ["#FBF3D0", "#F2C230", "#E8742A", "#B3261E"];
function ramp(t: number) {
  const x = Math.max(0, Math.min(0.9999, t)) * (RAMP.length - 1);
  const i = Math.floor(x);
  const f = x - i;
  const a = RAMP[i].match(/\w\w/g)!.map((h) => parseInt(h, 16));
  const b = RAMP[i + 1].match(/\w\w/g)!.map((h) => parseInt(h, 16));
  return `rgb(${a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(",")})`;
}

function aggregate(cells: CubeCell[], m: Measure) {
  const inj = cells.reduce((s, c) => s + c.injectedMWh, 0);
  const lost = cells.reduce((s, c) => s + c.lostMWh, 0);
  if (m === "lossPct") return inj ? (lost / inj) * 100 : 0;
  if (m === "lostMWh") return lost;
  return cells.reduce((s, c) => s + c.lostDH, 0);
}

export default function Exploration() {
  const [measure, setMeasure] = useState<Measure>("lossPct");
  const [rows, setRows] = useState<Rows>("district");
  const [tariff, setTariff] = useState<Tariff | "">("");
  const [sortDesc, setSortDesc] = useState(true);
  const reduce = useReducedMotion();

  const grid = useMemo(() => {
    const base = CUBE.filter((c) => rows === "tariff" || !tariff || c.tariff === tariff);
    const keys = rows === "district" ? DISTRICTS.map((d) => ({ key: d.id, label: d.name })) : TARIFFS.map((t) => ({ key: t, label: t }));
    const lines = keys.map((k) => {
      const mine = base.filter((c) => (rows === "district" ? c.district : c.tariff) === k.key);
      return { ...k, months: MONTHS.map((_, m) => aggregate(mine.filter((c) => c.month === m), measure)), total: aggregate(mine, measure) };
    });
    lines.sort((a, b) => (sortDesc ? b.total - a.total : a.total - b.total));
    const all = lines.flatMap((l) => l.months);
    return {
      lines,
      min: Math.min(...all),
      max: Math.max(...all),
      colTotals: MONTHS.map((_, m) => aggregate(base.filter((c) => c.month === m), measure)),
      grand: aggregate(base, measure),
    };
  }, [measure, rows, tariff, sortDesc]);

  const M = MEASURES[measure];
  const t = (v: number) => (grid.max === grid.min ? 0.5 : (v - grid.min) / (grid.max - grid.min));
  const dim = rows === "district" ? "district" : "tariff";
  const sql = `SELECT ${dim}, month,\n       ${M.sql}\nFROM gold.loss_cube\n${rows === "district" && tariff ? `WHERE tariff = '${tariff}'\n` : ""}GROUP BY ROLLUP(${dim}, month)\nORDER BY ${measure === "lossPct" ? "loss_pct" : measure === "lostMWh" ? "lost_mwh" : "lost_dh"} ${sortDesc ? "DESC" : "ASC"};`;

  return (
    <>
      <PageHead title="Exploration du cube" issued={`gold.loss_cube · quartier × mois × tarif · ${MONTHS[0]} à ${MONTHS[MONTHS.length - 1]} · Spark SQL`} />

      <form className="mb-6 flex flex-wrap items-end gap-x-6 gap-y-4" onSubmit={(e) => e.preventDefault()} aria-label="Paramètres du cube">
        <fieldset>
          <legend className="mb-1.5 text-[13px] font-medium text-muted">Mesure</legend>
          <div className="flex">
            {(Object.keys(MEASURES) as Measure[]).map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={measure === m}
                onClick={() => setMeasure(m)}
                className={`h-10 border-2 border-ink px-3 text-[14px] font-semibold transition-colors duration-200 [&:not(:first-child)]:-ml-0.5 ${measure === m ? "bg-ink text-white" : "bg-panel hover:bg-band"}`}
              >
                {MEASURES[m].label}
              </button>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend className="mb-1.5 text-[13px] font-medium text-muted">Lignes</legend>
          <div className="flex">
            {(["district", "tariff"] as Rows[]).map((r) => (
              <button
                key={r}
                type="button"
                aria-pressed={rows === r}
                onClick={() => setRows(r)}
                className={`h-10 border-2 border-ink px-3 text-[14px] font-semibold transition-colors duration-200 [&:not(:first-child)]:-ml-0.5 ${rows === r ? "bg-ink text-white" : "bg-panel hover:bg-band"}`}
              >
                {r === "district" ? "Quartier" : "Tarif"}
              </button>
            ))}
          </div>
        </fieldset>
        {rows === "district" && (
          <label className="flex flex-col gap-1.5 text-[13px] font-medium text-muted">
            Tarif
            <select value={tariff} onChange={(e) => setTariff(e.target.value as Tariff | "")} className="h-10 min-w-52 rounded-sm border border-ink/30 bg-panel px-2 text-[15px] text-ink">
              <option value="">Tous les tarifs</option>
              {TARIFFS.map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </label>
        )}
      </form>

      <section aria-labelledby="bandes-titre">
        <SectionTitle id="bandes-titre" aside={`${M.label} en ${M.unit} · plus la case est sombre, plus la perte est forte`}>
          Bandes de pertes
        </SectionTitle>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[980px] border-collapse text-[14px]">
            <thead>
              <tr className="border-b-2 border-ink text-[12px] uppercase tracking-[0.06em] text-muted">
                <th scope="col" className="py-2 pr-3 text-left font-semibold">{rows === "district" ? "Quartier" : "Tarif"}</th>
                {MONTHS.map((m) => (
                  <th key={m} scope="col" className="px-1 py-2 text-center font-semibold">{m}</th>
                ))}
                <th scope="col" className="py-2 pl-3 text-right font-semibold">
                  <button type="button" onClick={() => setSortDesc((s) => !s)} className="inline-flex items-center gap-1 uppercase" aria-label={`Trier par total, ordre ${sortDesc ? "croissant" : "décroissant"}`}>
                    Total
                    <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true" className={sortDesc ? "" : "rotate-180"}>
                      <path d="M1 3l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.6" />
                    </svg>
                  </button>
                </th>
              </tr>
            </thead>
            <tbody>
              {grid.lines.map((l, r) => (
                <motion.tr key={`${l.key}-${measure}-${tariff}`} layout="position" className="border-b border-paper">
                  <th scope="row" className="whitespace-nowrap py-0.5 pr-3 text-left font-semibold">{l.label}</th>
                  {l.months.map((v, m) => {
                    const tv = t(v);
                    return (
                      <td key={m} className="p-0.5">
                        <motion.div
                          title={`${l.label}, ${MONTHS[m]} : ${M.fmt(v)} ${M.unit}`}
                          initial={{ opacity: 0, scaleY: 0.3 }}
                          animate={{ opacity: 1, scaleY: 1 }}
                          transition={reduce ? { duration: 0 } : { duration: 0.45, delay: m * 0.035 + r * 0.012, ease: [0.16, 1, 0.3, 1] }}
                          className="num flex h-9 items-center justify-center text-[13px] font-semibold"
                          style={{ background: ramp(tv), color: tv > 0.62 ? "#FFFFFF" : "#17212B" }}
                        >
                          {M.fmt(v)}
                        </motion.div>
                      </td>
                    );
                  })}
                  <td className="num py-0.5 pl-3 text-right font-bold">{M.fmt(l.total)}</td>
                </motion.tr>
              ))}
              <tr className="border-t-2 border-ink">
                <th scope="row" className="py-2 pr-3 text-left font-bold uppercase">Total</th>
                {grid.colTotals.map((v, m) => (
                  <td key={m} className="num py-2 text-center font-bold">{M.fmt(v)}</td>
                ))}
                <td className="num py-2 pl-3 text-right font-bold">{M.fmt(grid.grand)}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section aria-labelledby="sql-titre" className="mt-10 max-w-4xl">
        <SectionTitle id="sql-titre" aside="Requête générée par vos choix, exécutée sur le Thrift Server Spark">Requête Spark SQL</SectionTitle>
        <pre className="overflow-x-auto bg-ink p-4 text-[14px] leading-relaxed text-[#E6EDF3]">
          <code>{sql}</code>
        </pre>
        <p className="mt-2 text-[13px] text-muted">
          {DATA_SOURCE === "api" ? "Énergie facturée : SGCC ; énergie injectée : compteurs de tête simulés." : "Valeurs synthétiques."} ROLLUP produit les lignes de total ;
          CUBE(quartier, mois, tarif) précalcule toutes les combinaisons dans Gold.
        </p>
      </section>
    </>
  );
}
