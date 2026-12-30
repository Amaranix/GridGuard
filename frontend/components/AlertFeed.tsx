"use client";

import Link from "next/link";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useLive, customerOf } from "@/lib/live";
import { DISTRICT_BY_ID } from "@/lib/data";
import { ago, dec2 } from "@/lib/format";
import { Vigilance } from "./ui";

export function AlertFeed({ limit = 7, onHover }: { limit?: number; onHover?: (district: string | null) => void }) {
  const { alerts, now, plan, planned, ready } = useLive();
  const reduce = useReducedMotion();
  const list = alerts.slice(0, limit);

  if (!ready)
    return (
      <ul aria-hidden="true" className="space-y-px">
        {Array.from({ length: limit }, (_, i) => (
          <li key={i} className="h-[78px] animate-pulse bg-band" />
        ))}
      </ul>
    );

  return (
    <ul className="divide-y divide-rule border-y border-rule" aria-label="Alertes les plus récentes">
      <AnimatePresence initial={false}>
        {list.map((a) => {
          const c = customerOf(a.customerId);
          const isPlanned = Boolean(planned[a.customerId]);
          return (
            <motion.li
              key={a.id}
              layout
              initial={reduce ? false : { opacity: 0, x: -16, backgroundColor: "rgba(242,194,48,0.35)" }}
              animate={{ opacity: 1, x: 0, backgroundColor: "rgba(242,194,48,0)" }}
              exit={{ opacity: 0, transition: { duration: 0.15 } }}
              transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
              onMouseEnter={() => onHover?.(a.district)}
              onMouseLeave={() => onHover?.(null)}
              className="grid grid-cols-[1fr_auto] items-center gap-x-3 gap-y-1 py-2.5"
            >
              <div className="flex min-w-0 items-center gap-2">
                <Vigilance level={a.level} size="sm">
                  <span className="num">{dec2(a.score)}</span>
                </Vigilance>
                <Link href={`/controles/${a.customerId}`} className="num truncate font-semibold text-ink underline decoration-rule hover:decoration-ink">
                  {a.customerId}
                </Link>
                <span className="truncate text-[13px] text-muted">{DISTRICT_BY_ID[a.district].name}</span>
              </div>
              <span className="text-right text-[12px] text-muted">{ago(a.at, now)}</span>
              <p className="line-clamp-2 text-[14px] leading-snug">{a.reason}</p>
              <button
                type="button"
                disabled={isPlanned}
                onClick={() => plan(a.customerId)}
                aria-label={isPlanned ? `Contrôle déjà planifié pour ${a.customerId}` : `Planifier le contrôle de ${a.customerId}, ${c?.tariff ?? ""}`}
                className="h-8 rounded-sm border border-ink/25 px-2.5 text-[13px] font-semibold transition-colors duration-200 hover:border-ink hover:bg-band disabled:border-transparent disabled:bg-vig-green/15 disabled:text-ink"
              >
                {isPlanned ? "Planifié" : "Planifier le contrôle"}
              </button>
            </motion.li>
          );
        })}
      </AnimatePresence>
    </ul>
  );
}
