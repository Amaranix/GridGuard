"use client";

import { area, curveMonotoneX, line } from "d3-shape";
import { motion, useReducedMotion } from "motion/react";
import { useMemo } from "react";
import { dayDate, seriesFor, SERIES_DAYS, type Customer, type CustomerFile } from "@/lib/data";

const W = 1000;
const H = 300;
const P = { l: 46, r: 14, t: 34, b: 30 };
// The file's series ends on its own scoring day (batch or speed), not on the snapshot's latest day.
const fileDate = (f: CustomerFile, i: number) => {
  const d = new Date(`${f.asOf}T12:00:00`);
  d.setDate(d.getDate() - (SERIES_DAYS - 1 - i));
  return d;
};
const fmtDay = (d: Date) => d.toLocaleDateString("fr-FR", { day: "numeric", month: "short" });

export function ConsumptionChart({ customer, file }: { customer: Customer; file?: CustomerFile | null }) {
  // Under reduced motion the series and band appear whole at once (same markup, zero duration, no hydration drift).
  const reduce = useReducedMotion();
  const { real, exp, band, max, x0, x1, months } = useMemo(() => {
    // Real readings when the API provides the file (missing days stay gaps), demo series otherwise.
    const s = file
      ? file.series.map((v, i) => ({ i, date: fileDate(file, i), kwh: v ?? NaN, expected: file.expected[i] }))
      : seriesFor(customer);
    const max = Math.max(1, ...s.map((p) => Math.max(Number.isNaN(p.kwh) ? 0 : p.kwh, p.expected))) * 1.1;
    const xs = (i: number) => P.l + (i / (SERIES_DAYS - 1)) * (W - P.l - P.r);
    const ys = (v: number) => P.t + (1 - v / max) * (H - P.t - P.b);
    const l = line<(typeof s)[number]>().x((p) => xs(p.i)).defined((p) => !Number.isNaN(p.kwh)).curve(curveMonotoneX);
    const months = s.filter((p) => p.date.getDate() === 1).map((p) => ({ x: xs(p.i), label: p.date.toLocaleDateString("fr-FR", { month: "short" }) }));
    return {
      real: l.y((p) => ys(p.kwh))(s) ?? "",
      exp: line<(typeof s)[number]>().x((p) => xs(p.i)).y((p) => ys(p.expected)).curve(curveMonotoneX)(s) ?? "",
      band: area<(typeof s)[number]>().x((p) => xs(p.i)).y0(ys(0)).y1((p) => ys(p.expected)).curve(curveMonotoneX)(s) ?? "",
      max,
      x0: xs(customer.start) - (W - P.l - P.r) / (SERIES_DAYS - 1) / 2,
      x1: xs(customer.start + customer.duration - 1) + (W - P.l - P.r) / (SERIES_DAYS - 1) / 2,
      months,
    };
  }, [customer, file]);

  const at = (i: number) => (file ? fileDate(file, i) : dayDate(i));
  const from = at(customer.start);
  const to = at(customer.start + customer.duration - 1);
  const yTicks = [...new Set([0, max / 2, max].map((v) => Math.round(v)))];

  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img" aria-label={`Consommation journalière sur 180 jours. Anomalie de ${customer.duration} jours, du ${fmtDay(from)} au ${fmtDay(to)}.`}>
        <defs>
          <pattern id="anomaly-hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="7" height="7" fill="#B3261E" fillOpacity="0.07" />
            <path d="M0 0v7" stroke="#B3261E" strokeOpacity="0.35" strokeWidth="1.2" />
          </pattern>
        </defs>
        {yTicks.map((v) => {
          const y = P.t + (1 - v / max) * (H - P.t - P.b);
          return (
            <g key={v}>
              <line x1={P.l} x2={W - P.r} y1={y} y2={y} stroke="#D3DCE3" />
              <text x={P.l - 8} y={y + 5} textAnchor="end" fontSize="14" fill="#4E5D6B" className="num">{v}</text>
            </g>
          );
        })}
        {months.map((m) => (
          <text key={m.x} x={m.x} y={H - 8} fontSize="14" fill="#4E5D6B">{m.label}</text>
        ))}
        {/* The anomaly band is exactly as long as the anomaly lasted. */}
        <motion.rect
          x={x0}
          y={P.t - 22}
          height={H - P.b - P.t + 22}
          fill="url(#anomaly-hatch)"
          initial={{ width: 0 }}
          animate={{ width: x1 - x0 }}
          transition={reduce ? { duration: 0 } : { duration: 1.1, delay: 0.5, ease: [0.16, 1, 0.3, 1] }}
        />
        <line x1={x0} x2={x0} y1={P.t - 22} y2={H - P.b} stroke="#B3261E" strokeWidth="1.5" />
        <text x={x0 + 6} y={P.t - 8} fontSize="14" fontWeight="600" fill="#B3261E">
          {customer.duration} jours{customer.kind === "muet" ? " sans relevé" : ""} · {fmtDay(from)} → {fmtDay(to)}
        </text>
        <path d={band} fill="#2B6CB0" fillOpacity="0.07" />
        <path d={exp} fill="none" stroke="#2B6CB0" strokeWidth="1.6" strokeDasharray="6 4" />
        <motion.path
          d={real}
          fill="none"
          stroke="#17212B"
          strokeWidth="2"
          initial={{ pathLength: 0 }}
          animate={{ pathLength: 1 }}
          transition={reduce ? { duration: 0 } : { duration: 1.4, ease: [0.16, 1, 0.3, 1] }}
        />
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[13px] text-muted">
        <span className="inline-flex items-center gap-2"><span className="h-0.5 w-5 bg-ink" aria-hidden="true" />Consommation relevée (kWh par jour)</span>
        <span className="inline-flex items-center gap-2"><span className="w-5 border-t-2 border-dashed border-data" aria-hidden="true" />Profil attendu</span>
        <span className="inline-flex items-center gap-2"><span className="h-3 w-5 border border-vig-red/40 bg-vig-red/10" aria-hidden="true" />Anomalie, à sa durée exacte</span>
      </figcaption>
    </figure>
  );
}
