"use client";

import { area, curveMonotoneX, line } from "d3-shape";
import { useMemo } from "react";
import { dec1 } from "@/lib/format";

const N = 72;
const W = 900;
const H = 220;
const PAD = { l: 44, r: 12, t: 14, b: 26 };

export type EnergyPoint = { a: number; b: number }; // injected, billed (MWh)

// Demo only: network-wide load in MWh per 10-minute step; the gap is energy never billed.
const injected = (k: number) => 61 + 13 * Math.sin(k / 11) + 5 * Math.sin(k / 3.7);
const billed = (k: number) => injected(k) * (1 - (0.105 + 0.03 * Math.abs(Math.sin(k / 9.3)) + 0.012 * Math.sin(k * 1.9)));

export function EnergyChart({ tick, data, from = "il y a 12 h", to = "maintenant" }: { tick: number; data?: EnergyPoint[]; from?: string; to?: string }) {
  const { inj, bil, gap, last, ys, yTicks } = useMemo(() => {
    const raw = data?.length ? data : Array.from({ length: N }, (_, i) => ({ a: injected(tick + i), b: billed(tick + i) }));
    const lo = Math.min(...raw.map((p) => p.b));
    const hi = Math.max(...raw.map((p) => p.a));
    const step = Math.pow(10, Math.floor(Math.log10(Math.max(hi - lo, 1))));
    const min = Math.floor((lo - (hi - lo) * 0.15) / step) * step;
    const max = Math.ceil((hi + (hi - lo) * 0.1) / step) * step;
    const xs = (i: number) => PAD.l + (i / (raw.length - 1)) * (W - PAD.l - PAD.r);
    const ys = (v: number) => PAD.t + (1 - (v - min) / (max - min)) * (H - PAD.t - PAD.b);
    const pts = raw.map((p, i) => ({ x: xs(i), ...p }));
    const l = line<(typeof pts)[number]>().x((p) => p.x).curve(curveMonotoneX);
    const yTicks = [min, (min + max) / 2, max].map((v) => Math.round(v));
    return {
      inj: l.y((p) => ys(p.a))(pts) ?? "",
      bil: l.y((p) => ys(p.b))(pts) ?? "",
      gap: area<(typeof pts)[number]>().x((p) => p.x).y0((p) => ys(p.b)).y1((p) => ys(p.a)).curve(curveMonotoneX)(pts) ?? "",
      last: pts[pts.length - 1],
      ys,
      yTicks,
    };
  }, [tick, data]);

  const lossPct = ((last.a - last.b) / last.a) * 100;

  return (
    <figure className="m-0">
      <svg viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img" aria-label={`Énergie injectée ${dec1(last.a)} MWh, facturée ${dec1(last.b)} MWh, soit ${dec1(lossPct)} % de pertes sur le dernier pas.`}>
        <defs>
          <pattern id="loss-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="6" height="6" fill="#E8742A" fillOpacity="0.16" />
            <path d="M0 0v6" stroke="#E8742A" strokeWidth="1.4" />
          </pattern>
        </defs>
        {yTicks.map((v) => (
          <g key={v}>
            <line x1={PAD.l} x2={W - PAD.r} y1={ys(v)} y2={ys(v)} stroke="#D3DCE3" />
            <text x={PAD.l - 8} y={ys(v) + 5} textAnchor="end" fill="#4E5D6B" className="num chart-axis">{v}</text>
          </g>
        ))}
        <path d={gap} fill="url(#loss-hatch)" />
        <path d={inj} fill="none" stroke="#2B6CB0" strokeWidth="2.4" />
        <path d={bil} fill="none" stroke="#17212B" strokeWidth="1.6" strokeDasharray="6 4" />
        <circle cx={last.x} cy={ys(last.a)} r="4.5" fill="#2B6CB0" />
        <text x={PAD.l} y={H - 4} fill="#4E5D6B" className="chart-axis">{from}</text>
        <text x={W - PAD.r} y={H - 4} fill="#4E5D6B" textAnchor="end" className="chart-axis">{to}</text>
      </svg>
      <figcaption className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[13px] text-muted">
        <span className="inline-flex items-center gap-2"><span className="h-0.5 w-5 bg-data" aria-hidden="true" />Injectée <b className="num text-ink">{dec1(last.a)} MWh</b></span>
        <span className="inline-flex items-center gap-2"><span className="w-5 border-t-2 border-dashed border-ink" aria-hidden="true" />Facturée <b className="num text-ink">{dec1(last.b)} MWh</b></span>
        <span className="inline-flex items-center gap-2"><span className="h-3 w-5 bg-[repeating-linear-gradient(45deg,#E8742A_0_1.5px,#fbe3d3_1.5px_5px)]" aria-hidden="true" />Pertes <b className="num text-ink">{dec1(lossPct)} %</b></span>
      </figcaption>
    </figure>
  );
}
