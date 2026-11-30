import { describe, expect, it, vi } from 'vitest';

import * as presence from './presence';
import { createPresenceQueue, presenceId, presenceMarks, rosterSessions } from './presence';

const ada = {
  id: 'tab-a',
  name: 'Ada',
  color: '#e4572e',
  graph: 'show',
  touch: { kind: 'node' as const, id: 'go' },
};
const hidden = {
  id: 'tab-b',
  name: 'Bea',
  color: '#17bebb',
  graph: 'show',
  touch: { kind: 'node' as const, id: 'led' },
};
const other = { ...ada, id: 'tab-c', graph: 'other', touch: null };

describe('wiring presence', () => {
  it('creates an id on plain HTTP, where randomUUID is missing', () => {
    sessionStorage.removeItem('ma2pi.presence.id');
    const uuid = crypto.randomUUID;
    Object.defineProperty(crypto, 'randomUUID', { configurable: true, value: undefined });
    try {
      const id = presenceId();
      expect(id).toMatch(/^[0-9a-f]{16}$/);
      expect(id.startsWith('mcp')).toBe(false);
      expect(presenceId()).toBe(id);
    } finally {
      Object.defineProperty(crypto, 'randomUUID', { configurable: true, value: uuid });
      sessionStorage.removeItem('ma2pi.presence.id');
    }
  });

  it('does not keep a display name in this browser', () => {
    localStorage.setItem('ma2pi.presence.name', 'Ada');
    expect('presenceName' in presence).toBe(false);
    expect('setPresenceName' in presence).toBe(false);
    const id = presenceId();
    expect(presenceId()).toBe(id);
  });

  it('lists a graph only when someone else is on it', () => {
    const id = presenceId();
    const self = { id, name: 'User 1', color: '#e4572e', graph: 'show', touch: null };
    const second = { id: 'tab-a', name: 'User 2', color: '#17bebb', graph: 'show', touch: null };
    expect(rosterSessions([self], 'show', id)).toEqual([]);
    expect(rosterSessions([second], 'show', id).map((session) => session.name)).toEqual(['User 2']);
    expect(rosterSessions([self, second, other], 'show', id).map((session) => session.name)).toEqual([
      'User 1',
      'User 2',
    ]);
  });

  it('does not mark the node this tab is touching', () => {
    const marks = presenceMarks([ada, hidden], 'show', ada.id, () => true);
    expect(marks.nodes.go).toBeUndefined();
    expect(marks.nodes.led?.name).toBe('Bea');
  });

  it('sends a graph change in order and keeps going after a failed heartbeat', async () => {
    const sent: string[] = [];
    const post = createPresenceQueue(async (body) => {
      sent.push(body.graph);
      if (body.graph === 'fail') throw new Error('offline');
    });
    const body = (graph: string) => ({ id: 'tab-a', graph, touch: null, written: [] });
    post(body('show'));
    post(body(''));
    post(body('other'));
    post(body('fail'));
    post(body('show'));
    await vi.waitFor(() => expect(sent).toEqual(['show', '', 'other', 'fail', 'show']));
  });

  it('marks a visible node and leaves a filtered node hidden', () => {
    const marks = presenceMarks([ada, hidden, other], 'show', 'self', (node) => node === 'go');
    expect(marks.nodes.go?.name).toBe('Ada');
    expect(marks.nodes.led).toBeUndefined();
  });
});
