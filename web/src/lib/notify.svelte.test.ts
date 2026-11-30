import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { NotifyStore, SUCCESS_MS, fingerprintOf, nodeJump, notify } from './notify.svelte';

describe('NotifyStore', () => {
  beforeEach(() => {
    vi.useFakeTimers();
    vi.spyOn(console, 'error').mockImplementation(() => {});
    vi.spyOn(console, 'warn').mockImplementation(() => {});
    notify.reset();
  });

  afterEach(() => {
    notify.reset();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('writes an error to the console once, and again when the text changes', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => {});
    notify.error({ key: 'config-load', title: 'Laden fehlgeschlagen', text: 'Failed to fetch' });
    notify.error({ key: 'config-load', title: 'Laden fehlgeschlagen', text: 'Failed to fetch' });
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy).toHaveBeenCalledWith(
      '[ma2pi] Laden fehlgeschlagen (config-load): Failed to fetch',
    );
    notify.error({ key: 'config-load', title: 'Laden fehlgeschlagen', text: 'GET /api/config: Failed to fetch' });
    expect(spy).toHaveBeenCalledTimes(2);
    spy.mockRestore();
  });

  it('dedupes an unchanged keyed message so polls do not stack', () => {
    const first = notify.error({
      key: 'live:g',
      title: 'Live-Werte nicht verfügbar',
      text: 'offline',
    });
    const second = notify.error({
      key: 'live:g',
      title: 'Live-Werte nicht verfügbar',
      text: 'offline',
    });
    expect(second?.id).toBe(first?.id);
    expect(notify.open).toHaveLength(1);
    expect(notify.open[0].count).toBe(1);
  });

  it('updates a keyed toast when the text changes', () => {
    notify.error({ key: 'net', title: 'Netzwerk', text: 'timeout' });
    notify.error({ key: 'net', title: 'Netzwerk', text: 'connection reset' });
    expect(notify.open).toHaveLength(1);
    expect(notify.open[0].text).toBe('connection reset');
    expect(notify.open[0].count).toBe(1);
  });

  it('does not reopen a keyed toast the user already closed, until the text changes', () => {
    const shown = notify.error({ key: 'live:g', title: 'Live-Werte nicht verfügbar', text: 'offline' });
    notify.dismiss(shown!.id);
    expect(notify.open).toHaveLength(0);
    expect(notify.error({ key: 'live:g', title: 'Live-Werte nicht verfügbar', text: 'offline' })).toBeNull();
    expect(notify.open).toHaveLength(0);
    notify.error({ key: 'live:g', title: 'Live-Werte nicht verfügbar', text: 'timeout' });
    expect(notify.open).toHaveLength(1);
    expect(notify.open[0].text).toBe('timeout');
  });

  it('counts unkeyed repeats of the same title and text', () => {
    notify.error({ title: 'Speichern fehlgeschlagen', text: 'Note 65 belegt' });
    notify.error({ title: 'Speichern fehlgeschlagen', text: 'Note 65 belegt' });
    notify.error({ title: 'Speichern fehlgeschlagen', text: 'Note 65 belegt' });
    expect(notify.open).toHaveLength(1);
    expect(notify.open[0].count).toBe(3);
  });

  it('does not auto-dismiss errors', () => {
    notify.error({ title: 'Speichern fehlgeschlagen', text: 'ungültig' });
    vi.advanceTimersByTime(SUCCESS_MS * 4);
    expect(notify.open).toHaveLength(1);
    expect(notify.open[0].open).toBe(true);
  });

  it('auto-dismisses success after five seconds', () => {
    notify.success({ title: 'Gespeichert', text: 'Graph gespeichert.' });
    vi.advanceTimersByTime(SUCCESS_MS - 1);
    expect(notify.open).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(notify.open).toHaveLength(0);
    expect(notify.history).toHaveLength(1);
    expect(notify.history[0].open).toBe(false);
  });

  it('pauses success auto-dismiss while hovered and resumes afterwards', () => {
    const notice = notify.success({ title: 'Gespeichert', text: 'ok' });
    vi.advanceTimersByTime(2000);
    notify.pause(notice!.id);
    vi.advanceTimersByTime(SUCCESS_MS);
    expect(notify.open).toHaveLength(1);
    notify.resume(notice!.id);
    vi.advanceTimersByTime(SUCCESS_MS - 2000 - 1);
    expect(notify.open).toHaveLength(1);
    vi.advanceTimersByTime(1);
    expect(notify.open).toHaveLength(0);
  });

  it('keeps closed messages in the history until cleared', () => {
    for (let i = 0; i < 3; i += 1) {
      notify.error({ title: `Fehler ${i}`, text: `n${i}` });
    }
    for (const notice of notify.open) notify.dismiss(notice.id);
    expect(notify.open).toHaveLength(0);
    expect(notify.history).toHaveLength(3);
    notify.clearHistory();
    expect(notify.history).toHaveLength(0);
  });

  it('caps history at 50 and puts newer messages first', () => {
    const store = new NotifyStore();
    store.reset();
    for (let i = 0; i < 60; i += 1) {
      store.error({ title: 'Fehler', text: `m${i}` });
    }
    expect(store.history).toHaveLength(50);
    expect(store.history[0].text).toBe('m59');
    store.reset();
  });
});

describe('nodeJump', () => {
  it('reads graph and node from a field path', () => {
    expect(nodeJump('graphs.enc_rot.nodes.led65.note')).toEqual({
      graph: 'enc_rot',
      node: 'led65',
    });
    expect(nodeJump('mapping.playbacks.x')).toBeNull();
  });
});

describe('fingerprintOf', () => {
  it('joins title and text', () => {
    expect(fingerprintOf('A', 'B')).toBe('A\nB');
  });
});
