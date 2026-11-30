/**
 * Templates: small graph fragments for common wirings.
 *
 * A template is no special node: it builds a `Clip` of ordinary nodes and
 * wires, which the editor pastes with fresh ids.  The slots are the few
 * values the user has to name (controls, hardkeys, a LED note); their defaults
 * are real names of the shipped profiles, so every template is valid as it is.
 * `templates.fixture.json` holds the built default graphs and the daemon's
 * own validation checks every one of them (`tests/test_graph_templates.py`),
 * so a template cannot drift from the node catalog.
 */

import { t, tFill } from '../locale.svelte';
import type { GraphCatalog } from './catalog';
import type { Clip, GraphNode } from './model';

export interface TemplateSlot {
  id: string;
  label: string;
  kind: 'control' | 'hardkey' | 'text' | 'integer';
  value: string | number;
  help?: string;
}

export interface Template {
  id: string;
  title: string;
  description: string;
  slots: TemplateSlot[];
  /** Node types the template needs; it is offered only when the catalog has them all. */
  requires: string[];
  build(values: Readonly<Record<string, string | number>>): Clip;
}

type Values = Readonly<Record<string, string | number>>;

const node = (
  type: string,
  x: number,
  y: number,
  params: Record<string, unknown> = {},
): GraphNode => ({ type, params, x, y });

const text = (values: Values, id: string): string => String(values[id] ?? '').trim();
const whole = (values: Values, id: string): number => Math.trunc(Number(values[id]));

export const TEMPLATES: readonly Template[] = [
  {
    id: 'layer-key',
    title: 'Zweitbelegung per Ebenen-Taste',
    description:
      'Eine Taste löst einen Hardkey aus, solange die Ebenen-Taste nicht gehalten ist, und einen zweiten, solange sie gehalten ist.',
    requires: ['input.control', 'route.switch', 'ma.hardkey'],
    slots: [
      { id: 'layer', label: 'Ebenen-Taste', kind: 'control', value: 'asl_click_1' },
      { id: 'key', label: 'Taste', kind: 'control', value: 'asl_click_2' },
      { id: 'base', label: 'Hardkey ohne Ebene', kind: 'hardkey', value: 'GO_PLUS' },
      { id: 'second', label: 'Hardkey mit Ebene', kind: 'hardkey', value: 'PAUSE' },
    ],
    build: (values) => ({
      nodes: {
        layer: node('input.control', 0, 160, { control: text(values, 'layer'), consume: true }),
        key: node('input.control', 0, 0, { control: text(values, 'key'), consume: true }),
        switch: node('route.switch', 300, 40, { signal: 'bool', outputs: 2, selector: 'bool' }),
        base: node('ma.hardkey', 600, 0, { hardkey: text(values, 'base') }),
        second: node('ma.hardkey', 600, 130, { hardkey: text(values, 'second') }),
      },
      wires: {
        'switch.in': 'key.held',
        'switch.select': 'layer.held',
        'base.in': 'switch.out0',
        'second.in': 'switch.out1',
      },
    }),
  },
  {
    id: 'mode-led',
    title: 'Modus mit LED',
    description:
      'Eine Taste schaltet einen Modus ein und aus. Eine LED zeigt ihn an, und das Signal steht anderen Graphen zur Verfügung.',
    requires: ['input.control', 'state.toggle', 'led.set', 'status.signal'],
    slots: [
      { id: 'key', label: 'Taste', kind: 'control', value: 'asl_click_3' },
      { id: 'name', label: 'Name des Signals', kind: 'text', value: 'modus' },
      { id: 'device', label: 'LED-Gerät', kind: 'text', value: 'asl-mk2-e4b3' },
      { id: 'note', label: 'LED-Note', kind: 'integer', value: 20 },
    ],
    build: (values) => ({
      nodes: {
        key: node('input.control', 0, 0, { control: text(values, 'key'), consume: true }),
        toggle: node('state.toggle', 300, 0),
        led: node('led.set', 600, 0, { device: text(values, 'device'), note: whole(values, 'note') }),
        signal: node('status.signal', 600, 190, { name: text(values, 'name'), signal: 'bool' }),
      },
      wires: {
        'toggle.toggle': 'key.pressed',
        'led.on': 'toggle.out',
        'signal.in': 'toggle.out',
      },
    }),
  },
  {
    id: 'hold-mode',
    title: 'Halten für Modus',
    description:
      'Der Modus gilt nur, solange die Taste gehalten wird. Die LED leuchtet währenddessen.',
    requires: ['input.control', 'led.set', 'status.signal'],
    slots: [
      { id: 'key', label: 'Taste', kind: 'control', value: 'asl_click_4' },
      { id: 'name', label: 'Name des Signals', kind: 'text', value: 'halten' },
      { id: 'device', label: 'LED-Gerät', kind: 'text', value: 'asl-mk2-e4b3' },
      { id: 'note', label: 'LED-Note', kind: 'integer', value: 21 },
    ],
    build: (values) => ({
      nodes: {
        key: node('input.control', 0, 0, { control: text(values, 'key'), consume: true }),
        led: node('led.set', 300, 0, { device: text(values, 'device'), note: whole(values, 'note') }),
        signal: node('status.signal', 300, 190, { name: text(values, 'name'), signal: 'bool' }),
      },
      wires: {
        'led.on': 'key.held',
        'signal.in': 'key.held',
      },
    }),
  },
  {
    id: 'executor-led',
    title: 'Executor-Rückmeldung auf LED',
    description: 'Eine LED leuchtet, solange der gewählte Executor in der MA läuft.',
    requires: ['input.executor', 'led.set'],
    slots: [
      { id: 'executor', label: 'Executor', kind: 'integer', value: 101 },
      { id: 'device', label: 'LED-Gerät', kind: 'text', value: 'asl-mk2-e4b3' },
      { id: 'note', label: 'LED-Note', kind: 'integer', value: 22 },
    ],
    build: (values) => ({
      nodes: {
        executor: node('input.executor', 0, 0, { page: 'current', executor: whole(values, 'executor') }),
        led: node('led.set', 300, 0, { device: text(values, 'device'), note: whole(values, 'note') }),
      },
      wires: { 'led.on': 'executor.running' },
    }),
  },
  {
    id: 'bank-modifier',
    title: 'Bank per Modifier + Taste',
    description:
      'Ein Modifier gehalten plus Taste wählt eine Bank des Geräts. Solange der Modifier gehalten wird, zeigt das Gerät die aktive Bank. Ohne Modifier behält die Taste ihre normale Belegung.',
    requires: ['input.control', 'route.switch', 'logic.edge', 'mapping.default', 'bank.select', 'bank.indicator'],
    slots: [
      { id: 'modifier', label: 'Modifier', kind: 'control', value: 'asl_bank' },
      { id: 'key', label: 'Taste', kind: 'control', value: 'asl_click_1' },
      { id: 'device', label: 'Gerät', kind: 'text', value: 'midicraft-enc' },
      { id: 'bank', label: 'Bank', kind: 'integer', value: 2 },
    ],
    build: (values) => ({
      nodes: {
        key: node('input.control', 0, 0, { control: text(values, 'key'), consume: true }),
        modifier: node('input.control', 0, 160, { control: text(values, 'modifier') }),
        switch: node('route.switch', 300, 40, { signal: 'bool', outputs: 2, selector: 'bool' }),
        normal: node('mapping.default', 600, 0, { signal: 'bool' }),
        edge: node('logic.edge', 600, 130),
        bank: node('bank.select', 880, 130, { device: text(values, 'device'), bank: whole(values, 'bank') }),
        shown: node('bank.indicator', 300, 260, { device: text(values, 'device') }),
      },
      wires: {
        'switch.in': 'key.held',
        'switch.select': 'modifier.held',
        'normal.in': 'switch.out0',
        'edge.in': 'switch.out1',
        'bank.in': 'edge.rising',
        'shown.in': 'modifier.held',
      },
    }),
  },
];

/** The slot values a template starts with. */
export function defaultValues(template: Template): Record<string, string | number> {
  return Object.fromEntries(template.slots.map((slot) => [slot.id, slot.value]));
}

/** Node types the template needs that the daemon does not offer. */
export function missingTypes(template: Template, catalog: GraphCatalog | null): string[] {
  const known = new Set(catalog?.types.map((type) => type.id) ?? []);
  return template.requires.filter((id) => !known.has(id));
}

/** What a slot value is worth: empty text or a non-number is refused before the template is inserted. */
export function slotError(slot: TemplateSlot, value: string | number | undefined): string | null {
  if (slot.kind === 'integer') {
    return typeof value === 'number' && Number.isInteger(value) && value >= 0
      ? null
      : tFill('{label}: ganze Zahl erforderlich', { label: t(slot.label) });
  }
  return String(value ?? '').trim() === ''
    ? tFill('{label}: darf nicht leer sein', { label: t(slot.label) })
    : null;
}
