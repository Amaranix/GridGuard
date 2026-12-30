import { useSyncExternalStore } from "react";

const noop = () => () => {};

/** false during SSR and hydration, true afterwards: gate client-only output without a mismatch. */
export function useHydrated() {
  return useSyncExternalStore(noop, () => true, () => false);
}
