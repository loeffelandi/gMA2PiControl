import { describe, expect, it, vi } from 'vitest';

import {
  ApiClient,
  ApiError,
  EXPECTED_API_VERSION,
  REQUEST_HEADER,
  VersionMismatchError,
} from './api';
import { setLanguage } from './locale.svelte';

function response(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('ApiClient', () => {
  it('reads status successfully', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      response({ connected: true, session: 7, generation: 2 }),
    );
    const client = new ApiClient({ fetchImpl });

    const status = await client.status();

    expect(status.connected).toBe(true);
    expect(status.session).toBe(7);
    expect(fetchImpl).toHaveBeenCalledWith(
      '/api/status',
      expect.objectContaining({ method: 'GET' }),
    );
  });

  it('surfaces validation errors with field detail', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      response(
        { error: 'validation_error', detail: 'ma2.port: muss zwischen 1 und 65535 liegen' },
        422,
      ),
    );
    const client = new ApiClient({ fetchImpl });

    await expect(client.updateConfig({ ma2: { port: 70000 } })).rejects.toMatchObject({
      status: 422,
      code: 'validation_error',
      detail: 'ma2.port: muss zwischen 1 und 65535 liegen',
    });
  });

  it('sends JSON and the request header for writes', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(response({ ok: true }));
    const client = new ApiClient({ fetchImpl });

    await client.createBackup();

    const [, init] = fetchImpl.mock.calls[0] as [string, RequestInit];
    expect(init.method).toBe('POST');
    expect((init.headers as Record<string, string>)['Content-Type']).toBe(
      'application/json',
    );
    expect((init.headers as Record<string, string>)[REQUEST_HEADER]).toBe('1');
  });

  it('sends the active language as Accept-Language', async () => {
    const fetchImpl = vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) =>
      response({ connected: true, session: 1, generation: 1 }),
    );
    const client = new ApiClient({ fetchImpl });

    await client.status();
    const first = fetchImpl.mock.calls[0][1] as RequestInit;
    expect((first.headers as Record<string, string>)['Accept-Language']).toBe('de');

    setLanguage('en');
    try {
      await client.status();
      const second = fetchImpl.mock.calls[1][1] as RequestInit;
      expect((second.headers as Record<string, string>)['Accept-Language']).toBe('en');
    } finally {
      setLanguage('de');
    }
  });

  it('retriggers MIDI-remote sync', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(response({ enabled: true }));
    const client = new ApiClient({ fetchImpl });

    await client.retriggerMidiSync();

    const [path, init] = fetchImpl.mock.calls[0] as [string, RequestInit];
    expect(path).toBe('/api/midi-remote/sync');
    expect(init.method).toBe('POST');
    expect(init.body).toBe('{}');
  });

  it('reports a version mismatch', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      response({ api: '2', package: '0.2.0', ui: 'x' }),
    );
    const client = new ApiClient({ fetchImpl });

    await expect(client.checkVersion()).rejects.toBeInstanceOf(VersionMismatchError);
  });

  it('accepts the expected API version', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      response({ api: EXPECTED_API_VERSION, package: '0.1.0', ui: 'x' }),
    );
    const client = new ApiClient({ fetchImpl });

    const info = await client.checkVersion();
    expect(info.api).toBe(EXPECTED_API_VERSION);
  });

  it('reads network status and sends network candidates', async () => {
    const status = {
      backend: 'networkmanager',
      available: true,
      can_manage: true,
      interface: { name: 'eth0', type: 'ethernet', state: 'connected', connection: 'Wired' },
      mode: 'static',
      current: {
        address: '192.168.10.50',
        subnet_mask: '255.255.255.0',
        gateway: '192.168.10.1',
        dns: ['192.168.10.1'],
      },
      pending: null,
      last_result: null,
      self_connection: false,
      error: null,
      warnings: [],
    };
    const fetchImpl = vi.fn().mockResolvedValue(response(status));
    const client = new ApiClient({ fetchImpl });

    expect((await client.network()).current.address).toBe('192.168.10.50');
    expect(fetchImpl).toHaveBeenCalledWith(
      '/api/network',
      expect.objectContaining({ method: 'GET' }),
    );

    fetchImpl.mockResolvedValue(response({ valid: true, target_url: null, warnings: [] }));
    const candidate = {
      mode: 'static' as const,
      address: '192.168.10.60',
      subnet_mask: '255.255.255.0',
    };
    await client.validateNetwork(candidate);
    const [path, init] = fetchImpl.mock.calls[1] as [string, RequestInit];
    expect(path).toBe('/api/network/validate');
    expect(init.method).toBe('POST');
    expect(JSON.parse(String(init.body))).toEqual(candidate);
    expect((init.headers as Record<string, string>)[REQUEST_HEADER]).toBe('1');

  });

  it('exposes the field of a network validation error', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      response(
        { error: 'validation_error', field: 'subnet_mask', detail: 'keine gültige Maske' },
        422,
      ),
    );
    const client = new ApiClient({ fetchImpl });
    await expect(
      client.validateNetwork({ mode: 'static', address: '192.168.10.60', subnet_mask: 'x' }),
    ).rejects.toMatchObject({
      status: 422,
      code: 'validation_error',
      field: 'subnet_mask',
      detail: 'keine gültige Maske',
    });
  });

  it('wraps network failures', async () => {
    const fetchImpl = vi.fn().mockRejectedValue(new Error('offline'));
    const client = new ApiClient({ fetchImpl });

    await expect(client.status()).rejects.toBeInstanceOf(ApiError);
  });

  it('invokes onUnauthorized on 401 except for /api/auth/login', async () => {
    const onUnauthorized = vi.fn();
    const fetchImpl = vi.fn().mockResolvedValueOnce(
      response({ error: 'pin_invalid', detail: 'PIN falsch' }, 401),
    );
    const client = new ApiClient({ fetchImpl, onUnauthorized });

    await expect(client.login('0000')).rejects.toMatchObject({
      status: 401,
      code: 'pin_invalid',
    });
    expect(onUnauthorized).not.toHaveBeenCalled();

    fetchImpl.mockResolvedValueOnce(
      response({ error: 'pin_required', detail: 'PIN erforderlich' }, 401),
    );
    await expect(client.status()).rejects.toMatchObject({
      status: 401,
      code: 'pin_required',
    });
    expect(onUnauthorized).toHaveBeenCalledOnce();
  });

  it('parses retry_after on 429 pin_locked responses', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          error: 'pin_locked',
          detail: 'Zu viele Fehlversuche – bitte 15 s warten',
          retry_after: 15,
        }),
        {
          status: 429,
          headers: {
            'Content-Type': 'application/json',
            'Retry-After': '15',
          },
        },
      ),
    );
    const client = new ApiClient({ fetchImpl });

    await expect(client.login('0000')).rejects.toMatchObject({
      status: 429,
      code: 'pin_locked',
      detail: 'Zu viele Fehlversuche – bitte 15 s warten',
      retryAfter: 15,
    });
  });

  it('reads the config schema', async () => {
    const schema = {
      version: 1,
      color_names: { red: 48 },
      fields: [
        {
          path: 'led.note',
          group: 'led.mode',
          scope: 'device',
          type: 'note',
          default: 9,
          label: 'Modus-LED: Note',
          help: 'MIDI-Note der Modus-LED.',
          min: 1,
          max: 127,
        },
      ],
    };
    const fetchImpl = vi.fn().mockResolvedValue(response(schema));
    const client = new ApiClient({ fetchImpl });

    const result = await client.configSchema();

    expect(result.fields[0].path).toBe('led.note');
    expect(result.color_names.red).toBe(48);
    expect(fetchImpl).toHaveBeenCalledWith(
      '/api/config/schema',
      expect.objectContaining({ method: 'GET' }),
    );
  });

  it('reports a failing schema request as ApiError', async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      response({ error: 'pin_required', detail: 'PIN erforderlich' }, 401),
    );
    const onUnauthorized = vi.fn();
    const client = new ApiClient({ fetchImpl, onUnauthorized });

    await expect(client.configSchema()).rejects.toMatchObject({
      status: 401,
      code: 'pin_required',
    });
    expect(onUnauthorized).toHaveBeenCalled();
  });

  it('reports a dropped response body as a network failure of that request', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const broken = response({ generation: 4 });
    vi.spyOn(broken, 'text').mockRejectedValue(new TypeError('Failed to fetch'));
    const client = new ApiClient({ fetchImpl: vi.fn().mockResolvedValue(broken) });

    await expect(client.updateConfig({ graphs: { standard: {} } }, { generation: 3 })).rejects.toMatchObject({
      code: 'network_error',
      detail: 'Failed to fetch',
      request: 'PUT /api/config',
    });
    expect(warn).toHaveBeenCalledWith('[ma2pi] PUT /api/config: Failed to fetch');
    warn.mockRestore();
  });

  it('reports a network failure while loading the schema', async () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {});
    const client = new ApiClient({ fetchImpl: vi.fn().mockRejectedValue(new Error('offline')) });

    await expect(client.configSchema()).rejects.toMatchObject({
      code: 'network_error',
      detail: 'offline',
      request: 'GET /api/config/schema',
    });
    expect(warn).toHaveBeenCalledWith('[ma2pi] GET /api/config/schema: offline');
    warn.mockRestore();
  });

  it('calls the graph endpoints with the graph as query or body', async () => {
    const fetchImpl = vi.fn().mockImplementation(async () => response({ ok: true }));
    const client = new ApiClient({ fetchImpl });

    await client.graphNodes();
    await client.graphStandard();
    await client.graphState();
    await client.graphState('my graph');
    await client.graphWatch('layers');
    await client.resetStandardGraph();

    const calls = fetchImpl.mock.calls as [string, RequestInit][];
    expect(calls.map(([url, init]) => `${init.method} ${url}`)).toEqual([
      'GET /api/graph/nodes',
      'GET /api/graph/standard',
      'GET /api/graph/state',
      'GET /api/graph/state?graph=my%20graph',
      'POST /api/graph/watch',
      'POST /api/graph/standard/reset',
    ]);
    expect(JSON.parse(calls[4][1].body as string)).toEqual({ graph: 'layers' });
    expect(JSON.parse(calls[5][1].body as string)).toEqual({});
    expect((calls[5][1].headers as Record<string, string>)[REQUEST_HEADER]).toBe('1');
  });

  it('reads the settings of the standard graph, and none from an older daemon', async () => {
    const graph = { nodes: {}, wires: {} };
    const settings = { led_fine: ['led.fine_note', 'led.fine_color'] };
    const fetchImpl = vi
      .fn()
      .mockResolvedValueOnce(response({ active: true, graph, notes: [], settings }))
      .mockResolvedValueOnce(response({ active: true, graph, notes: [] }));
    const client = new ApiClient({ fetchImpl });

    expect((await client.graphStandard()).settings).toEqual(settings);
    expect((await client.graphStandard()).settings).toEqual({});
  });
});
