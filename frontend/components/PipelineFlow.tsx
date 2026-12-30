"use client";

import { useEffect, useRef } from "react";
import { useReducedMotion } from "motion/react";
import { int } from "@/lib/format";
import { DATA_SOURCE, MODEL } from "@/lib/data";
import { useHydrated } from "@/lib/use-hydrated";

const W = 1400;
const H = 560;
const c = (x1: number, y1: number, x2: number, y2: number) => {
  const m = (x1 + x2) / 2;
  return `M${x1},${y1} C${m},${y1} ${m},${y2} ${x2},${y2}`;
};

type Flow = { d: string; lane: "speed" | "batch" | "reject" | "serve"; n: number; dur: number };

const FLOWS: Flow[] = [
  { d: c(214, 110, 460, 110), lane: "batch", n: 3, dur: 2.6 },
  { d: c(214, 300, 270, 325), lane: "speed", n: 3, dur: 1.1 },
  { d: c(214, 410, 270, 385), lane: "speed", n: 2, dur: 1.3 },
  { d: c(400, 355, 460, 355), lane: "speed", n: 2, dur: 0.8 },
  { d: c(640, 110, 700, 150), lane: "batch", n: 2, dur: 1.4 },
  { d: c(640, 355, 700, 330), lane: "speed", n: 2, dur: 0.8 },
  { d: c(820, 150, 880, 150), lane: "batch", n: 2, dur: 1.2 },
  { d: c(820, 330, 880, 330), lane: "speed", n: 3, dur: 0.8 },
  { d: c(1000, 150, 1060, 150), lane: "batch", n: 2, dur: 1.2 },
  { d: c(1000, 330, 1060, 330), lane: "speed", n: 3, dur: 0.8 },
  { d: c(940, 462, 940, 492), lane: "reject", n: 1, dur: 2.4 },
  { d: c(1190, 260, 1250, 140), lane: "serve", n: 2, dur: 1.3 },
  { d: c(1190, 260, 1250, 260), lane: "serve", n: 2, dur: 1.1 },
  { d: c(1190, 260, 1250, 380), lane: "serve", n: 2, dur: 1.3 },
];

const COLOR = { speed: "#2B6CB0", batch: "#17212B", reject: "#E8742A", serve: "#B8901B" };

function Node({ x, y, w, h, title, sub, value, band, active = true }: { x: number; y: number; w: number; h: number; title: string; sub?: string; value?: string; band?: string; active?: boolean }) {
  return (
    <g transform={`translate(${x} ${y})`} opacity={active ? 1 : 0.55} style={{ transition: "opacity 300ms" }}>
      <rect width={w} height={h} fill="#FFFFFF" stroke="#17212B" strokeWidth="1.5" rx="2" />
      {band && <rect width={w} height="7" fill={band} />}
      <text x={w / 2} y={band ? 34 : 28} textAnchor="middle" fontFamily="var(--font-barlow-condensed)" fontWeight="700" fontSize="20" letterSpacing="0.04em" fill="#17212B">
        {title.toUpperCase()}
      </text>
      {sub && (
        <text x={w / 2} y={band ? 56 : 50} textAnchor="middle" fontSize="14" fill="#4E5D6B">
          {sub}
        </text>
      )}
      {value && (
        <text x={w / 2} y={h - 18} textAnchor="middle" className="num" fontSize="17" fontWeight="600" fill="#17212B">
          {value}
        </text>
      )}
    </g>
  );
}

export function PipelineFlow({
  paused,
  batchRunning,
  counters,
  gePct,
}: {
  paused: boolean;
  batchRunning: boolean;
  counters: { eps: number; bronze: number; silver: number; quarantine: number; gold: number };
  gePct: string;
}) {
  const svg = useRef<SVGSVGElement>(null);
  const reduce = useReducedMotion();
  const hydrated = useHydrated();

  useEffect(() => {
    const s = svg.current;
    if (!s) return;
    if (paused) s.pauseAnimations();
    else s.unpauseAnimations();
  }, [paused]);

  return (
    <svg ref={svg} viewBox={`0 0 ${W} ${H}`} className="block h-auto w-full" role="img" aria-label={`Pipeline Lambda : sources vers Kafka, couches batch et speed, médaillon Bronze, Silver, Gold. ${int(counters.eps)} événements par seconde, ${gePct} des lignes validées par Great Expectations.`}>
      {/* lanes */}
      <rect x="440" y="50" width="220" height="120" fill="#E3E9EE" />
      <rect x="440" y="295" width="220" height="120" fill="#DCE8F3" />
      <text x="450" y="44" fontSize="14" fontWeight="600" fill="#17212B">Couche batch · recalcul complet</text>
      <text x="450" y="436" fontSize="14" fontWeight="600" fill="#2B6CB0">Couche speed · temps réel</text>

      <defs>
        {(Object.keys(COLOR) as (keyof typeof COLOR)[]).map((lane) => (
          <marker key={lane} id={`chev-${lane}`} markerUnits="userSpaceOnUse" markerWidth="12" markerHeight="14" refX="9" refY="7" orient="auto">
            <path d="M2 1.5 L9 7 L2 12.5" fill="none" stroke={COLOR[lane]} strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
          </marker>
        ))}
      </defs>

      {/* Streams drawn as bands: their weight is the throughput, so the frame reads even at rest. */}
      {FLOWS.map((f, i) => {
        const idle = f.lane === "batch" && !batchRunning;
        const width = f.lane === "speed" ? 3 + counters.eps / 480 : f.lane === "serve" ? 5 : f.lane === "batch" ? (idle ? 2.5 : 6) : 2.2;
        return (
          <path
            key={`p${i}`}
            d={f.d}
            fill="none"
            stroke={COLOR[f.lane]}
            strokeOpacity={idle ? 0.3 : 0.38}
            strokeWidth={width}
            strokeLinecap="round"
            strokeDasharray={f.lane === "reject" || idle ? "6 6" : undefined}
            markerEnd={idle ? undefined : `url(#chev-${f.lane})`}
            style={{ transition: "stroke-width 600ms" }}
          />
        );
      })}

      {hydrated && !reduce &&
        FLOWS.flatMap((f, i) =>
          f.lane === "batch" && !batchRunning
            ? []
            : Array.from({ length: f.n }, (_, k) => (
                <circle key={`d${i}-${k}`} r={f.lane === "speed" ? 4 : 3.5} fill={COLOR[f.lane]}>
                  <animateMotion dur={`${f.dur}s`} begin={`${-(k * f.dur) / f.n}s`} repeatCount="indefinite" path={f.d} />
                </circle>
              )),
        )}

      <Node x={20} y={68} w={194} h={84} title="Historique SGCC" sub="CSV · 42 372 compteurs × 1 034 j" />
      <Node x={20} y={262} w={194} h={76} title="Compteurs" sub="simulateur · producteur Kafka" />
      <Node x={20} y={372} w={194} h={76} title="Clients" sub="PostgreSQL · Debezium CDC" />
      <Node x={270} y={275} w={130} h={160} title="Kafka" sub="relevés + CDC" value={`${int(counters.eps)} évts/s`} />
      <Node x={460} y={68} w={180} h={84} title="Spark batch" sub={batchRunning ? "recalcul en cours" : "chaque nuit à 02:00"} active={batchRunning} />
      <Node x={460} y={313} w={180} h={84} title="Streaming" sub="Spark Structured Streaming" />
      <Node x={700} y={60} w={120} h={402} title="Bronze" sub="brut, sans perte" band="#9A5B24" value={int(counters.bronze)} />
      <Node x={880} y={60} w={120} h={402} title="Silver" sub="pseudonymisé" band="#6B7A88" value={int(counters.silver)} />
      <Node x={1060} y={60} w={130} h={402} title="Gold" sub="vue réconciliée" band="#B8901B" value={`${int(counters.gold)} scores`} />

      {/* Great Expectations gate at the entrance of Silver */}
      {/* Great Expectations gate sits in the Bronze → Silver gap (x 820–880). */}
      <g transform="translate(828 222)">
        <rect width="44" height="34" fill="#17212B" rx="2" />
        <text x="22" y="22" textAnchor="middle" fontSize="14" fontWeight="700" fill="#FFFFFF">GE</text>
      </g>
      <text x="850" y="210" fontSize="13" fill="#2F7A49" fontWeight="700" className="num" textAnchor="middle">{gePct}</text>

      <g transform="translate(880 494)">
        <rect width="120" height="56" fill="#FDF0E6" stroke="#E8742A" strokeWidth="1.5" rx="2" />
        <text x="60" y="23" textAnchor="middle" fontSize="15" fontWeight="700" fill="#17212B">Quarantaine</text>
        <text x="60" y="44" textAnchor="middle" fontSize="14" className="num" fill="#17212B">{int(counters.quarantine)} lignes</text>
      </g>

      {/* Gold internals: two views merged */}
      <g transform="translate(1072 170)" fontSize="13" fill="#17212B">
        <text>vue batch</text>
        <text y="22">+ vue temps réel</text>
        <path d="M0 34h106" stroke="#17212B" />
        <text y="54" fontWeight="700">= vue servie</text>
      </g>

      <Node x={1250} y={105} w={134} h={70} title="Application" sub="ce tableau de bord" />
      <Node x={1250} y={225} w={134} h={70} title="MLflow" sub={DATA_SOURCE === "api" ? `gridguard-fraud v${MODEL.version ?? "?"}` : "gbt-fraud v7"} />
      <Node x={1250} y={345} w={134} h={70} title="Grafana" sub="supervision" />
    </svg>
  );
}
