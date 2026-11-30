import { describe, expect, it, vi } from 'vitest';

import { ApiError, type ApiClient, type DeviceEntry } from './api';
import { ConfigStore, SaveError } from './configStore.svelte';
import { controlsOf } from './deviceControls';
import { moveNodes } from './graph/model';
import { language, onLanguageChange, setLanguage } from './locale.svelte';
import { notify } from './notify.svelte';
import { StatusStore, type WebSocketLike } from './status';
import { baseConfig, fakeStatus, loadedStore, midicraft } from './testing';

function entry(name: string, detected = true, banks = [1, 2]): DeviceEntry {
  return {
    name,
    backend: 'midi',
    profile: name,
    vendor_id: 1,
    product_id: 1,
    vendor_product: '0001:0001',
    name_contains: null,
    detected: detected ? { path: '/dev/x' } : null,
    layout: null,
    bank_size: 5,
    controls: {
      keys: [],
      notes: [],
      encoders: [],
      midi_encoders: [],
      values: [],
      inventory: [],
      banks: banks.map((number) => ({ number, channel: number, notes: {} })),
      logical: [],
    },
  };
}

function fakeApi(overrides: Record<string, unknown> = {}) {
  return {
    configSnapshot: vi
      .fn()
      .mockResolvedValue({ config: { mapping: { keys: {} } }, generation: 3 }),
    devices: vi.fn().mockResolvedValue([entry('a'), entry('b', false)]),
    updateConfig: vi.fn().mockResolvedValue({
      generation: 4,
      config: { mapping: { keys: { x: { hardkey: 'GOTO' } } } },
    }),
    ...overrides,
  } as unknown as ApiClient;
}

describe('ConfigStore', () => {
  it('loads configuration, generation and only the detected devices', async () => {
    const store = new ConfigStore(fakeApi());
    await store.load();
    expect(store.generation).toBe(3);
    expect(store.visibleDevices.map((d) => d.name)).toEqual(['a']);
    expect(store.selectedDevice).toBe('a');
    expect(store.loaded).toBe(true);
  });

  it('shares a saved change with every consumer without reloading', async () => {
    const api = fakeApi();
    const store = new ConfigStore(api);
    await store.load();
    const other = store; // every tab holds the same instance
    await store.save({ mapping: { keys: { x: { hardkey: 'GOTO' } } } });
    expect(other.config?.mapping.keys.x).toEqual({ hardkey: 'GOTO' });
    expect(other.generation).toBe(4);
    expect(api.configSnapshot).toHaveBeenCalledTimes(1);
    expect(api.updateConfig).toHaveBeenCalledWith(expect.anything(), { generation: 3 });
  });

  it('flags a stale draft as conflict and keeps the configuration', async () => {
    const api = fakeApi({
      updateConfig: vi
        .fn()
        .mockRejectedValue(new ApiError(412, 'stale_config', 'Konfiguration wurde inzwischen geändert')),
    });
    const store = new ConfigStore(api);
    await store.load();
    const before = store.config;
    await expect(store.save({ mapping: {} })).rejects.toMatchObject({ stale: true });
    expect(store.conflict).toBe(true);
    expect(store.config).toBe(before);
    expect(store.saving).toBe(false);
  });

  it('resolves a conflict by reloading, and by discarding the draft', async () => {
    const api = fakeApi({
      updateConfig: vi.fn().mockRejectedValue(new ApiError(412, 'stale_config', 'alt')),
    });
    const store = new ConfigStore(api);
    await store.load();
    await store.save({ mapping: {} }).catch(() => undefined);
    vi.mocked(api.configSnapshot).mockResolvedValue({ config: { mapping: { fresh: true } }, generation: 9 });

    await store.resolveConflict('reload');
    expect(store.conflict).toBe(false);
    expect(store.generation).toBe(9);
    expect(store.discardEpoch).toBe(0);

    await store.save({ mapping: {} }).catch(() => undefined);
    await store.resolveConflict('discard');
    expect(store.discardEpoch).toBe(1);
  });

  it('maps a daemon validation error to the field', async () => {
    const api = fakeApi({
      updateConfig: vi
        .fn()
        .mockRejectedValue(
          new ApiError(422, 'validation_error', 'Executor muss mindestens 1 sein', 'mapping.playbacks.x.executor'),
        ),
    });
    const store = new ConfigStore(api);
    await store.load();
    let caught: unknown;
    try {
      await store.save({ mapping: {} });
    } catch (cause) {
      caught = cause;
    }
    expect(caught).toBeInstanceOf(SaveError);
    expect((caught as SaveError).field).toBe('mapping.playbacks.x.executor');
    expect(store.fieldError).toEqual({
      field: 'mapping.playbacks.x.executor',
      message: 'Executor muss mindestens 1 sein',
    });
    expect(store.conflict).toBe(false);
  });

  it('keeps device and bank across tabs while the device stays detected', async () => {
    const api = fakeApi({
      devices: vi.fn().mockResolvedValue([entry('a'), entry('c')]),
    });
    const store = new ConfigStore(api);
    await store.load();
    store.selectDevice('c');
    store.selectBank(2);
    await store.refreshDevices();
    expect(store.selectedDevice).toBe('c');
    expect(store.bank).toBe(2);
  });

  it('drops the selection when the device disappears', async () => {
    const devices = vi.fn().mockResolvedValue([entry('a'), entry('c')]);
    const store = new ConfigStore(fakeApi({ devices }));
    await store.load();
    store.selectDevice('c');
    devices.mockResolvedValue([entry('a'), entry('c', false)]);
    await store.refreshDevices();
    expect(store.selectedDevice).toBe('a');
  });

  it('falls back to the first bank when the bank does not exist on the new device', async () => {
    const store = new ConfigStore(
      fakeApi({ devices: vi.fn().mockResolvedValue([entry('a', true, [1, 2, 3]), entry('c', true, [1])]) }),
    );
    await store.load();
    store.selectBank(3);
    store.selectDevice('c');
    expect(store.bank).toBe(1);
  });

  it('follows device presence of the status store', async () => {
    let socket: WebSocketLike | null = null;
    const status = new StatusStore({
      factory: () => {
        socket = {
          onopen: null,
          onmessage: null,
          onclose: null,
          onerror: null,
          close: () => undefined,
        };
        return socket;
      },
    });
    status.connect();
    const store = new ConfigStore(fakeApi(), status);
    await store.load();
    expect(store.visibleDevices.map((d) => d.name)).toEqual(['a']);

    socket!.onmessage?.({
      data: JSON.stringify({
        type: 'status',
        data: {
          presence: {
            a: { connected: false, path: null, seen: false },
            b: { connected: true, path: '/dev/y', seen: true },
          },
        },
      }),
    });
    expect(store.visibleDevices.map((d) => d.name)).toEqual(['b']);
    expect(store.selectedDevice).toBe('b');
  });

  it('reloads when another client changed the configuration', async () => {
    let socket: WebSocketLike | null = null;
    const status = new StatusStore({
      factory: () => {
        socket = { onopen: null, onmessage: null, onclose: null, onerror: null, close: () => undefined };
        return socket;
      },
    });
    status.connect();
    const api = fakeApi();
    const store = new ConfigStore(api, status);
    await store.load();
    vi.mocked(api.configSnapshot).mockResolvedValue({ config: { mapping: { other: 1 } }, generation: 5 });

    socket!.onmessage?.({ data: JSON.stringify({ type: 'config', data: { generation: 5 } }) });
    await vi.waitFor(() => expect(store.generation).toBe(5));
    expect(store.config?.mapping.other).toBe(1);
  });

  it('turns a burst of external generations into one reload and one follow-up', async () => {
    const initial = layerGraph();
    const latest = layerGraph({ x: 80, y: 10 });
    let release: (value: { config: unknown; generation: number }) => void = () => undefined;
    const snapshot = vi
      .fn()
      .mockResolvedValueOnce(snapshotOf(initial, 3))
      .mockImplementationOnce(
        () =>
          new Promise((resolve) => {
            release = resolve;
          }),
      )
      .mockResolvedValue(snapshotOf(latest, 15));
    const { store, push } = attachedStore(fakeApi({ configSnapshot: snapshot }));
    await store.load();

    for (let generation = 4; generation <= 15; generation += 1) push('config', { generation });
    expect(snapshot).toHaveBeenCalledTimes(2);

    release(snapshotOf(layerGraph({ x: 4, y: 4 }), 4));
    await vi.waitFor(() => expect(store.generation).toBe(15));
    expect(snapshot).toHaveBeenCalledTimes(3);
    expect(store.wiring.dirty()).toBe(false);
    expect(store.wiring.model('layers')!.nodes.key).toMatchObject({ x: 80, y: 10 });
    expect(notify.open.some((notice) => notice.key === 'wiring-stale')).toBe(false);
    expect(notify.open.some((notice) => notice.title === 'Entwurf veraltet')).toBe(false);
  });

  it('retries a failed fetch before showing Laden fehlgeschlagen, and a later success clears it', async () => {
    const failure = new ApiError(0, 'network_error', 'Failed to fetch');
    const saved = layerGraph({ x: 12, y: 8 });
    const snapshot = vi
      .fn()
      .mockResolvedValueOnce(snapshotOf(layerGraph(), 3))
      .mockRejectedValueOnce(failure)
      .mockRejectedValueOnce(new TypeError('Failed to fetch'))
      .mockRejectedValueOnce(failure)
      .mockResolvedValue(snapshotOf(saved, 8));
    const { store, push } = attachedStore(fakeApi({ configSnapshot: snapshot }));
    await store.load();
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    try {
      push('config', { generation: 7 });
      await vi.advanceTimersByTimeAsync(0);
      expect(snapshot).toHaveBeenCalledTimes(2);
      expect(loadError()).toBeUndefined();

      await vi.advanceTimersByTimeAsync(200);
      expect(snapshot).toHaveBeenCalledTimes(3);
      expect(loadError()).toBeUndefined();

      await vi.advanceTimersByTimeAsync(200);
      expect(snapshot).toHaveBeenCalledTimes(4);
      expect(loadError()?.title).toBe('Laden fehlgeschlagen');

      push('config', { generation: 8 });
      await vi.advanceTimersByTimeAsync(0);
      expect(store.generation).toBe(8);
      expect(store.wiring.model('layers')!.nodes.key).toMatchObject({ x: 12, y: 8 });
      expect(loadError()).toBeUndefined();
    } finally {
      vi.useRealTimers();
    }
  });

  it('reloads a dirty draft and warns that the stored graph changed underneath', async () => {
    const snapshot = vi.fn().mockResolvedValue(snapshotOf(layerGraph(), 3));
    const { store, push } = attachedStore(fakeApi({ configSnapshot: snapshot }));
    await store.load();
    store.wiring.edit('layers', (model) => moveNodes(model, { key: { x: 40, y: 20 } }));
    snapshot.mockResolvedValue(
      snapshotOf(
        {
          title: 'Anders',
          nodes: {
            key: { type: 'input.control', control: 'fix', x: 0, y: 0 },
            extra: { type: 'meta.note', text: 'x', x: 10, y: 10 },
          },
          wires: {},
        },
        6,
      ),
    );

    push('config', { generation: 6 });
    await vi.waitFor(() => expect(store.generation).toBe(6));
    const model = store.wiring.model('layers')!;
    expect(model.title).toBe('Anders');
    expect(model.nodes.key).toMatchObject({ x: 40, y: 20 });
    expect(model.nodes.extra).toBeDefined();
    expect(store.wiring.dirty('layers')).toBe(true);
    expect(notify.open.find((notice) => notice.key === 'wiring-stale')).toMatchObject({
      title: 'Entwurf behalten',
      text: 'Der offene Entwurf wurde behalten. Der gespeicherte Graph wurde darunter geändert.',
    });
  });
});

function layerGraph(at: { x: number; y: number } = { x: 0, y: 0 }) {
  return {
    title: 'Ebenen',
    nodes: { key: { type: 'input.control', control: 'fix', x: at.x, y: at.y } },
    wires: {},
  };
}

function snapshotOf(graph: ReturnType<typeof layerGraph> | Record<string, unknown>, generation: number) {
  return { config: { mapping: { keys: {} }, graphs: { layers: graph } }, generation };
}

function attachedStore(api: ApiClient) {
  const status = fakeStatus();
  return { store: new ConfigStore(api, status.status), push: status.push };
}

function loadError() {
  return notify.open.find((notice) => notice.key === 'config-load');
}

describe('ConfigStore priority', () => {
  const control = (id: string, bank = 1) => controlsOf(midicraft, bank).find((entry) => entry.id === id)!;

  it('lets a layer key beat a playback target of the same control', async () => {
    const { store } = await loadedStore(
      baseConfig({
        playbacks: { mc_click_1: { page: 1, executor: 1, kind: 'button', button: 1 } },
        device_banks: {
          midicraft: { bank_size: 5, '1': { keys: { mc_click_1: { hardkey: 'GO' } } } },
        },
      }),
    );
    const resolved = store.resolve(control('mc_click_1'));
    expect(resolved.conflict).toEqual({ winner: 'layer-key', shadowed: ['playback'] });
    expect(resolved.assignment).toMatchObject({ kind: 'key', hardkey: 'GO' });
  });

  it('lets a playback target beat a global key and a modifier', async () => {
    const { store } = await loadedStore(
      baseConfig({
        playbacks: { mc_click_1: { page: 1, executor: 1, kind: 'button', button: 1 } },
        keys: { mc_click_1: { hardkey: 'GO' } },
        modifiers: { mc_click_1: { hardkey: 'SHIFT' } },
      }),
    );
    const resolved = store.resolve(control('mc_click_1'));
    expect(resolved.conflict).toEqual({ winner: 'playback', shadowed: ['modifier', 'key'] });
  });

  it('lets a modifier beat a layer key', async () => {
    const { store } = await loadedStore(
      baseConfig({
        modifiers: { mc_click_1: { hardkey: 'SHIFT' } },
        device_banks: {
          midicraft: { bank_size: 5, '1': { keys: { mc_click_1: { hardkey: 'GO' } } } },
        },
      }),
    );
    expect(store.resolve(control('mc_click_1')).conflict).toEqual({
      winner: 'modifier',
      shadowed: ['layer-key'],
    });
  });

  it('reports no layer-key conflict for value and encoder controls', async () => {
    const { store } = await loadedStore(
      baseConfig({
        playbacks: {
          mc_fader_1: { page: 1, executor: 1, kind: 'fader' },
          'encoder.1': { page: 1, executor: 2, kind: 'fader' },
        },
        encoders: [{ id: 1, slot: 1 }],
        device_banks: {
          midicraft: {
            bank_size: 5,
            '1': { keys: { mc_fader_1: { hardkey: 'GO' }, 'encoder.1': { hardkey: 'GO' } } },
          },
        },
      }),
    );
    expect(store.resolve(control('mc_fader_1')).conflict).toBeNull();
    expect(store.resolve(control('encoder.1')).conflict).toBeNull();
    expect(store.resolve(control('encoder.1')).assignment).toMatchObject({ kind: 'playback', executor: 2 });
  });

  it('explains the conflict through the marker', async () => {
    const { store } = await loadedStore(
      baseConfig({
        playbacks: { mc_click_1: { page: 1, executor: 1, kind: 'button', button: 1 } },
        keys: { mc_click_1: { hardkey: 'GO' } },
      }),
    );
    expect(store.markerFor(control('mc_click_1')).conflict).toBe(
      'Playback-Ziel hat Vorrang vor der globalen Taste.',
    );
    expect(store.markerFor(control('mc_click_2')).conflict).toBeNull();
  });
});

describe('catalog language', () => {
  it('reloads schema and node catalog in the chosen language and keeps a draft', async () => {
    const field = (label: string) => ({
      path: 'led.enabled',
      group: 'led.output',
      scope: 'global' as const,
      type: 'bool',
      default: true,
      label,
      help: 'help',
    });
    const api = fakeApi({
      configSchema: vi.fn(async () => ({
        version: 1,
        color_names: {},
        fields: [field(language() === 'en' ? 'Enable the ASL LEDs' : 'LEDs am ASL schalten')],
      })),
      graphNodes: vi.fn(async () => ({
        signals: [],
        types: [],
        limits: { id_max_length: 32, standard_id: 'standard', step_factor: 1 },
      })),
    });
    const store = new ConfigStore(api);
    await store.loadSchema();
    await store.loadGraphCatalog();
    store.drafts.set('led', { 'led.enabled': false });
    let pending = Promise.resolve();
    const stop = onLanguageChange(() => {
      pending = store.reloadCatalogs();
    });
    try {
      setLanguage('en');
      await pending;
      expect(store.schema?.fields[0]?.label).toBe('Enable the ASL LEDs');
      expect(store.drafts.changes('led')['led.enabled']).toBe(false);
      expect(api.configSchema).toHaveBeenCalledTimes(2);
      expect(api.graphNodes).toHaveBeenCalledTimes(2);
    } finally {
      stop();
      setLanguage('de');
    }
  });

  it('does not ask for catalogs that have not been loaded', async () => {
    const api = fakeApi({
      configSchema: vi.fn(),
      graphNodes: vi.fn(),
    });
    const store = new ConfigStore(api);
    await store.reloadCatalogs();
    expect(api.configSchema).not.toHaveBeenCalled();
    expect(api.graphNodes).not.toHaveBeenCalled();
  });

  it('drops a catalog response that lost the race and keeps the later one', async () => {
    const field = (label: string) => ({
      path: 'led.enabled',
      group: 'led.output',
      scope: 'global' as const,
      type: 'bool',
      default: true,
      label,
      help: 'help',
    });
    const schema = (label: string) => ({ version: 1, color_names: {}, fields: [field(label)] });
    let releaseStale: (value: unknown) => void = () => {};
    const stale = new Promise((resolve) => {
      releaseStale = resolve;
    });
    let calls = 0;
    const api = fakeApi({
      configSchema: vi.fn(() => {
        calls += 1;
        if (calls === 1) return Promise.resolve(schema('LEDs am ASL schalten'));
        if (calls === 2) return stale;
        return Promise.resolve(schema('Enable the ASL LEDs'));
      }),
      graphNodes: vi.fn(async () => ({
        signals: [],
        types: [],
        limits: { id_max_length: 32, standard_id: 'standard', step_factor: 1 },
      })),
    });
    const store = new ConfigStore(api);
    await store.loadSchema();
    await store.loadGraphCatalog();
    const older = store.reloadCatalogs();
    const newer = store.reloadCatalogs();
    releaseStale(schema('LEDs am ASL schalten'));
    await older;
    await newer;
    expect(store.schema?.fields[0]?.label).toBe('Enable the ASL LEDs');
  });

  it('clears a loaded catalog on 401 without a toast', async () => {
    const api = fakeApi({
      configSchema: vi
        .fn()
        .mockResolvedValueOnce({
          version: 1,
          color_names: {},
          fields: [],
        })
        .mockRejectedValueOnce(new ApiError(401, 'pin_required', 'PIN erforderlich')),
    });
    const store = new ConfigStore(api);
    await store.loadSchema();
    expect(store.schema).not.toBeNull();
    await store.reloadCatalogs();
    expect(store.schema).toBeNull();
    expect(notify.visible).toHaveLength(0);
  });
});
