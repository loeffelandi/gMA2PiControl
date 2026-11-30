import { describe, expect, it } from 'vitest';

import type { DeviceEntry, GraphStandard } from './api';
import type { ControlInfo } from './deviceControls';
import { hasLedFeedback, ledOrigins } from './feedbackOrigin';
import type { Assignment } from './assignment';

const device = { name: 'asl', profile: 'asl-profile' } as unknown as DeviceEntry;

function control(note: number | null, id = 'key'): ControlInfo {
  return { id, kind: 'button', label: null, encoderId: null, note, bound: note !== null };
}

const button: Assignment = { kind: 'playback', page: 1, executor: 7, target: 'button' };

const standard = (node: Record<string, unknown>): GraphStandard => ({
  active: true,
  notes: [],
  graph: { nodes: { led_x: { type: 'led.set', ...node } }, wires: {} },
  settings: {},
});

function origins(options: {
  config?: Record<string, any>;
  note?: number | null;
  assignment?: Assignment;
  standard?: GraphStandard | null;
}) {
  return ledOrigins({
    config: options.config ?? {},
    device,
    control: control(options.note === undefined ? 5 : options.note),
    assignment: options.assignment ?? { kind: 'none' },
    standard: options.standard ?? null,
  });
}

const feedbackProfile = (table: Record<string, unknown> = { protocol: 'asl-mk2' }) => ({
  profiles: { 'asl-profile': { led_feedback: table } },
});

describe('ledOrigins', () => {
  it('has no origin without a bound note', () => {
    expect(origins({ note: null, assignment: button, config: feedbackProfile() })).toEqual([{ kind: 'none' }]);
  });

  it('reports the executor feedback of a button target when the profile declares LEDs', () => {
    expect(
      origins({ assignment: button, config: { ...feedbackProfile(), feedback: { enabled: true } } }),
    ).toEqual([{ kind: 'executor', executor: 7, page: 1, enabled: true }]);
  });

  it('marks the executor feedback as off when `feedback.enabled` is not set', () => {
    const [origin] = origins({ assignment: button, config: feedbackProfile() });
    expect(origin).toMatchObject({ kind: 'executor', enabled: false });
  });

  it.each([
    ['a fader target', { ...button, target: 'fader' } as Assignment, feedbackProfile()],
    ['a profile without LED feedback', button, {}],
    ['LED feedback switched off for the profile', button, feedbackProfile({ protocol: 'asl-mk2', enabled: false })],
    ['a note outside `led_notes`', button, feedbackProfile({ protocol: 'asl-mk2', led_notes: [1, 2] })],
    ['no assignment', { kind: 'none' } as Assignment, feedbackProfile()],
  ])('does not claim executor feedback for %s', (_name, assignment, config) => {
    expect(origins({ assignment, config })).toEqual([{ kind: 'none' }]);
  });

  it('accepts a note listed in `led_notes`', () => {
    const [origin] = origins({
      assignment: button,
      config: feedbackProfile({ protocol: 'asl-mk2', led_notes: [5] }),
    });
    expect(origin.kind).toBe('executor');
  });

  it('finds the LED node of the standard graph by device and note', () => {
    expect(origins({ standard: standard({ device: 'asl', note: 5 }) })).toEqual([
      { kind: 'graph', graph: 'standard', graphTitle: 'Standard-Graph', node: 'led_x', standard: true },
    ]);
  });

  it('skips LED nodes of another device or note, and the compiled standard once another graph is active', () => {
    expect(origins({ standard: standard({ device: 'other', note: 5 }) })).toEqual([{ kind: 'none' }]);
    expect(origins({ standard: standard({ device: 'asl', note: 6 }) })).toEqual([{ kind: 'none' }]);
    expect(
      origins({
        standard: standard({ device: 'asl', note: 5 }),
        config: { graph: { active: 'other' } },
      }),
    ).toEqual([{ kind: 'none' }]);
  });

  it('finds LED nodes of the active graph and lists every source', () => {
    const config = {
      ...feedbackProfile(),
      graph: { active: 'a' },
      graphs: {
        a: { title: 'Alpha', nodes: { n1: { type: 'led.set', device: 'asl', note: 5 } } },
        b: { nodes: { n2: { type: 'led.set', device: 'asl', note: 5 } } },
      },
    };
    expect(origins({ config, assignment: button }).map((origin) => origin.kind)).toEqual(['graph', 'executor']);
    expect(origins({ config })[0]).toMatchObject({ graph: 'a', graphTitle: 'Alpha', node: 'n1', standard: false });
  });
});

describe('hasLedFeedback', () => {
  it('is true for a profile that declares the table', () => {
    expect(hasLedFeedback(feedbackProfile(), device)).toBe(true);
    expect(hasLedFeedback({ profiles: { 'asl-profile': {} } }, device)).toBe(false);
    expect(hasLedFeedback(null, device)).toBe(false);
  });
});
