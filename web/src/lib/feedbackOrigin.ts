/**
 * Where the LED of a control gets its state from.
 *
 * The daemon has no single answer to "what drives this LED", so the surface
 * derives it from data it already holds: the assignment of the control, the
 * `feedback` and `led_feedback` settings, the graphs of the configuration and
 * the compiled standard scenarios.  When none of the rules applies the answer
 * is "no feedback"; a wrong claim would be worse than a missing one.
 */

import type { Assignment } from './assignment';
import type { ControlInfo } from './deviceControls';
import type { DeviceEntry, GraphStandard, RawGraph } from './api';

export interface LedNodeRef {
  /** Graph id; `standard` for the compiled standard scenarios. */
  graph: string;
  graphTitle: string;
  node: string;
  standard: boolean;
}

export type LedOrigin =
  | {
      kind: 'executor';
      executor: number;
      page: number | 'current';
      /** `feedback.enabled`; off means the LED stays dark although the target qualifies. */
      enabled: boolean;
    }
  | ({ kind: 'graph' } & LedNodeRef)
  | { kind: 'none' };

type AnyConfig = Record<string, any>;

export interface OriginInput {
  config: AnyConfig | null;
  device: DeviceEntry;
  control: ControlInfo;
  assignment: Assignment;
  /** Compiled standard scenarios; `null` when unknown (not loaded, daemon too old). */
  standard: GraphStandard | null;
}

/** `led.set` nodes of a graph that drive the LED of `note` on `device`. */
function ledNodes(graph: RawGraph | undefined, device: string, note: number): string[] {
  const found: string[] = [];
  for (const [id, node] of Object.entries(graph?.nodes ?? {})) {
    if (node.type !== 'led.set') continue;
    if (node.device === device && Number(node.note) === note) found.push(id);
  }
  return found;
}

/** Does the profile of the device declare LED feedback, and for this note? */
function profileLights(config: AnyConfig | null, device: DeviceEntry, note: number): boolean {
  const table = config?.profiles?.[device.profile]?.led_feedback as AnyConfig | undefined;
  if (!table || typeof table !== 'object' || table.enabled === false) return false;
  const notes = table.led_notes;
  return !Array.isArray(notes) || notes.length === 0 || notes.includes(note);
}

export function ledOrigins(input: OriginInput): LedOrigin[] {
  const { config, device, control, assignment, standard } = input;
  const origins: LedOrigin[] = [];
  const note = control.note;
  if (note === null) return [{ kind: 'none' }];

  const standardOff = config?.graph?.standard_scenarios === 'off';
  if (!standardOff && standard) {
    for (const node of ledNodes(standard.graph, device.name, note)) {
      origins.push({ kind: 'graph', graph: 'standard', graphTitle: 'Eingebaute Standard-Logik', node, standard: true });
    }
  }
  const graphs = (config?.graphs ?? {}) as Record<string, RawGraph>;
  for (const [id, graph] of Object.entries(graphs)) {
    if (graph.enabled === false) continue;
    for (const node of ledNodes(graph, device.name, note)) {
      origins.push({ kind: 'graph', graph: id, graphTitle: graph.title || id, node, standard: false });
    }
  }

  if (
    assignment.kind === 'playback' &&
    assignment.target === 'button' &&
    profileLights(config, device, note)
  ) {
    origins.push({
      kind: 'executor',
      executor: assignment.executor,
      page: assignment.page,
      enabled: config?.feedback?.enabled === true,
    });
  }
  return origins.length ? origins : [{ kind: 'none' }];
}

/** Does the device's profile declare LED feedback at all (the fields apply to it)? */
export function hasLedFeedback(config: AnyConfig | null, device: DeviceEntry): boolean {
  const table = config?.profiles?.[device.profile]?.led_feedback;
  return table !== undefined && table !== null && typeof table === 'object';
}
