import { describe, expect, it, vi } from 'vitest';

import {
  ApiClient,
  ApiError,
  EXPECTED_API_VERSION,
  REQUEST_HEADER,
  VersionMismatchError,
} from './api';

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

  it('reports a network failure while loading the schema', async () => {
    const client = new ApiClient({ fetchImpl: vi.fn().mockRejectedValue(new Error('offline')) });

    await expect(client.configSchema()).rejects.toMatchObject({ code: 'network_error' });
  });

  it('calls the graph endpoints with the graph as query or body', async () => {
    const fetchImpl = vi.fn().mockImplementation(async () => response({ ok: true }));
    const client = new ApiClient({ fetchImpl });

    await client.graphNodes();
    await client.graphStandard();
    await client.graphState();
    await client.graphState('my graph');
    await client.graphWatch('layers');

    const calls = fetchImpl.mock.calls as [string, RequestInit][];
    expect(calls.map(([url, init]) => `${init.method} ${url}`)).toEqual([
      'GET /api/graph/nodes',
      'GET /api/graph/standard',
      'GET /api/graph/state',
      'GET /api/graph/state?graph=my%20graph',
      'POST /api/graph/watch',
    ]);
    expect(JSON.parse(calls[4][1].body as string)).toEqual({ graph: 'layers' });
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

  const scenariosBody = {
    managed: true,
    active: 'standard',
    generation: 4,
    scenarios: [
      { id: 'standard', title: 'Standard' },
      { id: 'show', title: 'Show' },
    ],
  };

  it('reads and writes scenarios', async () => {
    const fetchImpl = vi.fn().mockImplementation(async () => response(scenariosBody));
    const client = new ApiClient({ fetchImpl });

    expect(await client.scenarios()).toEqual(scenariosBody);
    await client.createScenario({ id: 'show', title: 'Show', copy_from: 'standard' });
    await client.renameScenario('show', 'Abend');
    await client.deleteScenario('show');
    await client.restoreStandardScenario();
    await client.convertScenarios();

    const calls = fetchImpl.mock.calls as [string, RequestInit][];
    expect(calls.map(([url, init]) => `${init.method} ${url}`)).toEqual([
      'GET /api/scenarios',
      'POST /api/scenarios',
      'PATCH /api/scenarios/show',
      'DELETE /api/scenarios/show',
      'POST /api/scenarios/standard/restore',
      'POST /api/scenarios/convert',
    ]);
    expect(JSON.parse(calls[1][1].body as string)).toEqual({
      id: 'show',
      title: 'Show',
      copy_from: 'standard',
    });
    expect((calls[1][1].headers as Record<string, string>)[REQUEST_HEADER]).toBe('1');
    expect(JSON.parse(calls[2][1].body as string)).toEqual({ title: 'Abend' });
  });

  it('rejects an incomplete scenarios payload', async () => {
    const client = new ApiClient({ fetchImpl: vi.fn().mockResolvedValue(response({})) });
    await expect(client.scenarios()).rejects.toMatchObject({ code: 'invalid_response' });
  });
});
