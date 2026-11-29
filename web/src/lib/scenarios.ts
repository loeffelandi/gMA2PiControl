/**
 * Szenarien: austauschbare Belegung und Verdrahtung.
 *
 * „Eingebaute Standard-Logik“ ist der Graph, den der Dienst selbst rechnet
 * (`graph.standard_scenarios`). „Szenario“ meint nur die austauschbare Einheit.
 */

export const STANDARD_LOGIC_LABEL = 'Eingebaute Standard-Logik';

export const SCENARIO_ID_PATTERN = /^[a-z0-9][a-z0-9_-]*$/;

export interface ScenarioEntry {
  id: string;
  title: string;
}

export interface ScenariosSnapshot {
  managed: boolean;
  active: string;
  generation: number;
  scenarios: ScenarioEntry[];
}

export function parseScenarios(payload: unknown): ScenariosSnapshot | null {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return null;
  const raw = payload as Record<string, unknown>;
  if (typeof raw.active !== 'string' || !Array.isArray(raw.scenarios)) return null;
  const scenarios: ScenarioEntry[] = [];
  for (const entry of raw.scenarios) {
    if (!entry || typeof entry !== 'object' || Array.isArray(entry)) continue;
    const item = entry as Record<string, unknown>;
    if (typeof item.id !== 'string' || typeof item.title !== 'string') continue;
    scenarios.push({ id: item.id, title: item.title });
  }
  return {
    managed: raw.managed === true,
    active: raw.active,
    generation: typeof raw.generation === 'number' && Number.isFinite(raw.generation) ? raw.generation : 0,
    scenarios,
  };
}

export function scenarioTitle(snapshot: ScenariosSnapshot, id: string): string {
  return snapshot.scenarios.find((entry) => entry.id === id)?.title ?? id;
}

export function scenarioIdError(id: string): string | null {
  const trimmed = id.trim();
  if (!trimmed) return 'Bitte eine Kennung eingeben.';
  if (!SCENARIO_ID_PATTERN.test(trimmed)) {
    return 'Nur Kleinbuchstaben, Ziffern, Bindestrich und Unterstrich. Muss mit einem Buchstaben oder einer Ziffer beginnen.';
  }
  return null;
}
