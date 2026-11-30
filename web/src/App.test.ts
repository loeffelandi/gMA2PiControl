import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

import App from './App.svelte';
import { applyStored, setLanguage } from './lib/locale.svelte';
import { LANGUAGE_KEY } from './lib/locale';
import { catalog } from './lib/graph/fixtures';
import { schema } from './lib/settings/fixtures';
import { midicraft } from './lib/testing';

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

const network = {
  backend: 'networkmanager',
  available: true,
  can_manage: true,
  interface: {
    name: 'eth0',
    type: 'ethernet',
    state: 'connected',
    connection: 'Wired connection 1',
  },
  mode: 'dhcp',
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

class QuietSocket {
  static instances: QuietSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  closed = false;

  constructor() {
    QuietSocket.instances.push(this);
  }

  close(): void {
    this.closed = true;
  }
}

describe('App navigation', () => {
  afterEach(() => {
    QuietSocket.instances = [];
    vi.unstubAllGlobals();
    // The address follows the tab; a test must not leave its tab to the next one.
    window.history.replaceState(null, '', window.location.pathname + window.location.search);
  });

  it('opens the network page from the navigation', async () => {
    const fetchImpl = vi.fn(async (input: string | URL | Request) => {
      const url = String(input);
      if (url.endsWith('/api/auth/status')) {
        return json({ pin_enabled: false, authenticated: true });
      }
      if (url.endsWith('/api/version')) {
        return json({ api: '1', package: '0.1.0', ui: 'x' });
      }
      if (url.endsWith('/api/network')) {
        return json(network);
      }
      if (url.endsWith('/api/status')) {
        return json({ connected: false });
      }
      if (url.endsWith('/api/devices')) {
        return json({ devices: [] });
      }
      return json({});
    });
    vi.stubGlobal('fetch', fetchImpl);
    vi.stubGlobal('WebSocket', QuietSocket);

    render(App);

    await waitFor(() => {
      expect(screen.getByText('Netzwerk')).toBeTruthy();
    });
    await fireEvent.click(screen.getByText('Netzwerk'));

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Netzwerk' })).toBeTruthy();
      expect(screen.getByText('192.168.10.50')).toBeTruthy();
    });
  });

  function stubDaemon(): void {
    const fetchImpl = vi.fn(async (input: string | URL | Request) => {
      const url = String(input);
      if (url.endsWith('/api/auth/status')) return json({ pin_enabled: false, authenticated: true });
      if (url.endsWith('/api/version')) return json({ api: '1', package: '0.1.0', ui: 'x' });
      if (url.endsWith('/api/config/schema')) return json(schema);
      if (url.endsWith('/api/config')) return json({ mapping: { keys: {} }, profiles: {} });
      if (url.endsWith('/api/devices')) return json({ devices: [] });
      if (url.endsWith('/api/status')) return json({ connected: false });
      if (url.endsWith('/api/network')) return json(network);
      if (url.endsWith('/api/backups')) return json({ backups: [] });
      return json({});
    });
    vi.stubGlobal('fetch', fetchImpl);
    vi.stubGlobal('WebSocket', QuietSocket);
  }

  it('has no mapping tab in the navigation', async () => {
    stubDaemon();
    render(App);
    await screen.findByRole('button', { name: /^Geräte( |$)/ });
    expect(screen.queryByRole('button', { name: /Mapping/ })).toBeNull();
    expect(screen.getByRole('button', { name: /Verdrahtung/ })).toBeTruthy();
  });

  it('keeps the tab across a reload: the address names it', async () => {
    stubDaemon();
    window.location.hash = '#/advanced';
    try {
      render(App);
      await screen.findByRole('button', { name: /Einstellungen/ });
      expect(screen.getByRole('button', { name: /Einstellungen/ }).classList.contains('active')).toBe(true);
      await fireEvent.click(screen.getByRole('button', { name: /Backups/ }));
      expect(window.location.hash).toBe('#/backups');
      await fireEvent.click(screen.getByRole('button', { name: /Status/ }));
      expect(window.location.hash).toBe('#/status');
    } finally {
      window.location.hash = '';
    }
  });

  it('opens the devices tab for the retired address #/mapping', async () => {
    stubDaemon();
    window.location.hash = '#/mapping';
    try {
      render(App);
      expect(await screen.findByText('Keine Geräte konfiguriert.')).toBeTruthy();
      expect(screen.getByRole('button', { name: /^Geräte( |$)/ }).classList.contains('active')).toBe(true);
      expect(window.location.hash).toBe('#/devices');
    } finally {
      window.location.hash = '';
    }
  });

  it('marks the tab that still holds unsaved settings', async () => {
    const asl = {
      ...midicraft,
      name: 'asl',
      led: { protocol: 'asl-mk2', palette: [], notes: null, levels: 'percent', output: true },
    };
    const fetchImpl = vi.fn(async (input: string | URL | Request) => {
      const url = String(input);
      if (url.endsWith('/api/auth/status')) return json({ pin_enabled: false, authenticated: true });
      if (url.endsWith('/api/version')) return json({ api: '1', package: '0.1.0', ui: 'x' });
      if (url.endsWith('/api/config/schema')) return json(schema);
      if (url.endsWith('/api/config')) return json({ mapping: { keys: {} }, profiles: {} });
      if (url.endsWith('/api/devices')) return json({ devices: [asl] });
      return json({ connected: false });
    });
    vi.stubGlobal('fetch', fetchImpl);
    vi.stubGlobal('WebSocket', QuietSocket);

    render(App);
    await screen.findByRole('button', { name: /^Geräte( |$)/ });
    await fireEvent.click(screen.getByRole('button', { name: /^Geräte( |$)/ }));
    // "Einstellungen" is also a tab: the device's button sits in the head of the surface.
    const head = (await screen.findByRole('heading', { name: 'asl' })).closest('header') as HTMLElement;
    await fireEvent.click(within(head).getByRole('button', { name: 'Einstellungen' }));
    await screen.findByTestId('field-led.enabled');
    await fireEvent.click(document.getElementById('field-led-enabled') as HTMLInputElement);

    await fireEvent.click(screen.getByText('Netzwerk'));
    const devices = screen.getByRole('button', { name: /^Geräte( |$)/ });
    expect(devices.querySelector('.unsaved')).not.toBeNull();
    expect(screen.getByRole('button', { name: /Netzwerk/ }).querySelector('.unsaved')).toBeNull();

    // Back on the tab the settings are open again with the unsaved change.
    await fireEvent.click(devices);
    expect(await screen.findByTestId('unsaved-devices')).toBeTruthy();
    await fireEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    await waitFor(() =>
      expect(screen.getByRole('button', { name: /^Geräte( |$)/ }).querySelector('.unsaved')).toBeNull(),
    );
  });

  describe('standard graph in the wiring tab', () => {
    const standard = {
      active: true,
      notes: [],
      graph: {
        nodes: {
          toggle_key1: { type: 'input.control', control: 'mc_click_1', device: 'midicraft', bank: 2 },
          led_fine: { type: 'led.set', device: 'midicraft', note: 10 },
        },
        wires: {},
      },
      settings: { led_fine: ['led.fine_note', 'led.fine_color'] },
    };

    function stubDaemon(): void {
      const other = { ...midicraft, name: 'aaa_first' };
      const fetchImpl = vi.fn(async (input: string | URL | Request) => {
        const url = String(input);
        if (url.endsWith('/api/auth/status')) return json({ pin_enabled: false, authenticated: true });
        if (url.endsWith('/api/version')) return json({ api: '1', package: '0.1.0', ui: 'x' });
        if (url.endsWith('/api/config/schema')) return json(schema);
        if (url.endsWith('/api/graph/nodes')) return json(catalog);
        if (url.endsWith('/api/graph/standard')) return json(standard);
        if (url.endsWith('/api/config')) {
          return json({ mapping: { keys: {} }, profiles: {}, led: { enabled: true }, graphs: {} });
        }
        if (url.endsWith('/api/devices')) return json({ devices: [other, midicraft] });
        return json({ connected: false });
      });
      vi.stubGlobal('fetch', fetchImpl);
      vi.stubGlobal('WebSocket', QuietSocket);
    }

    async function openStandardNode(id: string): Promise<void> {
      render(App);
      await waitFor(() => expect(screen.getByText('Verdrahtung')).toBeTruthy());
      await fireEvent.click(screen.getByRole('button', { name: /Verdrahtung/ }));
      const node = await screen.findByTestId(`node-${id}`);
      await fireEvent.pointerDown(node, { button: 0, clientX: 1, clientY: 1 });
      await fireEvent.pointerUp(node);
    }

    it('marks the wiring tab while the inspector holds unsaved values', async () => {
      stubDaemon();
      await openStandardNode('led_fine');
      const tab = () => screen.getByRole('button', { name: /Verdrahtung/ });
      expect(tab().querySelector('.unsaved')).toBeNull();

      await screen.findByTestId('field-led.fine_note');
      await fireEvent.input(document.getElementById('field-led-fine_note')!, { target: { value: '21' } });
      await fireEvent.click(screen.getByText('Netzwerk'));
      expect(tab().querySelector('.unsaved')).not.toBeNull();
      expect(screen.getByRole('button', { name: /Netzwerk/ }).querySelector('.unsaved')).toBeNull();

      await fireEvent.click(tab());
      await fireEvent.click(
        within(await screen.findByTestId('unsaved-standard')).getByRole('button', { name: 'Verwerfen' }),
      );
      await waitFor(() => expect(tab().querySelector('.unsaved')).toBeNull());
    });

    it('opens the devices tab on the device and bank of a toggle key', async () => {
      stubDaemon();
      await openStandardNode('toggle_key1');
      await fireEvent.click(await screen.findByRole('button', { name: 'Im Geräte-Tab öffnen' }));
      expect(await screen.findByRole('heading', { name: 'midicraft' })).toBeTruthy();
      expect((screen.getByLabelText('Bank') as HTMLSelectElement).value).toBe('2');
      // ... with the control of the link selected, so the panel shows its assignment.
      const panel = await screen.findByTestId('control-panel');
      expect(panel.querySelector('h3')?.textContent?.trim()).toBe('mc_click_1 · Bank 2');
    });
  });

  it('renders a retry card when initial authStatus fails and recovers on retry', async () => {
    let online = false;
    const fetchImpl = vi.fn(async (input: string | URL | Request) => {
      const url = String(input);
      if (url.endsWith('/api/auth/status')) {
        if (!online) throw new Error('Dienst nicht erreichbar');
        return json({ pin_enabled: false, pin_set: false, authenticated: true });
      }
      if (url.endsWith('/api/version')) {
        return json({ api: '1', package: '0.1.0', ui: 'x' });
      }
      if (url.endsWith('/api/devices')) {
        return json({ devices: [] });
      }
      return json({});
    });
    vi.stubGlobal('fetch', fetchImpl);
    vi.stubGlobal('WebSocket', QuietSocket);

    render(App);

    await waitFor(() => {
      expect(screen.getByText('Verbindung zum Dienst fehlgeschlagen')).toBeTruthy();
    });
    expect(screen.getByRole('button', { name: 'Sprache' })).toBeTruthy();
    expect(screen.queryByText('Netzwerk')).toBeNull();

    online = true;
    await fireEvent.click(screen.getByText('Erneut versuchen'));

    await waitFor(() => {
      expect(screen.getByText('Netzwerk')).toBeTruthy();
    });
  });

  it('transitions back to PinGate and disconnects WS when an API call returns 401', async () => {
    let sessionValid = true;
    const fetchImpl = vi.fn(async (input: string | URL | Request) => {
      const url = String(input);
      if (url.endsWith('/api/auth/status')) {
        return json({
          pin_enabled: true,
          pin_set: true,
          authenticated: sessionValid,
        });
      }
      if (url.endsWith('/api/version')) {
        return json({ api: '1', package: '0.1.0', ui: 'x' });
      }
      if (url.endsWith('/api/devices')) {
        return json({ devices: [] });
      }
      if (url.endsWith('/api/backups')) {
        return json({ error: 'pin_required', detail: 'PIN erforderlich' }, 401);
      }
      return json({});
    });
    vi.stubGlobal('fetch', fetchImpl);
    vi.stubGlobal('WebSocket', QuietSocket);

    render(App);

    await waitFor(() => {
      expect(screen.getByText('Backups')).toBeTruthy();
    });
    const socket = QuietSocket.instances.at(-1)!;
    expect(socket.closed).toBe(false);

    sessionValid = false;
    await fireEvent.click(screen.getByText('Backups'));

    await waitFor(() => {
      expect(
        screen.getByText('Bitte PIN eingeben, um die Oberfläche zu entsperren.'),
      ).toBeTruthy();
    });
    expect(socket.closed).toBe(true);
  });

  it('handles offline logout cleanly without unhandled rejections', async () => {
    let offline = false;
    const fetchImpl = vi.fn(async (input: string | URL | Request) => {
      const url = String(input);
      if (offline) throw new Error('offline');
      if (url.endsWith('/api/auth/status')) {
        return json({ pin_enabled: true, pin_set: true, authenticated: true });
      }
      if (url.endsWith('/api/version')) {
        return json({ api: '1', package: '0.1.0', ui: 'x' });
      }
      if (url.endsWith('/api/devices')) {
        return json({ devices: [] });
      }
      return json({});
    });
    vi.stubGlobal('fetch', fetchImpl);
    vi.stubGlobal('WebSocket', QuietSocket);

    render(App);

    await waitFor(() => {
      expect(screen.getByText('Abmelden')).toBeTruthy();
    });

    offline = true;
    await fireEvent.click(screen.getByText('Abmelden'));

    await waitFor(() => {
      expect(
        screen.getByText('Bitte PIN eingeben, um die Oberfläche zu entsperren.'),
      ).toBeTruthy();
    });
  });

  describe('tab address', () => {
    const tabs: { hash: string; name: RegExp }[] = [
      { hash: '#/status', name: /^Status/ },
      { hash: '#/ma2', name: /^MA2/ },
      { hash: '#/osc', name: /^OSC/ },
      { hash: '#/network', name: /^Netzwerk/ },
      { hash: '#/devices', name: /^Geräte( |$)/ },
      { hash: '#/wiring', name: /^Verdrahtung/ },
      { hash: '#/advanced', name: /^Einstellungen/ },
      { hash: '#/backups', name: /^Backups/ },
    ];

    function stubPages(): void {
      stubDaemon();
    }

    it.each(tabs)('opens $hash from the address', async ({ hash, name }) => {
      stubPages();
      window.location.hash = hash;
      render(App);
      const tab = await screen.findByRole('button', { name });
      expect(tab.classList.contains('active')).toBe(true);
    });

    it('opens an empty address on the status tab', async () => {
      stubPages();
      window.location.hash = '';
      render(App);
      const tab = await screen.findByRole('button', { name: /^Status/ });
      expect(tab.classList.contains('active')).toBe(true);
    });

    it('falls back to status for an unknown address', async () => {
      stubPages();
      window.location.hash = '#/nope';
      render(App);
      const tab = await screen.findByRole('button', { name: /^Status/ });
      expect(tab.classList.contains('active')).toBe(true);
      expect(window.location.hash).toBe('#/status');
    });

    it('writes the address when a tab is chosen', async () => {
      stubPages();
      render(App);
      await screen.findByRole('button', { name: /^Netzwerk/ });
      await fireEvent.click(screen.getByRole('button', { name: /^Netzwerk/ }));
      expect(window.location.hash).toBe('#/network');
      expect(screen.getByRole('button', { name: /^Netzwerk/ }).classList.contains('active')).toBe(true);
      await fireEvent.click(screen.getByRole('button', { name: /^MA2/ }));
      expect(window.location.hash).toBe('#/ma2');
    });

    it('goes back to the previous tab with the browser back button', async () => {
      stubPages();
      render(App);
      await screen.findByRole('button', { name: /^Netzwerk/ });
      await fireEvent.click(screen.getByRole('button', { name: /^Netzwerk/ }));
      await fireEvent.click(screen.getByRole('button', { name: /^MA2/ }));
      expect(window.location.hash).toBe('#/ma2');
      window.history.back();
      await waitFor(() => {
        expect(window.location.hash).toBe('#/network');
        expect(screen.getByRole('button', { name: /^Netzwerk/ }).classList.contains('active')).toBe(
          true,
        );
      });
    });

    it('opens the remembered tab after PIN unlock', async () => {
      const fetchImpl = vi.fn(async (input: string | URL | Request) => {
        const url = String(input);
        if (url.endsWith('/api/auth/status')) {
          return json({ pin_enabled: true, pin_set: true, authenticated: false });
        }
        if (url.endsWith('/api/auth/login')) return json({ ok: true });
        if (url.endsWith('/api/version')) return json({ api: '1', package: '0.1.0', ui: 'x' });
        if (url.endsWith('/api/config')) return json({ mapping: { keys: {} }, profiles: {} });
        if (url.endsWith('/api/devices')) return json({ devices: [] });
        return json({});
      });
      vi.stubGlobal('fetch', fetchImpl);
      vi.stubGlobal('WebSocket', QuietSocket);
      window.location.hash = '#/ma2';
      render(App);
      expect(
        await screen.findByText('Bitte PIN eingeben, um die Oberfläche zu entsperren.'),
      ).toBeTruthy();
      await fireEvent.input(screen.getByLabelText('PIN'), { target: { value: '1234' } });
      await fireEvent.click(screen.getByText('Entsperren'));
      await waitFor(() => {
        expect(screen.getByRole('button', { name: /^MA2/ }).classList.contains('active')).toBe(true);
      });
      expect(window.location.hash).toBe('#/ma2');
    });

    it('shows the English navigation when English is selected', async () => {
      const fetchImpl = vi.fn(async (input: string | URL | Request) => {
        const url = String(input);
        if (url.endsWith('/api/auth/status')) {
          return json({ pin_enabled: true, pin_set: true, authenticated: true });
        }
        if (url.endsWith('/api/version')) return json({ api: '1', package: '0.1.0', ui: 'x' });
        if (url.endsWith('/api/devices')) return json({ devices: [] });
        return json({});
      });
      vi.stubGlobal('fetch', fetchImpl);
      vi.stubGlobal('WebSocket', QuietSocket);
      setLanguage('en');
      render(App);
      await waitFor(() => {
        expect(screen.getByRole('button', { name: 'Network' })).toBeTruthy();
      });
      expect(screen.getByRole('button', { name: 'Devices' })).toBeTruthy();
      expect(screen.getByRole('button', { name: 'Wiring' })).toBeTruthy();
      expect(screen.getByRole('button', { name: 'Settings' })).toBeTruthy();
      expect(screen.getByRole('button', { name: 'Sign out' })).toBeTruthy();
      expect(document.documentElement.lang).toBe('en');
      setLanguage('de');
    });

    it('follows an English browser when nothing is stored', async () => {
      const fetchImpl = vi.fn(async (input: string | URL | Request) => {
        const url = String(input);
        if (url.endsWith('/api/auth/status')) {
          return json({ pin_enabled: false, pin_set: false, authenticated: false });
        }
        if (url.endsWith('/api/version')) return json({ api: '1', package: '0.1.0', ui: 'x' });
        if (url.endsWith('/api/devices')) return json({ devices: [] });
        return json({});
      });
      vi.stubGlobal('fetch', fetchImpl);
      vi.stubGlobal('WebSocket', QuietSocket);
      localStorage.removeItem(LANGUAGE_KEY);
      applyStored();
      render(App);
      await waitFor(() => {
        expect(screen.getByRole('button', { name: 'Network' })).toBeTruthy();
      });
      expect(document.documentElement.lang).toBe('en');
      setLanguage('de');
    });
  });
});
