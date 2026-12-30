export type Level = "vert" | "jaune" | "orange" | "rouge";

export const LEVELS: Record<Level, { label: string; bg: string; fg: string; rank: number }> = {
  vert: { label: "Vert", bg: "var(--color-vig-green)", fg: "var(--color-ink)", rank: 0 },
  jaune: { label: "Jaune", bg: "var(--color-vig-yellow)", fg: "var(--color-ink)", rank: 1 },
  orange: { label: "Orange", bg: "var(--color-vig-orange)", fg: "var(--color-ink)", rank: 2 },
  rouge: { label: "Rouge", bg: "var(--color-vig-red)", fg: "#FFFFFF", rank: 3 },
};

/** Loss-rate vigilance: the share of injected energy that is never billed. */
export function lossLevel(lossPct: number): Level {
  if (lossPct >= 15) return "rouge";
  if (lossPct >= 12) return "orange";
  if (lossPct >= 8) return "jaune";
  return "vert";
}

/** Risk-score vigilance for a single customer. */
export function scoreLevel(score: number): Level {
  if (score >= 0.9) return "rouge";
  if (score >= 0.8) return "orange";
  if (score >= 0.7) return "jaune";
  return "vert";
}
