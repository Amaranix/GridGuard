"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useLive } from "@/lib/live";
import { ROLES, type Role } from "@/lib/data";
import { time } from "@/lib/format";
import { useHydrated } from "@/lib/use-hydrated";

const NAV = [
  { href: "/", label: "Bulletin" },
  { href: "/pipeline", label: "Pipeline" },
  { href: "/alertes", label: "Alertes" },
  { href: "/controles", label: "Contrôles" },
  { href: "/exploration", label: "Exploration" },
  { href: "/gouvernance", label: "Gouvernance" },
];

function Mark() {
  // Three nested isolines around a point: the product's own glyph.
  return (
    <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
      <path d="M15 3c7 0 12 4.5 12 11.5S21 27 14 27 3 22 3 15 8 3 15 3Z" fill="none" stroke="#F2C230" strokeWidth="1.6" />
      <path d="M15.5 8c4 0 7 2.6 7 6.8S19 22 14.6 22 8 19 8 15s3.3-7 7.5-7Z" fill="none" stroke="#E8742A" strokeWidth="1.6" />
      <circle cx="15" cy="15" r="3.2" fill="#B3261E" />
    </svg>
  );
}

export function BulletinBar() {
  const path = usePathname();
  const { now, paused, togglePause, role, setRole, ready, mode, apiError } = useLive();
  // The bar hydrates inside Suspense, possibly after the live clock started: render the server snapshot first.
  const hydrated = useHydrated();
  const active = (href: string) => (href === "/" ? path === "/" : path.startsWith(href));

  return (
    <header className="sticky top-0 z-40 bg-ink text-white shadow-[0_2px_10px_rgba(23,33,43,0.25)]">
      <a href="#contenu" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:bg-white focus:px-3 focus:py-2 focus:text-ink">
        Aller au contenu
      </a>
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center gap-x-8 gap-y-2 px-6 max-sm:px-4">
        <Link href="/" className="flex items-center gap-3 py-3 no-underline">
          <Mark />
          <span className="font-display text-[22px] font-bold uppercase tracking-[0.08em] text-white">GridGuard</span>
        </Link>

        <nav aria-label="Navigation principale" className="flex flex-wrap gap-1 max-lg:order-last max-lg:-mx-2 max-lg:w-full max-lg:flex-nowrap max-lg:overflow-x-auto max-lg:pb-1">
          {NAV.map((n) => (
            <Link
              key={n.href}
              href={n.href}
              aria-current={active(n.href) ? "page" : undefined}
              className={`relative shrink-0 px-3 py-[21px] font-display text-[15px] font-semibold uppercase tracking-[0.06em] no-underline transition-colors duration-200 max-lg:py-2 ${
                active(n.href) ? "text-white" : "text-ink-soft hover:text-white"
              }`}
            >
              {n.label}
              <span
                aria-hidden="true"
                className={`absolute inset-x-3 bottom-0 h-[3px] bg-vig-yellow transition-transform duration-300 ease-out-expo max-lg:bottom-0 ${
                  active(n.href) ? "scale-x-100" : "scale-x-0"
                }`}
              />
            </Link>
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-x-4 py-2 max-sm:gap-x-3">
          <span
            title={mode === "api" ? "Données SGCC rejouées par le pipeline Big Data" : apiError ? `API injoignable : ${apiError}` : undefined}
            className="rounded-sm border border-ink-soft/40 px-2 py-0.5 text-[12px] font-medium text-ink-soft max-sm:hidden"
          >
            {mode === "api" ? "Pipeline en direct" : "Données simulées"}
          </span>

          {/* Role switching is a desk/projector demo control; phones keep the default role. */}
          <label className="flex items-center gap-2 text-[13px] text-ink-soft max-sm:hidden">
            <span className="max-md:sr-only">Rôle</span>
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as Role)}
              className="h-9 rounded-sm border border-ink-soft/40 bg-ink-2 px-2 text-[14px] text-white"
            >
              {ROLES.map((r) => (
                <option key={r}>{r}</option>
              ))}
            </select>
          </label>

          <div className="flex items-center gap-3" role="status" aria-live="polite">
            <span className={`h-2.5 w-2.5 rounded-full ${paused ? "bg-ink-soft" : "livedot bg-vig-yellow"}`} aria-hidden="true" />
            <span className="font-display text-[15px] font-semibold uppercase tracking-[0.06em] max-sm:sr-only">{paused ? "En pause" : "En direct"}</span>
            <span className="num font-display text-[20px] font-semibold tabular-nums">{hydrated && ready ? time(new Date(now)) : "--:--:--"}</span>
          </div>

          <button
            type="button"
            onClick={togglePause}
            aria-pressed={paused}
            className="flex h-10 items-center gap-2 rounded-sm border border-ink-soft/50 px-3 text-[14px] font-semibold transition-colors duration-200 hover:bg-ink-2"
          >
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true" fill="currentColor">
              {paused ? <path d="M3 1.5 12 7l-9 5.5Z" /> : <path d="M3 1.5h3v11H3zM8 1.5h3v11H8z" />}
            </svg>
            <span className="max-sm:sr-only">{paused ? "Reprendre" : "Pause"}</span>
          </button>
        </div>
      </div>
    </header>
  );
}
