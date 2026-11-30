import { describe, expect, it, vi } from 'vitest';

import {
  createPresenceQueue,
  foreignSessions,
  presenceId,
  presenceMarks,
  presenceName,
  setPresenceName,
} from './presence';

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

  it('keeps a name and shows only other sessions of this graph', () => {
    setPresenceName('Ada');
    expect(presenceName()).toBe('Ada');
    const id = presenceId();
    expect(presenceId()).toBe(id);
    expect(foreignSessions([ada, { ...ada, id }, other], 'show', id).map((session) => session.id)).toEqual([
      'tab-a',
    ]);
  });

  it('sends a graph change in order and keeps going after a failed heartbeat', async () => {
    const sent: string[] = [];
    const post = createPresenceQueue(async (body) => {
      sent.push(body.graph);
      if (body.graph === 'fail') throw new Error('offline');
    });
    const body = (graph: string) => ({ id: 'tab-a', name: 'Ada', graph, touch: null, written: [] });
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
