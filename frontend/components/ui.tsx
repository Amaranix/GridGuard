"use client";

import { animate, useMotionValue, useTransform, motion } from "motion/react";
import { useEffect } from "react";
import { LEVELS, type Level } from "@/lib/vigilance";
import { int } from "@/lib/format";

export function PageHead({ title, issued, children }: { title: string; issued?: string; children?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4 border-b-2 border-ink pb-3">
      <div>
        <h1 className="font-display text-[34px] font-bold uppercase leading-none tracking-[0.02em]">{title}</h1>
        {issued && <p className="mt-2 text-[14px] text-muted">{issued}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-3">{children}</div>}
    </div>
  );
}

export function Vigilance({ level, children, size = "md" }: { level: Level; children?: React.ReactNode; size?: "sm" | "md" }) {
  const l = LEVELS[level];
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-[2px] font-semibold ${size === "sm" ? "px-1.5 py-0 text-[12px]" : "px-2 py-0.5 text-[13px]"}`}
      style={{ background: l.bg, color: l.fg }}
    >
      {children ?? `Vigilance ${l.label.toLowerCase()}`}
    </span>
  );
}

export function Button({
  variant = "primary",
  className = "",
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" }) {
  const styles = {
    primary: "bg-ink text-white hover:bg-ink-2 disabled:bg-[#8C99A5]",
    ghost: "border border-ink/25 bg-panel text-ink hover:border-ink/60 hover:bg-band disabled:text-muted",
    danger: "bg-vig-red text-white hover:bg-[#931f18] disabled:bg-[#c98a85]",
  }[variant];
  return (
    <button
      type="button"
      {...props}
      className={`inline-flex h-10 items-center justify-center gap-2 rounded-sm px-4 text-[14px] font-semibold transition-colors duration-200 disabled:cursor-not-allowed ${styles} ${className}`}
    />
  );
}

/** A figure that rolls to its new value, so live counters read as live. */
export function Rolling({ value, format = int, className = "" }: { value: number; format?: (n: number) => string; className?: string }) {
  const mv = useMotionValue(value);
  const text = useTransform(mv, (v) => format(v));
  useEffect(() => {
    const c = animate(mv, value, { duration: 0.9, ease: [0.16, 1, 0.3, 1] });
    return c.stop;
  }, [value, mv]);
  return <motion.span className={`num ${className}`}>{text}</motion.span>;
}

export function Figure({ label, children, note }: { label: string; children: React.ReactNode; note?: React.ReactNode }) {
  return (
    <div className="min-w-0">
      <div className="text-[13px] font-medium text-muted">{label}</div>
      <div className="font-display text-[34px] font-bold leading-tight">{children}</div>
      {note && <div className="text-[13px] text-muted">{note}</div>}
    </div>
  );
}

export function SectionTitle({ children, aside, id }: { children: React.ReactNode; aside?: React.ReactNode; id?: string }) {
  return (
    <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
      <h2 id={id} className="font-display text-[19px] font-bold uppercase tracking-[0.04em]">
        {children}
      </h2>
      {aside && <div className="text-[13px] text-muted">{aside}</div>}
    </div>
  );
}
