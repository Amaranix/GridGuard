"use client";

import { Delaunay } from "d3-delaunay";
import { contours } from "d3-contour";
import { useEffect, useMemo, useRef, useState } from "react";
import { DISTRICTS } from "@/lib/data";
import { lossLevel, LEVELS } from "@/lib/vigilance";
import type { Alert } from "@/lib/live";

const W = 1000;
const H = 540;
const LON = [-7.735, -7.455];
const LAT = [33.52, 33.64];
const proj = (lon: number, lat: number): [number, number] => [
  ((lon - LON[0]) / (LON[1] - LON[0])) * W,
  ((LAT[1] - lat) / (LAT[1] - LAT[0])) * H,
];

// Schematic Casablanca coastline, west to east; the ocean lies north of it.
const COAST: [number, number][] = [
  [-7.735, 33.552], [-7.71, 33.56], [-7.69, 33.572], [-7.672, 33.588], [-7.655, 33.597], [-7.64, 33.602],
  [-7.625, 33.606], [-7.61, 33.611], [-7.592, 33.613], [-7.575, 33.609], [-7.558, 33.612], [-7.54, 33.616],
  [-7.52, 33.62], [-7.5, 33.624], [-7.48, 33.629], [-7.455, 33.634],
].map(([lo, la]) => proj(lo, la));
const LAND = `M${COAST.map((p) => p.join(",")).join("L")}L${W},${H}L0,${H}Z`;
/** y of the coastline at x (piecewise linear); land lies below it. */
function coastY(x: number) {
  for (let i = 1; i < COAST.length; i++)
    if (x <= COAST[i][0]) {
      const [x0, y0] = COAST[i - 1];
      const [x1, y1] = COAST[i];
      return y0 + ((x - x0) / (x1 - x0 || 1)) * (y1 - y0);
    }
  return COAST[COAST.length - 1][1];
}
const COAST_LINE = `M${COAST.map((p) => p.join(",")).join("L")}`;

const POINTS = DISTRICTS.map((d) => proj(d.lon, d.lat));
const VORONOI = Delaunay.from(POINTS).voronoi([0, 0, W, H]);
const CELLS = DISTRICTS.map((_, i) => VORONOI.renderCell(i));

const GW = 100;
const GH = 54;
const CELL = W / GW;
const THRESHOLDS = [8, 10, 12, 14, 16, 18];
const BAND: Record<number, { color: string; opacity: number }> = {
  8: { color: "#F2C230", opacity: 0.2 },
  10: { color: "#F2C230", opacity: 0.22 },
  12: { color: "#E8742A", opacity: 0.22 },
  14: { color: "#E8742A", opacity: 0.26 },
  16: { color: "#B3261E", opacity: 0.22 },
  18: { color: "#B3261E", opacity: 0.3 },
};

function ringsToPath(coords: number[][][][]) {
  return coords
    .map((poly) => poly.map((ring) => "M" + ring.map(([x, y]) => `${(x * CELL).toFixed(1)},${(y * CELL).toFixed(1)}`).join("L") + "Z").join(""))
    .join("");
}

function field(bumps: Record<string, number>) {
  const values = new Float64Array(GW * GH);
  const loss = DISTRICTS.map((d) => d.loss + (bumps[d.id] ?? 0));
  for (let j = 0; j < GH; j++)
    for (let i = 0; i < GW; i++) {
      const x = (i + 0.5) * CELL;
      const y = (j + 0.5) * CELL;
      let num = 0;
      let den = 0;
      for (let k = 0; k < POINTS.length; k++) {
        const dx = x - POINTS[k][0];
        const dy = y - POINTS[k][1];
        const w = 1 / (dx * dx + dy * dy + 900);
        num += w * loss[k];
        den += w;
      }
      values[j * GW + i] = num / den;
    }
  return contours().size([GW, GH]).thresholds(THRESHOLDS)(Array.from(values));
}

type FrontMark = { x: number; y: number; a: number };
// Neighbouring centroids sit close on the corniche; nudge their labels apart.
const LABEL_DX: Record<string, number> = { bourgogne: -34, "sidi-belyout": 30 };

export function LossMap({
  bumps,
  alerts,
  highlight,
  onHover,
  now,
}: {
  bumps: Record<string, number>;
  alerts: Alert[];
  highlight: string | null;
  onHover: (id: string | null) => void;
  now: number;
}) {
  const bands = useMemo(() => field(bumps), [bumps]);
  const frontD = useMemo(() => {
    const top = bands.find((b) => b.value === 16);
    if (!top || !top.coordinates.length) return "";
    // the largest polygon at 16 % carries the front
    const biggest = [...top.coordinates].sort((a, b) => b[0].length - a[0].length)[0];
    return ringsToPath([[biggest[0]]]);
  }, [bands]);

  const frontRef = useRef<SVGPathElement>(null);
  const [front, setFront] = useState<FrontMark[]>([]);
  useEffect(() => {
    const p = frontRef.current;
    if (!p || !frontD) return setFront([]);
    const len = p.getTotalLength();
    const marks: FrontMark[] = [];
    for (let s = 14; s < len; s += 30) {
      const a = p.getPointAtLength(s);
      const b = p.getPointAtLength(Math.min(len, s + 1));
      marks.push({ x: a.x, y: a.y, a: (Math.atan2(b.y - a.y, b.x - a.x) * 180) / Math.PI });
    }
    setFront(marks);
  }, [frontD]);

  const recent = alerts.filter((a) => now - a.at < 2600);
  const worst = [...DISTRICTS].sort((a, b) => b.loss - a.loss).slice(0, 3);

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="block h-auto w-full"
      role="img"
      aria-label={`Carte schématique des pertes à Casablanca. Quartiers les plus touchés : ${worst.map((d) => `${d.name} ${d.loss.toLocaleString("fr-FR")} %`).join(", ")}.`}
    >
      <defs>
        <pattern id="sea" width="12" height="7" patternUnits="userSpaceOnUse">
          <path d="M0 3.5h12" stroke="#9CC2D6" strokeWidth="0.8" opacity="0.55" />
        </pattern>
        <clipPath id="land-clip">
          <path d={LAND} />
        </clipPath>
      </defs>

      <rect width={W} height={H} fill="#CFE3EE" />
      <rect width={W} height={H} fill="url(#sea)" />
      <path d={LAND} fill="#F1EFE8" />

      <g clipPath="url(#land-clip)">
        {bands.map((b) =>
          BAND[b.value] ? (
            <path key={`band-${b.value}`} className="isoband" d={ringsToPath(b.coordinates)} fill={BAND[b.value].color} fillOpacity={BAND[b.value].opacity} />
          ) : null,
        )}

        {CELLS.map((d, i) => {
          const id = DISTRICTS[i].id;
          const on = highlight === id;
          return (
            <path
              key={id}
              d={d}
              fill={on ? "rgba(23,33,43,0.08)" : "transparent"}
              stroke={on ? "#17212B" : "rgba(255,255,255,0.4)"}
              strokeWidth={on ? 2.4 : 1}
              style={{ transition: "fill 200ms, stroke 200ms" }}
              onMouseEnter={() => onHover(id)}
              onMouseLeave={() => onHover(null)}
            />
          );
        })}

        {bands.map((b) => (
          <path
            key={`line-${b.value}`}
            className="isoline"
            d={ringsToPath(b.coordinates)}
            fill="none"
            stroke={b.value >= 16 ? "#B3261E" : b.value >= 12 ? "#C85F1F" : "#A07A12"}
            strokeWidth={b.value >= 16 ? 2.6 : b.value >= 12 ? 1.9 : 1.5}
            strokeDasharray={b.value % 4 === 0 ? undefined : "6 4"}
            pointerEvents="none"
          />
        ))}

        {/* isoline values, written on the line the way isobars carry their pressure */}
        {bands.map((b) => {
          // Candidate points: every ring (outer rings and holes) on land, away from the frame where
          // border-hugging contour segments run. Keep the one farthest from any district label.
          let best: { p: [number, number]; c: [number, number]; score: number } | null = null;
          for (const poly of b.coordinates)
            for (const ring of poly) {
              const pts = ring.map(([x, y]) => [x * CELL, y * CELL] as [number, number]);
              const c: [number, number] = [pts.reduce((s, p) => s + p[0], 0) / pts.length, pts.reduce((s, p) => s + p[1], 0) / pts.length];
              for (let k = 0; k < pts.length; k += 2) {
                const [x, y] = pts[k];
                if (x < 40 || x > W - 40 || y > H - 30 || y < coastY(x) + 22) continue;
                const score = Math.min(...POINTS.map(([dx, dy]) => Math.hypot(dx - x, (dy + 5 - y) * 1.6)));
                if (!best || score > best.score) best = { p: [x, y], c, score };
              }
            }
          if (!best) return null;
          const [px, py] = best.p;
          const [cx, cy] = best.c;
          // nudge toward the ring's centre so the value sits inside, clear of the front's barbs
          const len = Math.hypot(cx - px, cy - py) || 1;
          const off = b.value >= 16 ? 22 : 12;
          return (
            <text
              key={`lbl-${b.value}`}
              x={px + ((cx - px) / len) * off}
              y={py + ((cy - py) / len) * off + 5}
              textAnchor="middle"
              className="num map-iso"
              fontWeight="700"
              fill={b.value >= 16 ? "#B3261E" : b.value >= 12 ? "#A84E17" : "#7A5C0E"}
              stroke="#F1EFE8"
              strokeWidth="4"
              paintOrder="stroke"
              pointerEvents="none"
            >
              {b.value}
            </text>
          );
        })}

        <path ref={frontRef} d={frontD} fill="none" stroke="#B3261E" strokeWidth="2.6" className="isoline" pointerEvents="none" />
        {front.map((m, i) => (
          <path key={i} d="M-6 0L6 0L0 -9Z" fill="#B3261E" transform={`translate(${m.x.toFixed(1)} ${m.y.toFixed(1)}) rotate(${m.a.toFixed(1)})`} pointerEvents="none" />
        ))}
      </g>

      <path d={COAST_LINE} fill="none" stroke="#6F9BB3" strokeWidth="1.6" />

      {recent.map((a) => {
        const i = DISTRICTS.findIndex((d) => d.id === a.district);
        const [x, y] = POINTS[i];
        return <circle key={a.id} className="ping" cx={x} cy={y} r="6" fill="none" stroke={LEVELS[a.level].bg} strokeWidth="3" pointerEvents="none" />;
      })}

      {DISTRICTS.map((d, i) => {
        const [x, y] = POINTS[i];
        const lvl = lossLevel(d.loss);
        const dx = LABEL_DX[d.id] ?? 0;
        // On narrow screens only the red districts keep their labels (the rest would collide at that size).
        const minor = d.loss < 15 ? " map-minor" : "";
        return (
          <g key={d.id} transform={`translate(${x} ${y})`} pointerEvents="none">
            <circle r="4" fill={LEVELS[lvl].bg} stroke="#FFFFFF" strokeWidth="1.5" />
            <text x={dx} y="-10" textAnchor="middle" className={`map-label${minor}`} fontWeight="600" fill="#17212B" stroke="#F1EFE8" strokeWidth="4" paintOrder="stroke">
              {d.name}
            </text>
            <text x={dx} y="20" textAnchor="middle" className={`num map-pct${minor}`} fontWeight="600" fill="#17212B" stroke="#F1EFE8" strokeWidth="4" paintOrder="stroke">
              {d.loss.toLocaleString("fr-FR")} %
            </text>
          </g>
        );
      })}

      {/* compass and scale, drawn in the sea */}
      <g transform="translate(64 64)" aria-hidden="true" className="map-decor">
        <circle r="26" fill="none" stroke="#6F9BB3" strokeWidth="1" />
        <path d="M0 -24L6 0L0 24L-6 0Z" fill="#17212B" opacity="0.85" />
        <path d="M0 -24L6 0L-6 0Z" fill="#B3261E" />
        <text y="-32" textAnchor="middle" fontSize="13" fontWeight="700" fill="#17212B">N</text>
      </g>
      <g transform={`translate(26 ${H - 26})`} aria-hidden="true">
        <path d="M0 0h77M0 -5v10M77 -5v10" stroke="#17212B" strokeWidth="1.5" />
        <text x="86" y="5" fontSize="13" fill="#17212B">2 km</text>
      </g>
      <text x="122" y="44" fontSize="14" fill="#3F5F73" fontStyle="italic" className="map-decor">Océan Atlantique</text>
    </svg>
  );
}
