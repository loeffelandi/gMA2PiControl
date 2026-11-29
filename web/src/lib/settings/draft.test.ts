import { describe, expect, it } from 'vitest';

import {
  applyChanges,
  buildPatch,
  concretePath,
  dropChange,
  equalValues,
  getPath,
  isDirty,
  resetField,
  setChange,
} from './draft';

const stored = {
  led: { enabled: true, note: 9, screen_color: 8 },
  mapping: { screen_encoders: { '1': 8, '2': 7 }, screen_mode: { momentary: 'auto' } },
  profiles: { asl: { led_feedback: { protocol: 'asl-mk2', led_notes: [9, 10] } } },
};

describe('draft', () => {
  it('builds a patch from the changed leaves only', () => {
    let changes = setChange({}, 'led.note', 12, getPath(stored, 'led.note'));
    changes = setChange(changes, 'led.screen_color', 48, getPath(stored, 'led.screen_color'));

    expect(buildPatch(changes)).toEqual({ led: { note: 12, screen_color: 48 } });
    expect(isDirty(changes)).toBe(true);
  });

  it('drops the change when the value goes back to the stored one', () => {
    let changes = setChange({}, 'led.note', 12, 9);
    changes = setChange(changes, 'led.note', 9, 9);

    expect(changes).toEqual({});
    expect(isDirty(changes)).toBe(false);
    expect(buildPatch(changes)).toEqual({});
  });

  it('nests several groups and dynamic slot maps', () => {
    let changes = setChange({}, 'mapping.screen_encoders.2', 9, 7);
    changes = setChange(changes, 'mapping.screen_mode.momentary', 'asl_button_3', 'auto');
    changes = setChange(changes, 'profiles.asl.led_feedback.protocol', 'midicraft-v2', 'asl-mk2');

    expect(buildPatch(changes)).toEqual({
      mapping: { screen_encoders: { '2': 9 }, screen_mode: { momentary: 'asl_button_3' } },
      profiles: { asl: { led_feedback: { protocol: 'midicraft-v2' } } },
    });
  });

  it('removes a key with null so the default applies again', () => {
    const changes = resetField({}, 'mapping.screen_mode.momentary', 'asl_button_3');

    expect(buildPatch(changes)).toEqual({ mapping: { screen_mode: { momentary: null } } });
  });

  it('does not send a delete for a key that is not stored', () => {
    expect(resetField({}, 'led.device', undefined)).toEqual({});
  });

  it('deletes a screen-encoder slot', () => {
    const changes = setChange({}, 'mapping.screen_encoders.1', null, 8);

    expect(buildPatch(changes)).toEqual({ mapping: { screen_encoders: { '1': null } } });
  });

  it('compares lists by value', () => {
    expect(equalValues([9, 10], [9, 10])).toBe(true);
    expect(equalValues([9, 10], [10, 9])).toBe(false);
    const changes = setChange({}, 'profiles.asl.led_feedback.led_notes', [9, 10], [9, 10]);
    expect(changes).toEqual({});
  });

  it('applies the draft to a copy without touching the config', () => {
    const before = structuredClone(stored);
    let changes = setChange({}, 'led.note', 12, 9);
    changes = resetField(changes, 'mapping.screen_mode.momentary', 'auto');
    changes = setChange(changes, 'mapping.screen_encoders.3', 6, undefined);

    const merged = applyChanges(stored, changes);

    expect(merged.led.note).toBe(12);
    expect(merged.mapping.screen_mode).toEqual({});
    expect(merged.mapping.screen_encoders).toEqual({ '1': 8, '2': 7, '3': 6 });
    expect(stored).toEqual(before);
  });

  it('drops one change or all of them', () => {
    let changes = setChange({}, 'led.note', 12, 9);
    changes = setChange(changes, 'led.screen_color', 48, 8);

    expect(dropChange(changes, 'led.note')).toEqual({ 'led.screen_color': 48 });
    expect(dropChange(changes)).toEqual({});
  });

  it('turns catalog wildcards into concrete paths', () => {
    expect(concretePath('profiles.*.led_feedback.colors.*', ['asl', 'green'])).toBe(
      'profiles.asl.led_feedback.colors.green',
    );
    expect(concretePath('mapping.screen_encoders.*', [3])).toBe('mapping.screen_encoders.3');
    expect(concretePath('led.note', [])).toBe('led.note');
  });

  it('reads nested values and reports a missing path as undefined', () => {
    expect(getPath(stored, 'profiles.asl.led_feedback.protocol')).toBe('asl-mk2');
    expect(getPath(stored, 'profiles.other.led_feedback')).toBeUndefined();
    expect(getPath(stored, 'led.note.deeper')).toBeUndefined();
  });
});
