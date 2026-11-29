import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  UI_STATE_KEY,
  loadUiState,
  patchUiState,
  saveUiState,
  wiringModeFallback,
} from './uiState';

describe('uiState', () => {
  afterEach(() => {
    sessionStorage.clear();
    vi.unstubAllGlobals();
  });

  it('writes and reads a round-trip', () => {
    saveUiState({
      wiring: { mode: 'list', node: 'key', showPalette: false },
      devices: { device: 'midicraft', bank: 2, control: 'mc_click_1' },
      settings: { group: 'web' },
    });
    expect(loadUiState()).toEqual({
      wiring: { mode: 'list', node: 'key', showPalette: false },
      devices: { device: 'midicraft', bank: 2, control: 'mc_click_1' },
      settings: { group: 'web' },
    });
    const stored = JSON.parse(sessionStorage.getItem(UI_STATE_KEY) ?? '{}') as { v: number };
    expect(stored.v).toBe(1);
  });

  it('merges a patch without dropping sibling fields', () => {
    saveUiState({
      wiring: { mode: 'canvas', showInspector: true, node: 'key' },
      devices: { device: 'a', bank: 1 },
    });
    expect(patchUiState({ wiring: { mode: 'list' } })).toEqual({
      wiring: { mode: 'list', showInspector: true, node: 'key' },
      devices: { device: 'a', bank: 1 },
    });
  });

  it('discards a foreign version', () => {
    sessionStorage.setItem(UI_STATE_KEY, JSON.stringify({ v: 2, wiring: { mode: 'list' } }));
    expect(loadUiState()).toEqual({});
  });

  it('tolerates garbage JSON, non-objects and unknown fields', () => {
    sessionStorage.setItem(UI_STATE_KEY, '{not json');
    expect(loadUiState()).toEqual({});

    sessionStorage.setItem(UI_STATE_KEY, JSON.stringify(['list']));
    expect(loadUiState()).toEqual({});

    sessionStorage.setItem(
      UI_STATE_KEY,
      JSON.stringify({
        v: 1,
        wiring: { mode: 'grid', deviceFilters: [1, 'midicraft'], node: 12, extra: true },
        devices: { bank: 0, device: 4 },
        settings: { group: false },
        leftover: 1,
      }),
    );
    expect(loadUiState()).toEqual({
      wiring: { deviceFilters: ['midicraft'] },
    });
  });

  it('tolerates a missing or throwing storage', () => {
    const throwing = {
      getItem: () => {
        throw new Error('blocked');
      },
      setItem: () => {
        throw new Error('blocked');
      },
      removeItem: () => undefined,
      clear: () => undefined,
      key: () => null,
      length: 0,
    } satisfies Storage;
    vi.stubGlobal('sessionStorage', throwing);
    expect(loadUiState()).toEqual({});
    expect(() => saveUiState({ wiring: { mode: 'list' } })).not.toThrow();
    expect(() => patchUiState({ settings: { group: 'web' } })).not.toThrow();
  });

  it('uses the stored wiring mode before the screen width', () => {
    saveUiState({ wiring: { mode: 'list' } });
    expect(wiringModeFallback()).toBe('list');
  });
});
