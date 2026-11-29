import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import type { ApiClient } from '../api';
import { StatusStore, type WebSocketLike } from '../status';
import { fakeStatus } from '../testing';
import { GraphLive } from './live.svelte';

const state = {
  signals: {},
  graphs: {
    g: {
      active: true,
      fault: null,
      nodes: {
        key: { out: { held: false, pressed: false }, state: {} },
        toggle: { out: { out: true }, state: { on: true } },
      },
    },
  },
};

function setup(overrides: Record<string, unknown> = {}) {
  const api = {
    graphWatch: vi.fn().mockResolvedValue({ graph: 'g', expires_in: 10 }),
    graphState: vi.fn().mockResolvedValue(state),
    ...overrides,
  } as unknown as ApiClient;
  const { status, push } = fakeStatus();
  const live = new GraphLive(api, status);
  return { api: api as unknown as Record<string, ReturnType<typeof vi.fn>>, live, status, push };
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe('GraphLive', () => {
  it('takes the lease, then reads the state as the first picture', async () => {
    const { api, live } = setup();
    await live.start('g');
    expect(api.graphWatch).toHaveBeenCalledWith('g');
    expect(api.graphState).toHaveBeenCalledWith('g');
    expect(api.graphWatch.mock.invocationCallOrder[0]).toBeLessThan(api.graphState.mock.invocationCallOrder[0]);
    expect(live.values).toEqual({ 'key.held': false, 'key.pressed': false, 'toggle.out': true });
    expect(live.states.toggle).toEqual({ on: true });
    live.stop();
  });

  it('renews the lease every five seconds until stopped', async () => {
    const { api, live } = setup();
    await live.start('g');
    api.graphWatch.mockClear();
    await vi.advanceTimersByTimeAsync(10_000);
    expect(api.graphWatch).toHaveBeenCalledTimes(2);
    live.stop();
    await vi.advanceTimersByTimeAsync(20_000);
    expect(api.graphWatch).toHaveBeenCalledTimes(2);
    expect(live.running).toBe(false);
    expect(live.values).toEqual({});
  });

  it('applies changed outputs and counts pulses and steps', async () => {
    const { live, push } = setup();
    await live.start('g');
    push('graph_signals', { graph: 'g', nodes: { key: { held: true } }, signals: {}, events: { key: { pressed: true } } });
    push('graph_signals', { graph: 'g', nodes: {}, signals: {}, events: { key: { pressed: true }, enc: { delta: -2 } } });
    expect(live.values['key.held']).toBe(true);
    expect(live.flashes['key.pressed']).toEqual({ count: 2, value: true });
    expect(live.flashes['enc.delta']).toEqual({ count: 1, value: -2 });
    expect(live.changed['key.held']?.count).toBe(1);
    expect(live.changed['enc.delta']?.count).toBe(1);
    expect(live.activity.key.count).toBe(2);
    expect(live.activity.enc.count).toBe(1);
    live.stop();
  });

  it('records a log from events, newest first, and pause leaves the canvas live', async () => {
    const { live, push } = setup();
    await live.start('g');
    push('graph_signals', {
      graph: 'g',
      nodes: { key: { held: true } },
      signals: {},
      events: { key: { pressed: true } },
      ts: 10,
    });
    expect(live.log).toHaveLength(1);
    expect(live.log[0].changes[0]).toMatchObject({ node: 'key', port: 'pressed', value: true });
    live.pause();
    push('graph_signals', { graph: 'g', nodes: { toggle: { out: false } }, signals: {} });
    expect(live.log).toHaveLength(1);
    expect(live.values['toggle.out']).toBe(false);
    live.resume();
    push('graph_signals', {
      graph: 'g',
      nodes: {},
      signals: {},
      changes: [{ ts: 11, node: 'key', port: 'released', value: true }],
    });
    expect(live.log).toHaveLength(2);
    expect(live.log[0].changes[0].port).toBe('released');
    live.clearLog();
    expect(live.log).toEqual([]);
    live.stop();
  });

  it('ignores the events of other graphs', async () => {
    const { live, push } = setup();
    await live.start('g');
    push('graph_signals', { graph: 'other', nodes: { key: { held: true } }, signals: {} });
    expect(live.values['key.held']).toBe(false);
    live.stop();
  });

  it('marks the values stale when the stream drops and reads a fresh picture when it is back', async () => {
    const sockets: WebSocketLike[] = [];
    const status = new StatusStore({
      factory: () => {
        const socket = { onopen: null, onmessage: null, onclose: null, onerror: null, close: () => undefined };
        sockets.push(socket);
        return socket;
      },
    });
    const api = {
      graphWatch: vi.fn().mockResolvedValue({}),
      graphState: vi.fn().mockResolvedValue(state),
    } as unknown as ApiClient;
    status.connect();
    sockets[0].onopen?.();
    const live = new GraphLive(api, status);
    await live.start('g');
    expect(live.stale).toBe(false);

    sockets[0].onclose?.();
    expect(live.stale).toBe(true);
    expect(api.graphState).toHaveBeenCalledTimes(1);

    await vi.advanceTimersByTimeAsync(30_000);
    sockets.at(-1)!.onopen?.();
    await vi.advanceTimersByTimeAsync(0);
    expect(api.graphState).toHaveBeenCalledTimes(2);
    expect(live.stale).toBe(false);
    live.stop();
  });

  it('marks the values stale when a renewal fails and clears it with the next one', async () => {
    const { api, live } = setup();
    await live.start('g');
    api.graphWatch.mockRejectedValueOnce(new Error('offline'));
    await vi.advanceTimersByTimeAsync(5000);
    expect(live.stale).toBe(true);
    expect(live.error).toBe('offline');
    await vi.advanceTimersByTimeAsync(5000);
    expect(live.error).toBeNull();
    live.stop();
  });

  it('shows an error and stale values when the state cannot be read', async () => {
    const { live } = setup({ graphState: vi.fn().mockRejectedValue(new Error('kaputt')) });
    await live.start('g');
    expect(live.stale).toBe(true);
    expect(live.error).toBe('kaputt');
    live.stop();
  });

  it('a late answer of a stopped session does not leak into the next', async () => {
    let release: (value: unknown) => void = () => undefined;
    const slow = vi.fn().mockReturnValueOnce(new Promise((resolve) => (release = resolve)));
    const { live } = setup({ graphState: slow });
    const first = live.start('g');
    await vi.advanceTimersByTimeAsync(0);
    live.stop();
    release(state);
    await first;
    expect(live.values).toEqual({});
  });
});
