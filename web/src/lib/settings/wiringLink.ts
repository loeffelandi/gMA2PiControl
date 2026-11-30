import { getContext, setContext } from 'svelte';

export const OPEN_WIRING_KEY = Symbol('open-wiring');

/** Opens the wiring tab, on the given graph and with the given node selected when there are any. */
export type OpenWiring = (id: string | null, node?: string | null) => void;

/** The app provides the way into the wiring tab; sections inject it. */
export function provideOpenWiring(open: OpenWiring): void {
  setContext(OPEN_WIRING_KEY, open);
}

export function useOpenWiring(): OpenWiring | undefined {
  return getContext<OpenWiring | undefined>(OPEN_WIRING_KEY);
}

/**
 * The stored standard graph that replaced the compiled default.
 * `null` when the configuration has no `graphs.standard`.
 */
export function replacingGraphId(config: unknown): string | null {
  const graphs = (config as { graphs?: Record<string, unknown> } | null)?.graphs;
  return graphs != null && graphs.standard != null ? 'standard' : null;
}
