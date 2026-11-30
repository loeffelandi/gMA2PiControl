/**
 * Registry: which catalog groups form which section, in which tab.
 *
 * The catalog decides what exists.  This module only adds presentation that a
 * group id cannot carry (a German title, a note for the whole group) and falls
 * back to the group id for a group it has never seen, so a new catalog group
 * appears without any change to the pages.
 */

import type { ConfigSchema, FieldScope, FieldSpec } from '../api';
import { concretePath } from './draft';

interface GroupInfo {
  title: string;
  description?: string;
}

export const GROUPS: Readonly<Record<string, GroupInfo>> = {
  'led.output': {
    title: 'LED-Ausgabe',
    description:
      'Schaltet die Modus-, Fine- und Nipple-LED am ASL. Die Farben und Noten stellt die Verdrahtung am jeweiligen Knoten ein.',
  },
  'led.mode': {
    title: 'Modus-LED',
    description: 'Zeigt am ASL den effektiven Encoder-Modus: Screen-Farbe im Screen-Modus, Attribut-Farbe sonst.',
  },
  'led.channels': { title: 'LED-Kanäle' },
  'led.nipple': {
    title: 'Nipple-LED',
    description: 'Leuchtet, solange die Nipple-Taste gedrückt ist.',
  },
  'led.fine': {
    title: 'Fine-LED',
    description: 'Leuchtet, solange der Fine-Modifier gehalten wird.',
  },
  feedback: { title: 'LED-Feedback der Geräte' },
  'profile.led_feedback': { title: 'LED-Feedback je Geräteprofil' },
  'mapping.screen_mode': {
    title: 'Modifier-Taste (veraltet)',
    description: 'Veraltet: der Modifier steht in der Verdrahtung, die Taste wird im Reiter „Control“ belegt.',
  },
  'mapping.screen_encoders': {
    title: 'Encoder-Zuordnung',
    description:
      'Ziel-Encoder der MA-Oberfläche je Slot im Screen-Modus; gewählt wird er im Reiter „Control“ des Encoders.',
  },
  'mapping.resolution': { title: 'Auflösung' },
  'mapping.acceleration': { title: 'Encoder-Beschleunigung' },
  'mapping.value_acceleration': { title: 'Wert-Beschleunigung' },
  web: { title: 'Weboberfläche' },
  mcp: { title: 'KI-Zugriff (MCP)' },
  scenario: { title: 'Szenarien' },
};

/**
 * Where a user finds a field:
 *
 * - `control`: in the "Control" tab of the control it affects (the assignment
 *   form, or the settings of the group the control belongs to),
 * - `feedback`: in the "Feedback" tab of a control with an LED,
 * - `device`: in the settings of the device ("Einstellungen" of the devices tab),
 * - `standard`: in the inspector of the node of the standard scenarios (the
 *   daemon names the fields of each node, see `GET /api/graph/standard`),
 * - `advanced`: on the page "Erweitert".
 *
 * Every non-deprecated catalog group has exactly one place; a deprecated field
 * is offered nowhere.
 */
export type Place = 'control' | 'feedback' | 'device' | 'standard' | 'advanced';

export const PLACES: Readonly<Record<string, Place>> = {
  'led.output': 'device',
  'led.channels': 'device',
  'led.mode': 'standard',
  'led.fine': 'standard',
  'led.nipple': 'standard',
  feedback: 'feedback',
  'profile.led_feedback': 'feedback',
  'mapping.screen_encoders': 'control',
  'mapping.resolution': 'control',
  'mapping.acceleration': 'control',
  'mapping.value_acceleration': 'control',
  web: 'advanced',
  mcp: 'advanced',
  scenario: 'advanced',
};

/** Groups of the "Control" tab that apply to attribute encoders. */
export const ENCODER_GROUPS: readonly string[] = ['mapping.resolution', 'mapping.acceleration'];
/** Group of the "Control" tab that applies to accelerated value encoders. */
export const VALUE_ENCODER_GROUPS: readonly string[] = ['mapping.value_acceleration'];
/** Group of the "Control" tab that the assignment form of an encoder edits itself. */
export const ASSIGNMENT_GROUPS: readonly string[] = ['mapping.screen_encoders'];

/** Groups of a place, in the order they are shown. */
export function groupsOf(place: Place): string[] {
  return Object.keys(PLACES).filter((group) => PLACES[group] === place);
}

/** The one place of a field; `null` for a deprecated field or an unplaced group. */
export function placeOf(spec: FieldSpec): Place | null {
  if (spec.deprecated) return null;
  return PLACES[spec.group] ?? null;
}

/**
 * Catalog fields with their own write path on another page.  They stay in the
 * catalog (the API validates them) but are not offered a second time: the PIN
 * gate needs the PIN set together with the switch, which only the PIN form on
 * the "Einstellungen" page does.
 */
export const MANAGED_ELSEWHERE: Readonly<Record<string, string>> = {
  'web.pin_enabled': 'Einstellungen → PIN-Sperre',
  'mcp.write': 'Erweitert → KI-Zugriff (MCP)',
  'mcp.allow_commands': 'Erweitert → KI-Zugriff (MCP)',
  'scenario.active': 'Kopfzeile und Erweitert → Szenarien',
};

/**
 * Technical values that the defaults almost always get right.  Folded under
 * "Details" next to the fields the catalog marks as advanced.
 */
const DETAIL_FIELDS: ReadonlySet<string> = new Set([
  'led.device',
  'led.note',
  'led.fine_note',
  'led.nipple_note',
]);

export function isDetail(spec: FieldSpec): boolean {
  return spec.advanced === true || DETAIL_FIELDS.has(spec.path);
}

/**
 * Changes that are valid but can cut the user off.  The panel asks once before
 * saving them; the text names the consequence.
 */
export const SAVE_WARNINGS: Readonly<Record<string, (value: unknown) => string | null>> = {
  'web.bind': (value) => {
    const text = typeof value === 'string' ? value.trim() : '';
    if (text === '' || text === '0.0.0.0' || text === '::') return null;
    return (
      `Die Oberfläche hört nach dem Neustart nur noch auf „${text}“. Ist das nicht die Adresse, ` +
      'über die du gerade zugreifst, ist sie dann nicht mehr erreichbar; zurück geht es nur ' +
      'direkt am Pi.'
    );
  },
};

export function groupTitle(group: string): string {
  return GROUPS[group]?.title ?? group;
}

export function groupDescription(group: string): string | undefined {
  return GROUPS[group]?.description;
}

/**
 * A switch that makes a whole family of fields without effect.  The fields stay
 * visible and editable; the section explains the consequence.
 */
export interface Gate {
  /** Field whose value switches the family off. */
  field: string;
  covers: (spec: FieldSpec) => boolean;
  note: string;
  /** The family has no effect for this value; default: the field is `false`. */
  off?: (value: unknown) => boolean;
}

export const GATES: readonly Gate[] = [
  {
    // The channels of the LED output mean nothing while the output is off.
    field: 'led.enabled',
    covers: (spec) => spec.path.startsWith('led.') && spec.group !== 'led.output',
    note:
      'Die LED-Ausgabe ist ausgeschaltet. Die Werte werden gespeichert, haben aber keine Wirkung, ' +
      'bis „LEDs am ASL schalten“ eingeschaltet ist.',
  },
  {
    // The LED nodes of the standard scenarios are replaced by a graph.
    field: 'graph.standard_scenarios',
    off: (value) => value === 'off',
    covers: (spec) => placeOf(spec) === 'standard',
    note:
      'Durch Graph ersetzt: Die eingebaute Standard-Logik ist ausgeschaltet, die LEDs steuert ein Graph. ' +
      'Die Werte hier bleiben gespeichert, haben aber keine Wirkung.',
  },
];

/**
 * A table that may be absent: the group only has an effect once it exists.
 * Declaring writes `activateKey` with its default; removing deletes the table.
 */
export interface OptionalTable {
  table: string;
  activateKey: string;
  absent: string;
  activate: string;
  remove: string;
}

export const OPTIONAL_TABLES: Readonly<Record<string, OptionalTable>> = {
  'profile.led_feedback': {
    table: 'profiles.*.led_feedback',
    activateKey: 'protocol',
    absent:
      'Dieses Profil deklariert kein LED-Feedback. Es werden keine LEDs angesteuert, ' +
      'bis das Feedback aktiviert wird.',
    activate: 'LED-Feedback aktivieren',
    remove: 'LED-Feedback entfernen',
  },
};

export interface Section {
  group: string;
  title: string;
  description?: string;
  fields: FieldSpec[];
}

/** Sections of the given scope (or explicit groups) in catalog order. */
export function sectionsOf(
  schema: ConfigSchema,
  select: { scope?: FieldScope; groups?: readonly string[] },
): Section[] {
  const order: string[] = [];
  const byGroup = new Map<string, FieldSpec[]>();
  for (const spec of schema.fields) {
    if (select.scope && spec.scope !== select.scope) continue;
    if (select.groups && !select.groups.includes(spec.group)) continue;
    if (spec.path in MANAGED_ELSEWHERE) continue;
    let list = byGroup.get(spec.group);
    if (!list) {
      list = [];
      byGroup.set(spec.group, list);
      order.push(spec.group);
    }
    list.push(spec);
  }
  const groups = select.groups ? select.groups.filter((group) => byGroup.has(group)) : order;
  return groups.map((group) => ({
    group,
    title: groupTitle(group),
    description: groupDescription(group),
    fields: byGroup.get(group) ?? [],
  }));
}

function haystack(spec: FieldSpec): string {
  return `${spec.label} ${spec.help} ${spec.path}`.toLowerCase();
}

/** Sections that match the query by title or by a field; empty query keeps all. */
export function searchSections(sections: readonly Section[], query: string): Section[] {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length === 0) return [...sections];
  const result: Section[] = [];
  for (const section of sections) {
    const title = `${section.title} ${section.group}`.toLowerCase();
    if (words.every((word) => title.includes(word))) {
      result.push(section);
      continue;
    }
    const fields = section.fields.filter((spec) => {
      const text = `${title} ${haystack(spec)}`;
      return words.every((word) => text.includes(word));
    });
    if (fields.length > 0) result.push({ ...section, fields });
  }
  return result;
}

/** One editable instance of a catalog field: its wildcards filled in. */
export interface Instance {
  spec: FieldSpec;
  path: string;
  label: string;
}

function keysOf(spec: FieldSpec): string[] {
  if (spec.key_enum) return [...spec.key_enum];
  if (spec.key_min !== undefined && spec.key_max !== undefined) {
    const keys: string[] = [];
    for (let key = spec.key_min; key <= spec.key_max; key += 1) keys.push(String(key));
    return keys;
  }
  return [];
}

/**
 * Concrete fields of a catalog entry.  A leading `profiles.*` takes the given
 * profile (none: no instance); another `*` yields one row per allowed key.
 */
export function instancesOf(spec: FieldSpec, profile: string | null): Instance[] {
  const parts = spec.path.split('.');
  const wildcards = parts.filter((part) => part === '*').length;
  if (wildcards === 0) return [{ spec, path: spec.path, label: spec.label }];
  const perProfile = parts[0] === 'profiles' && parts[1] === '*';
  if (perProfile && !profile) return [];
  const rest = wildcards - (perProfile ? 1 : 0);
  if (rest === 0) return [{ spec, path: concretePath(spec.path, [profile as string]), label: spec.label }];
  if (rest > 1) return [];
  return keysOf(spec).map((key) => ({
    spec,
    path: concretePath(spec.path, perProfile ? [profile as string, key] : [key]),
    label: `${spec.label} ${key}`,
  }));
}

/** Catalog entry a concrete path belongs to, `undefined` for unmanaged paths. */
export function specForPath(schema: ConfigSchema, path: string): FieldSpec | undefined {
  const parts = path.split('.');
  return schema.fields.find((spec) => {
    const pattern = spec.path.split('.');
    return (
      pattern.length === parts.length &&
      pattern.every((part, index) => part === '*' || part === parts[index])
    );
  });
}

/** The sibling a `visible_when` condition looks at, as a concrete path. */
export function conditionPath(schema: ConfigSchema, spec: FieldSpec, path: string): string | null {
  if (!spec.visible_when) return null;
  const pattern = spec.path.split('.');
  const concrete = path.split('.');
  for (let depth = pattern.length - 1; depth > 0; depth -= 1) {
    const candidate = `${pattern.slice(0, depth).join('.')}.${spec.visible_when.key}`;
    if (schema.fields.some((other) => other.path === candidate)) {
      return `${concrete.slice(0, depth).join('.')}.${spec.visible_when.key}`;
    }
  }
  return null;
}
