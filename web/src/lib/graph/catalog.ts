/**
 * The node catalog as the editor uses it.
 *
 * The editor knows no node type of its own: ports, parameters and categories
 * come from `GET /api/graph/nodes`.  `resolvePorts` repeats the daemon's rule
 * expansion (`PortRule.expand`), so the editor draws the ports the runtime uses.
 */

import type {
  FieldSpec,
  GraphCatalog,
  GraphNodeType,
  GraphPort,
  GraphPortRule,
  SignalType,
} from '../api';
import { t } from '../locale.svelte';

export type { GraphCatalog, GraphNodeType, GraphPort, SignalType };

/** Look and wording of a signal type; shape and label keep it readable without colour. */
export interface SignalStyle {
  label: string;
  color: string;
  shape: 'circle' | 'diamond' | 'arrow' | 'square';
  /** Dash pattern of the wire, `none` for a solid line. */
  dash: string;
}

export const SIGNAL_STYLES: Record<SignalType, SignalStyle> = {
  bool: { label: 'Ein/Aus', color: '#6cbb89', shape: 'circle', dash: 'none' },
  pulse: { label: 'Impuls', color: '#e0a458', shape: 'diamond', dash: '6 3' },
  delta: { label: 'Drehschritte', color: '#6ea8e0', shape: 'arrow', dash: '2 3' },
  number: { label: 'Zahl', color: '#c58be0', shape: 'square', dash: '10 3 2 3' },
};

/** Signal-type name in the active language. */
export function signalLabel(type: SignalType): string {
  return t(SIGNAL_STYLES[type].label);
}

export function isSignal(value: unknown): value is SignalType {
  return value === 'bool' || value === 'pulse' || value === 'delta' || value === 'number';
}

/** The signal a node type shows as its colour: the first output, else the first port. */
export function leadSignal(type: GraphNodeType | undefined): SignalType {
  const ports = type?.ports ?? [];
  return ports.find((port) => port.direction === 'out')?.type ?? ports[0]?.type ?? 'bool';
}

/** Types by id; the editor looks nodes up through this. */
export function indexTypes(catalog: GraphCatalog): Map<string, GraphNodeType> {
  return new Map(catalog.types.map((type) => [type.id, type]));
}

/** Parameter defaults; a parameter without default (`null`) is required and left unset. */
export function paramDefaults(type: GraphNodeType): Record<string, unknown> {
  const defaults: Record<string, unknown> = {};
  for (const spec of type.params) {
    if (spec.default !== null && spec.default !== undefined) defaults[spec.path] = spec.default;
  }
  return defaults;
}

/** The effective value of a parameter: the set value, else its default. */
export function paramValue(
  type: GraphNodeType,
  params: Readonly<Record<string, unknown>>,
  path: string,
): unknown {
  if (path in params) return params[path];
  return type.params.find((spec) => spec.path === path)?.default ?? null;
}

function expandRule(rule: GraphPortRule, values: Readonly<Record<string, unknown>>): GraphPort[] {
  if (rule.when && values[rule.when.key] !== rule.when.equals) return [];
  const count = typeof rule.count === 'string' ? values[rule.count.slice(1)] : (rule.count ?? 1);
  const signal = rule.type.startsWith('$') ? values[rule.type.slice(1)] : rule.type;
  if (typeof count !== 'number' || !Number.isInteger(count) || !isSignal(signal)) return [];
  const start = rule.start ?? 0;
  return Array.from({ length: Math.max(0, count) }, (_, index) => ({
    name: rule.name.replace('{n}', String(start + index)),
    direction: rule.direction,
    type: signal,
    required: rule.required,
    label: (rule.label ?? rule.name).replace('{n}', String(start + index)),
    help: rule.help,
  }));
}

/** Ports of `type` for these parameters (unset ones take their defaults). */
export function resolvePorts(
  type: GraphNodeType,
  params: Readonly<Record<string, unknown>> = {},
): GraphPort[] {
  const values = { ...paramDefaults(type), ...params };
  return type.port_rules.flatMap((rule) => expandRule(rule, values));
}

export interface Palette {
  category: string;
  types: GraphNodeType[];
}

/** Types grouped by category in catalog order; `filter` matches label, id and help. */
export function paletteOf(catalog: GraphCatalog, filter = ''): Palette[] {
  const needle = filter.trim().toLowerCase();
  const groups = new Map<string, GraphNodeType[]>();
  for (const type of catalog.types) {
    if (
      needle &&
      !`${type.label} ${type.id} ${type.help} ${type.category} ${t(type.category)}`
        .toLowerCase()
        .includes(needle)
    ) {
      continue;
    }
    const list = groups.get(type.category) ?? [];
    list.push(type);
    groups.set(type.category, list);
  }
  return [...groups].map(([category, types]) => ({ category, types }));
}

/** The parameters of a type the user can edit (the editor's own `x`/`y` are not among them). */
export function editableParams(type: GraphNodeType): FieldSpec[] {
  return type.params.filter((spec) => !spec.deprecated);
}

/** What a person reads for a port: its label, else its id. */
export function portText(port: { name: string; label?: string }): string {
  return port.label || port.name;
}

/** Port label for lists and accessible names: `Weiche · Ausgang 0`. */
export function portLabel(typeLabel: string, port: string): string {
  return `${typeLabel} · ${port}`;
}
