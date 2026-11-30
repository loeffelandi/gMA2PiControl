import { describe, expect, it } from 'vitest';

import { schema, specOf } from './fixtures';
import {
  ASSIGNMENT_GROUPS,
  conditionPath,
  ENCODER_GROUPS,
  GATES,
  groupsOf,
  groupTitle,
  instancesOf,
  MANAGED_ELSEWHERE,
  PLACES,
  placeOf,
  searchSections,
  sectionsOf,
  specForPath,
  VALUE_ENCODER_GROUPS,
  type Place,
} from './layout';
import { noteConflicts } from './notes';

describe('sections', () => {
  it('group the catalog by scope in catalog order', () => {
    const groups = sectionsOf(schema, { scope: 'mapping' }).map((section) => section.group);
    expect(groups).toEqual([
      'mapping.screen_mode',
      'mapping.screen_encoders',
      'mapping.resolution',
      'mapping.acceleration',
      'mapping.value_acceleration',
    ]);
  });

  it('cover every catalog field exactly once across the scopes, except those managed elsewhere', () => {
    const seen = (['device', 'mapping', 'global'] as const).flatMap((scope) =>
      sectionsOf(schema, { scope }).flatMap((section) => section.fields.map((spec) => spec.path)),
    );
    const elsewhere = Object.keys(MANAGED_ELSEWHERE);
    for (const path of elsewhere) expect(specForPath(schema, path), path).toBeDefined();
    expect(seen.length).toBe(schema.fields.length - elsewhere.length);
    expect(new Set(seen).size).toBe(seen.length);
    expect(seen.filter((path) => elsewhere.includes(path))).toEqual([]);
  });

  it('puts the global fields into one shared section', () => {
    const sections = sectionsOf(schema, { scope: 'global' });
    expect(sections.map((section) => [section.group, section.title])).toEqual([['web', 'Weboberfläche']]);
    expect(sections[0].fields.map((spec) => spec.path)).toEqual(['web.bind', 'web.port']);
  });

  it('title every catalog group so no raw group id reaches the page', () => {
    for (const spec of schema.fields) expect(groupTitle(spec.group)).not.toBe(spec.group);
  });

  it('fall back to the group id for a group the registry does not know', () => {
    expect(groupTitle('led.future')).toBe('led.future');
  });

  it('can be selected by explicit groups, keeping the given order', () => {
    const groups = sectionsOf(schema, { groups: ['led.fine', 'led.mode'] }).map((s) => s.group);
    expect(groups).toEqual(['led.fine', 'led.mode']);
  });

  it('are filtered by title, group id, label, help and path', () => {
    const sections = sectionsOf(schema, { scope: 'device' });
    expect(searchSections(sections, '').length).toBe(sections.length);
    expect(searchSections(sections, 'Fine-LED').map((s) => s.group)).toContain('led.fine');
    const byPath = searchSections(sections, 'led.nipple_note');
    expect(byPath.map((s) => s.group)).toEqual(['led.nipple']);
    expect(byPath[0].fields.map((f) => f.path)).toEqual(['led.nipple_note']);
    expect(searchSections(sections, 'quatsch')).toEqual([]);
  });
});

const PLACE_LIST: readonly Place[] = ['control', 'feedback', 'device', 'standard', 'advanced'];

describe('placement', () => {
  const live = schema.fields.filter((spec) => !spec.deprecated);

  it('gives every non-deprecated catalog field exactly one place', () => {
    const seen: string[] = [];
    for (const place of PLACE_LIST) {
      const shown = sectionsOf(schema, { groups: groupsOf(place) }).flatMap((section) =>
        section.fields.filter((spec) => !spec.deprecated).map((spec) => spec.path),
      );
      // The PIN switch is written by the PIN form of "Erweitert", the one place of its group.
      const managed = live
        .filter((spec) => spec.path in MANAGED_ELSEWHERE && placeOf(spec) === place)
        .map((spec) => spec.path);
      for (const path of [...shown, ...managed]) {
        expect(placeOf(specOf(path)), path).toBe(place);
        seen.push(path);
      }
    }
    expect(new Set(seen).size).toBe(seen.length);
    expect([...seen].sort()).toEqual(live.map((spec) => spec.path).sort());
  });

  it('offers no deprecated field anywhere', () => {
    const deprecated = schema.fields.filter((spec) => spec.deprecated);
    expect(deprecated.length).toBeGreaterThan(0);
    for (const spec of deprecated) expect(placeOf(spec), spec.path).toBeNull();
  });

  it('knows no group the catalog lacks, and the catalog no unplaced group', () => {
    const groups = new Set(live.map((spec) => spec.group));
    for (const group of Object.keys(PLACES)) expect(groups.has(group), group).toBe(true);
    for (const group of groups) expect(PLACES[group], group).toBeDefined();
  });

  it('puts the groups where the design says', () => {
    expect(groupsOf('device')).toEqual(['led.output', 'led.channels']);
    expect(groupsOf('standard')).toEqual(['led.mode', 'led.fine', 'led.nipple']);
    expect(groupsOf('feedback')).toEqual(['feedback', 'profile.led_feedback']);
    expect(groupsOf('advanced')).toEqual(['web', 'mcp', 'scenario']);
  });

  it('keeps the groups of the "Control" tab in the lists its components use', () => {
    expect([...ENCODER_GROUPS, ...VALUE_ENCODER_GROUPS, ...ASSIGNMENT_GROUPS].sort()).toEqual(
      groupsOf('control').sort(),
    );
  });

  it('titles every group of every place', () => {
    for (const group of Object.keys(PLACES)) expect(groupTitle(group), group).not.toBe(group);
  });
});

describe('gates', () => {
  const covered = (field: string): string[] => {
    const gate = GATES.find((entry) => entry.field === field)!;
    return schema.fields.filter((spec) => gate.covers(spec)).map((spec) => spec.path);
  };

  it('lets the LED output switch cover the channels and the LED functions, not the switch and its device', () => {
    const paths = covered('led.enabled');
    expect(paths).toContain('led.color_channel');
    expect(paths).toContain('led.note');
    expect(paths).not.toContain('led.enabled');
    expect(paths).not.toContain('led.device');
  });

  it('lets the standard scenarios cover only the fields of their nodes', () => {
    const paths = covered('graph.standard_scenarios');
    expect(paths.length).toBeGreaterThan(0);
    for (const path of paths) expect(placeOf(specOf(path)), path).toBe('standard');
  });
});

describe('instances', () => {
  it('leave a plain path alone', () => {
    expect(instancesOf(specOf('led.note'), null)).toEqual([
      { spec: specOf('led.note'), path: 'led.note', label: specOf('led.note').label },
    ]);
  });

  it('fill the profile and skip per-profile fields without one', () => {
    const spec = specOf('profiles.*.led_feedback.protocol');
    expect(instancesOf(spec, null)).toEqual([]);
    expect(instancesOf(spec, 'asl')[0].path).toBe('profiles.asl.led_feedback.protocol');
  });

  it('expand a slot map to one row per allowed key', () => {
    const rows = instancesOf(specOf('mapping.screen_encoders.*'), null);
    expect(rows.map((row) => row.path)).toEqual([1, 2, 3, 4].map((n) => `mapping.screen_encoders.${n}`));
    expect(rows[0].label).toBe('Screen-Encoder 1');
  });

  it('expand a palette map per profile and colour name', () => {
    const rows = instancesOf(specOf('profiles.*.led_feedback.colors.*'), 'asl');
    expect(rows.length).toBe(specOf('profiles.*.led_feedback.colors.*').key_enum!.length);
    expect(rows[0].path).toBe('profiles.asl.led_feedback.colors.white');
  });
});

describe('paths', () => {
  it('find the catalog entry of a concrete path', () => {
    expect(specForPath(schema, 'profiles.x.led_feedback.colors.red')?.path).toBe(
      'profiles.*.led_feedback.colors.*',
    );
    expect(specForPath(schema, 'led.brightness')?.path).toBe('led.brightness');
    expect(specForPath(schema, 'led.unmanaged')).toBeUndefined();
    expect(specForPath(schema, 'led')).toBeUndefined();
  });

  it('resolve the sibling a visibility condition looks at', () => {
    const spec = specOf('profiles.*.led_feedback.dark_level');
    expect(conditionPath(schema, spec, 'profiles.asl.led_feedback.dark_level')).toBe(
      'profiles.asl.led_feedback.protocol',
    );
    const colors = specOf('profiles.*.led_feedback.colors.*');
    expect(conditionPath(schema, colors, 'profiles.asl.led_feedback.colors.red')).toBe(
      'profiles.asl.led_feedback.protocol',
    );
    expect(conditionPath(schema, specOf('led.note'), 'led.note')).toBeNull();
  });
});

describe('note conflicts', () => {
  it('name both functions at both fields', () => {
    const result = noteConflicts([
      { path: 'led.note', owner: 'led.mode', notes: [9] },
      { path: 'led.fine_note', owner: 'led.fine', notes: [9] },
      { path: 'led.nipple_note', owner: 'led.nipple', notes: [10] },
    ]);
    expect(result['led.note']).toBe('Note 9: Modus-LED und Fine-LED beanspruchen dieselbe Note');
    expect(result['led.fine_note']).toBe('Note 9: Fine-LED und Modus-LED beanspruchen dieselbe Note');
    expect(result['led.nipple_note']).toBeUndefined();
  });

  it('see a profile note list as a claim of its own', () => {
    const result = noteConflicts([
      { path: 'led.note', owner: 'led.mode', notes: [9] },
      { path: 'profiles.asl.led_feedback.led_notes', owner: 'profile.led_notes', notes: [1, 9] },
    ]);
    expect(result['led.note']).toContain('LED-Feedback des Profils');
    expect(result['profiles.asl.led_feedback.led_notes']).toContain('Note 9');
  });

  it('report nothing without a clash', () => {
    expect(noteConflicts([{ path: 'a', owner: 'led.mode', notes: [1] }])).toEqual({});
  });
});
