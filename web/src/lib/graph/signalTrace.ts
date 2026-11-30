/**
 * Live drawing and the event log of a graph.
 *
 * The canvas maps `GraphLive` snapshots onto CSS classes.  The log turns a
 * `graph_signals` patch into grouped rows.  A newer daemon sends `changes`
 * (evaluation order plus a wall-clock `ts`); otherwise the browser stamps the
 * message with `Date.now()`.  Consecutive events within `GROUP_MS` belong to
 * one actuation (Taste → Weiche → MA-Taste).  The buffer is capped at
 * `TRACE_LIMIT` so an unfocused window keeps the history without growing
 * forever.
 */

import type { GraphSignalChange, GraphSignalsEvent, NodeKind, SignalType } from '../api';
import { t } from '../locale.svelte';
import { portText } from './catalog';
import { parseRef } from './model';

export const FLASH_MS = 1200;
/** Consecutive events within this many seconds join one actuation. */
export const GROUP_MS = 0.15;
export const TRACE_LIMIT = 100;

export type SignalValue = boolean | number;

export interface Flash {
  /** Counts events; a changed count restarts the flash. */
  count: number;
  /** Last value: `true` for a pulse, the (signed) step for a delta. */
  value: SignalValue;
}

export interface WireLiveInput {
  type: SignalType;
  value: SignalValue | undefined;
  flash: Flash | undefined;
  /** Last number/delta that changed; ignored for bool/pulse labels. */
  changed: Flash | undefined;
  stale: boolean;
}

export interface WireLiveView {
  on: boolean;
  stale: boolean;
  showFlash: boolean;
  label: string | null;
  labelKey: number;
}

export interface TraceChange {
  ts: number;
  node: string;
  port: string;
  value: SignalValue;
}

export interface TraceEntry {
  id: number;
  ts: number;
  changes: TraceChange[];
}

export interface TraceLabels {
  typeLabel(id: string): string;
  detail(id: string): string;
  portLabel(id: string, port: string): string;
  portType(id: string, port: string): SignalType | undefined;
  kind(id: string): NodeKind | undefined;
}

export interface TraceLine {
  id: number;
  ts: number;
  node: string;
  time: string;
  text: string;
  follows: { node: string; text: string }[];
}

export interface TraceEditor {
  select(ids: string[]): void;
  centerOn(id: string): void;
  typeOf(id: string): { id: string; label: string; kind?: NodeKind } | undefined;
  portsOf(id: string): readonly { name: string; label?: string; type: SignalType }[];
}

/** CSS classes for a wire from a `GraphLive` snapshot. Stale wins over on/flash. */
export function wireLiveView(input: WireLiveInput): WireLiveView {
  if (input.stale) {
    return { on: false, stale: true, showFlash: false, label: null, labelKey: 0 };
  }
  const showFlash = (input.flash?.count ?? 0) > 0;
  if (input.type === 'bool') {
    return { on: input.value === true, stale: false, showFlash, label: null, labelKey: 0 };
  }
  if (input.type === 'pulse') {
    return { on: false, stale: false, showFlash, label: null, labelKey: input.flash?.count ?? 0 };
  }
  const changed = input.changed;
  const label = changed ? formatNumberLabel(input.type, changed.value) : null;
  const on = typeof input.value === 'number' ? input.value !== 0 : false;
  return { on, stale: false, showFlash, label, labelKey: changed?.count ?? 0 };
}

export function formatNumberLabel(type: 'number' | 'delta', value: SignalValue): string {
  const n = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(n)) return String(value);
  const rounded = Math.round(n * 1000) / 1000;
  if (type === 'delta' && rounded > 0) return `+${rounded}`;
  return String(rounded);
}

/** Groups of one `graph_signals` message, oldest first. */
export function groupsFromEvent(event: GraphSignalsEvent, now: number): TraceChange[][] {
  if (event.changes && event.changes.length > 0) {
    return groupByTick(event.changes.map(copyChange));
  }
  const ts = event.ts ?? now;
  const pulses: TraceChange[] = [];
  const seen = new Set<string>();
  for (const [node, ports] of Object.entries(event.events ?? {})) {
    for (const [port, value] of Object.entries(ports)) {
      pulses.push({ ts, node, port, value });
      seen.add(`${node}.${port}`);
    }
  }
  const levels: TraceChange[] = [];
  for (const [node, ports] of Object.entries(event.nodes ?? {})) {
    for (const [port, value] of Object.entries(ports)) {
      const key = `${node}.${port}`;
      if (seen.has(key)) continue;
      levels.push({ ts, node, port, value });
    }
  }
  if (pulses.length === 0) return levels.length ? [levels] : [];
  return [[...pulses, ...levels]];
}

function copyChange(change: GraphSignalChange): TraceChange {
  return { ts: change.ts, node: change.node, port: change.port, value: change.value };
}

/** Changes that share a timestamp (same evaluation) stay in one group. */
export function groupByTick(changes: TraceChange[], window = 0.002): TraceChange[][] {
  const groups: TraceChange[][] = [];
  for (const change of changes) {
    const last = groups.at(-1);
    if (last && Math.abs(last[0]!.ts - change.ts) <= window) last.push(change);
    else groups.push([change]);
  }
  return groups;
}

/**
 * Prepend groups, newest first.  A group within `GROUP_MS` of the current
 * newest row joins that actuation; the ring drops the oldest beyond `limit`.
 */
export function appendEntries(
  log: readonly TraceEntry[],
  groups: TraceChange[][],
  nextId: () => number,
  groupMs = GROUP_MS,
  limit = TRACE_LIMIT,
): TraceEntry[] {
  const next = log.map((entry) => ({ ...entry, changes: [...entry.changes] }));
  for (const changes of groups) {
    if (changes.length === 0) continue;
    const ts = changes[0]!.ts;
    const newest = next[0];
    if (newest && Math.abs(ts - newest.ts) <= groupMs) {
      newest.changes.push(...changes);
      if (ts > newest.ts) newest.ts = ts;
    } else {
      next.unshift({ id: nextId(), ts, changes: [...changes] });
    }
  }
  return next.slice(0, limit);
}

/** Effect and display nodes that a change reached through a wire, and that have no output of their own. */
export function inferFollows(
  changes: readonly TraceChange[],
  wires: Readonly<Record<string, string>>,
  labels: TraceLabels,
): TraceChange[] {
  const seen = new Set(changes.map((item) => `${item.node}.${item.port}`));
  const extra: TraceChange[] = [];
  for (const change of changes) {
    const source = `${change.node}.${change.port}`;
    for (const [target, from] of Object.entries(wires)) {
      if (from !== source) continue;
      const ref = parseRef(target);
      if (!ref) continue;
      const kind = labels.kind(ref.node);
      if (kind !== 'effect' && kind !== 'display') continue;
      if (seen.has(target)) continue;
      seen.add(target);
      extra.push({ ts: change.ts, node: ref.node, port: ref.port, value: change.value });
    }
  }
  return extra;
}

/** Local time with milliseconds (`HH:MM:SS.mmm`). `ts` is unix seconds. */
export function formatTime(ts: number): string {
  const date = new Date(ts * 1000);
  if (Number.isNaN(date.getTime())) return '–';
  const pad = (n: number, width: number) => String(n).padStart(width, '0');
  return `${pad(date.getHours(), 2)}:${pad(date.getMinutes(), 2)}:${pad(date.getSeconds(), 2)}.${pad(date.getMilliseconds(), 3)}`;
}

export function formatValue(
  value: SignalValue,
  port?: string,
  signal?: SignalType | null,
): string {
  if (signal === 'delta' || port === 'delta') return formatNumberLabel('delta', value);
  if (signal === 'number') return formatNumberLabel('number', value);
  if (typeof value === 'number' && signal !== 'bool' && signal !== 'pulse') {
    return formatNumberLabel('number', value);
  }
  const on = Boolean(value);
  if (port === 'released') return t('losgelassen');
  if (port === 'pressed' || signal === 'pulse') return on ? t('gedrückt') : t('losgelassen');
  if (port === 'held') return on ? t('gedrückt') : t('losgelassen');
  if (value === true) return t('an');
  if (value === false) return t('aus');
  return String(value);
}

export function nodeTitle(id: string, labels: TraceLabels): string {
  const type = labels.typeLabel(id) || id;
  const extra = labels.detail(id);
  return extra ? `${type} ${extra}` : `${type} ${id}`;
}

export function formatChange(change: TraceChange, labels: TraceLabels): string {
  const title = nodeTitle(change.node, labels);
  const port = labels.portLabel(change.node, change.port) || change.port;
  const type = labels.portType(change.node, change.port);
  const value = formatValue(change.value, change.port, type);
  if (port === value) return `${title} · ${value}`;
  return `${title} · ${port} ${value}`;
}

export function toLine(
  entry: TraceEntry,
  wires: Readonly<Record<string, string>>,
  labels: TraceLabels,
): TraceLine {
  const follows = [...entry.changes.slice(1), ...inferFollows(entry.changes, wires, labels)];
  const primary = entry.changes[0];
  return {
    id: entry.id,
    ts: entry.ts,
    node: primary?.node ?? '',
    time: formatTime(entry.ts),
    text: primary ? formatChange(primary, labels) : '',
    follows: follows.map((item) => ({ node: item.node, text: formatChange(item, labels) })),
  };
}

export function formatNumber(value: SignalValue): string {
  if (typeof value !== 'number') return String(value);
  return String(Math.round(value * 1000) / 1000);
}

export function labelsFromEditor(editor: TraceEditor): TraceLabels {
  return {
    typeLabel: (id) => editor.typeOf(id)?.label ?? id,
    detail: () => '',
    portLabel: (id, port) => {
      const found = editor.portsOf(id).find((item) => item.name === port);
      return found ? portText(found) : port;
    },
    portType: (id, port) => editor.portsOf(id).find((item) => item.name === port)?.type,
    kind: (id) => editor.typeOf(id)?.kind,
  };
}
