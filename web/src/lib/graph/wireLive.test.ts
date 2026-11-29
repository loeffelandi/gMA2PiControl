import { describe, expect, it } from 'vitest';

import type { GraphSignalsEvent, NodeKind, SignalType } from '../api';
import {
  TRACE_LIMIT,
  appendEntries,
  formatChange,
  formatTime,
  formatValue,
  groupsFromEvent,
  wireLiveView,
  type TraceChange,
  type TraceLabels,
} from './signalTrace';

const labels: TraceLabels = {
  typeLabel: (id) => ({ key: 'Control', exec: 'Playback-Taste', tog: 'Umschalter' }[id] ?? id),
  detail: (id) => ({ key: 'mc_row1_1' }[id] ?? ''),
  portLabel: (_id, port) =>
    ({ pressed: 'gedrückt', held: 'gehalten', out: 'Zustand' }[port] ?? port),
  portType: (_id, port): SignalType | undefined =>
    ({ pressed: 'pulse', held: 'bool', out: 'bool', delta: 'delta' }[port] as SignalType),
  kind: (id): NodeKind | undefined => ({ key: 'source', exec: 'effect', tog: 'state' }[id] as NodeKind),
};

describe('wireLiveView', () => {
  it('marks a true bool as on and a false one as off', () => {
    expect(wireLiveView({ type: 'bool', value: true, flash: undefined, changed: undefined, stale: false }).on).toBe(
      true,
    );
    expect(wireLiveView({ type: 'bool', value: false, flash: undefined, changed: undefined, stale: false }).on).toBe(
      false,
    );
  });

  it('shows no activity when the values are stale, even if they were on', () => {
    const view = wireLiveView({
      type: 'bool',
      value: true,
      flash: { count: 3, value: true },
      changed: { count: 1, value: 4 },
      stale: true,
    });
    expect(view).toEqual({ on: false, stale: true, showFlash: false, label: null, labelKey: 0 });
  });

  it('restarts a flash when the count changes', () => {
    const first = wireLiveView({
      type: 'pulse',
      value: undefined,
      flash: { count: 1, value: true },
      changed: undefined,
      stale: false,
    });
    const again = wireLiveView({
      type: 'pulse',
      value: undefined,
      flash: { count: 2, value: true },
      changed: undefined,
      stale: false,
    });
    expect(first.showFlash).toBe(true);
    expect(again.showFlash).toBe(true);
    expect(again.labelKey).toBe(2);
    expect(again.labelKey).not.toBe(first.labelKey);
  });

  it('labels number and delta only after a change', () => {
    const idle = wireLiveView({
      type: 'number',
      value: 3.5,
      flash: undefined,
      changed: undefined,
      stale: false,
    });
    expect(idle.label).toBeNull();
    const changed = wireLiveView({
      type: 'delta',
      value: 0,
      flash: { count: 1, value: 3 },
      changed: { count: 2, value: 3 },
      stale: false,
    });
    expect(changed.label).toBe('+3');
    expect(changed.labelKey).toBe(2);
    expect(changed.showFlash).toBe(true);
  });
});

describe('appendEntries', () => {
  it('prepends newest first and keeps at most TRACE_LIMIT', () => {
    let seq = 0;
    const first = appendEntries([], [[{ ts: 1, node: 'a', port: 'out', value: true }]], () => ++seq);
    const many: TraceChange[][] = Array.from({ length: TRACE_LIMIT + 5 }, (_, i) => [
      { ts: i + 2, node: 'n', port: 'out', value: i },
    ]);
    const log = appendEntries(first, many, () => ++seq);
    expect(log).toHaveLength(TRACE_LIMIT);
    expect(log[0].changes[0].ts).toBe(TRACE_LIMIT + 6);
    expect(log[0].id).toBeGreaterThan(log[1].id);
  });

  it('groups consecutive events within 150 ms as one actuation', () => {
    let seq = 0;
    const first = appendEntries([], [[{ ts: 10.0, node: 'key', port: 'pressed', value: true }]], () => ++seq);
    const chained = appendEntries(first, [[{ ts: 10.12, node: 'tog', port: 'out', value: true }]], () => ++seq);
    expect(chained).toHaveLength(1);
    expect(chained[0].changes.map((item) => item.node)).toEqual(['key', 'tog']);
    const later = appendEntries(chained, [[{ ts: 10.4, node: 'key', port: 'released', value: true }]], () => ++seq);
    expect(later).toHaveLength(2);
    expect(later[0].changes[0].port).toBe('released');
  });
});

describe('groupsFromEvent', () => {
  it('synthesizes Taste → Weiche as one group when changes are missing', () => {
    const event: GraphSignalsEvent = {
      graph: 'g',
      nodes: { key: { held: true }, tog: { out: true } },
      signals: {},
      events: { key: { pressed: true } },
    };
    const [group] = groupsFromEvent(event, 50);
    expect(group.map((item) => `${item.node}.${item.port}`)).toEqual(['key.pressed', 'key.held', 'tog.out']);
  });
});

describe('wording', () => {
  it('formats time with milliseconds and port values in German', () => {
    expect(formatTime(new Date(2026, 0, 2, 12, 3, 41, 200).getTime() / 1000)).toBe('12:03:41.200');
    expect(formatValue(true, 'held')).toBe('gedrückt');
    expect(formatValue(false, 'held')).toBe('losgelassen');
    expect(formatValue(true)).toBe('an');
    expect(formatChange({ ts: 1, node: 'key', port: 'pressed', value: true }, labels)).toBe(
      'Control mc_row1_1 · gedrückt',
    );
  });
});
