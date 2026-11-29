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
 * The graph that replaced the standard scenarios: the first enabled graph,
 * or the first one at all.  `null` when the configuration has no graphs.
 */
export function replacingGraphId(config: unknown): string | null {
  const graphs = (config as { graphs?: Record<string, { enabled?: boolean }> } | null)?.graphs;
  const ids = Object.keys(graphs ?? {});
  return ids.find((id) => graphs?.[id]?.enabled !== false) ?? ids[0] ?? null;
}
