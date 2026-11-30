/** Id of the built-in standard graph; reserved and always present. */
export const STANDARD_ID = 'standard';

type GraphConfig = {
  graph?: { active?: string };
  graphs?: Record<string, unknown>;
} | null;

/** The graph that currently runs; `standard` when the key is missing. */
export function activeGraphId(config: unknown): string {
  const active = (config as GraphConfig)?.graph?.active;
  return typeof active === 'string' && active.trim() !== '' ? active : STANDARD_ID;
}

export function isGraphActive(config: unknown, id: string): boolean {
  return activeGraphId(config) === id;
}

/** A stored `[graphs.standard]` has replaced the compiled default. */
export function hasStoredStandard(config: unknown): boolean {
  const graphs = (config as GraphConfig)?.graphs;
  return graphs != null && graphs[STANDARD_ID] != null;
}

/** Stored graphs shown in the list under the Standard entry. */
export function customGraphIds(ids: readonly string[]): string[] {
  return ids.filter((id) => id !== STANDARD_ID);
}
