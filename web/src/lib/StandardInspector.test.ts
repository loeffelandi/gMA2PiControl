import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import WiringPage from './WiringPage.svelte';
import { ConfigStore } from './configStore.svelte';
import { OPEN_DEVICES_KEY } from './settings/devicesLink';
import { OPEN_WIRING_KEY } from './settings/wiringLink';
import { baseConfig, fakeDaemon, fakeStatus, midicraft, type FakeDaemon } from './testing';

const SETTINGS = {
  led_mode: ['led.note', 'led.attribute_color', 'led.screen_color', 'led.brightness'],
  led_fine: ['led.fine_note', 'led.fine_color', 'led.fine_idle_brightness', 'led.fine_pressed_brightness'],
  led_nipple: [
    'led.nipple_note',
    'led.nipple_idle_color',
    'led.nipple_idle_brightness',
    'led.nipple_pressed_color',
    'led.nipple_pressed_brightness',
  ],
};

/** The standard graph the way the daemon compiles it from `config` (reduced to what the view needs). */
function compile(config: Record<string, any>, withLed = true) {
  const led = config.led ?? {};
  return {
    active: config.graph?.standard_scenarios !== 'off',
    notes: [],
    graph: {
      nodes: {
        toggle_key1: {
          type: 'input.control',
          control: 'mc_click_1',
          consume: true,
          device: 'midicraft',
          bank: 2,
        },
        mode: { type: 'state.toggle', initial: false },
        ...(withLed
          ? {
              led_mode: { type: 'led.set', device: 'midicraft', note: led.note ?? 9 },
              led_fine: { type: 'led.set', device: 'midicraft', note: led.fine_note ?? 10 },
              led_nipple: { type: 'led.set', device: 'midicraft', note: led.nipple_note ?? 11 },
            }
          : {}),
      },
      wires: { 'mode.toggle': 'toggle_key1.pressed' },
    },
    settings: withLed ? SETTINGS : {},
  };
}

function ledConfig(extra: Record<string, unknown> = {}) {
  return { ...baseConfig(), led: { enabled: true, fine_note: 10 }, graphs: {}, ...extra };
}

async function open(
  config: Record<string, any> = ledConfig(),
  options: { withLed?: boolean; context?: Map<unknown, unknown>; node?: string } = {},
) {
  const status = fakeStatus();
  const daemon: FakeDaemon = fakeDaemon(config, [midicraft]);
  // The daemon computes the graph from the configuration it holds now.
  vi.mocked(daemon.api.graphStandard).mockImplementation(async () =>
    structuredClone(compile(daemon.config(), options.withLed ?? true)) as any,
  );
  const configStore = new ConfigStore(daemon.api, status.status);
  render(WiringPage, {
    props: {
      api: daemon.api,
      configStore,
      status: status.status,
      selected: 'standard',
      onSelect: () => undefined,
      ...(options.node ? { node: options.node } : {}),
    },
    ...(options.context ? { context: options.context } : {}),
  });
  await screen.findByTestId(options.withLed === false ? 'node-toggle_key1' : 'node-led_fine');
  return { daemon, configStore };
}

const node = (id: string) => screen.getByTestId(`node-${id}`);
const field = (path: string) => document.getElementById(`field-${path.replaceAll('.', '-')}`) as HTMLInputElement;

async function select(id: string) {
  await fireEvent.pointerDown(node(id), { button: 0, clientX: 1, clientY: 1 });
  await fireEvent.pointerUp(node(id));
}

describe('standard scenarios: settings in the inspector', () => {
  it('shows the fields of the selected node only, with the stored values', async () => {
    await open();
    await select('led_fine');
    for (const path of SETTINGS.led_fine) expect(field(path), path).toBeTruthy();
    expect(field('led.fine_note').value).toBe('10');
    for (const path of [...SETTINGS.led_mode, ...SETTINGS.led_nipple]) expect(field(path), path).toBeNull();
    // the read-only copy of the node's parameters is replaced by the editable fields
    expect(within(screen.getByTestId('inspector')).queryAllByTestId('field-note')).toHaveLength(0);
    expect(screen.queryByTestId('unsaved-standard')).toBeNull();
  });

  it('saves the Fine-LED note, reloads the graph and the node shows the new value', async () => {
    const { daemon } = await open();
    await select('led_fine');
    const loaded = vi.mocked(daemon.api.graphStandard).mock.calls.length;
    await fireEvent.input(field('led.fine_note'), { target: { value: '21' } });
    expect(screen.getByTestId('unsaved-standard').textContent).toContain('1 ungespeicherte Änderung');
    expect(daemon.patches()).toEqual([]);

    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ led: { fine_note: 21 } }]));
    await waitFor(() => expect(vi.mocked(daemon.api.graphStandard).mock.calls.length).toBeGreaterThan(loaded));
    await waitFor(() => expect(node('led_fine').textContent).toContain('21'));
    expect(screen.queryByTestId('unsaved-standard')).toBeNull();
    expect(field('led.fine_note').value).toBe('21');
  });

  it('keeps the draft when another node is selected, and discards it on request', async () => {
    const { daemon, configStore } = await open();
    await select('led_fine');
    await fireEvent.input(field('led.fine_note'), { target: { value: '22' } });

    await select('led_nipple');
    expect(field('led.fine_note')).toBeNull();
    expect(field('led.nipple_note')).toBeTruthy();
    expect(screen.getByTestId('unsaved-standard').textContent).toContain('1 ungespeicherte');
    await fireEvent.input(field('led.nipple_note'), { target: { value: '23' } });
    expect(screen.getByTestId('unsaved-standard').textContent).toContain('2 ungespeicherte');

    await select('led_fine');
    expect(field('led.fine_note').value).toBe('22');
    expect(configStore.drafts.dirty('standard')).toBe(true);

    await fireEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    expect(configStore.drafts.dirty('standard')).toBe(false);
    expect(field('led.fine_note').value).toBe('10');
    expect(daemon.patches()).toEqual([]);
  });

  it('reads the graph again when the configuration changed elsewhere', async () => {
    const { daemon, configStore } = await open();
    const loaded = vi.mocked(daemon.api.graphStandard).mock.calls.length;
    daemon.externalWrite({ led: { fine_note: 30 } });
    await configStore.reload();
    await waitFor(() => expect(vi.mocked(daemon.api.graphStandard).mock.calls.length).toBeGreaterThan(loaded));
    await waitFor(() => expect(node('led_fine').textContent).toContain('30'));
  });
});

describe('standard scenarios: gates', () => {
  it('offers no editable field while the scenarios are off and links to the replacing graph', async () => {
    const open_ = vi.fn();
    await open(
      ledConfig({
        graph: { standard_scenarios: 'off' },
        graphs: { ersatz: { enabled: true, nodes: {}, wires: {} } },
      }),
      { context: new Map([[OPEN_WIRING_KEY, open_]]) },
    );
    await select('led_fine');
    expect(field('led.fine_note')).toBeNull();
    const hint = screen.getByTestId('standard-replaced');
    expect(hint.textContent).toContain('Durch Graph ersetzt');
    const link = within(hint).getByTestId('wiring-link');
    expect(link.getAttribute('href')).toBe('#/wiring/ersatz');
    await fireEvent.click(link);
    expect(open_).toHaveBeenCalledWith('ersatz');
    // the stored value stays visible, read-only
    expect(within(screen.getByTestId('inspector')).queryByTestId('standard-fields')).toBeNull();
    expect(within(screen.getByTestId('inspector')).getByDisplayValue('10')).toBeTruthy();
  });

  it('says so without a selection while the scenarios are off', async () => {
    await open(ledConfig({ graph: { standard_scenarios: 'off' } }));
    expect(screen.getByTestId('standard-replaced')).toBeTruthy();
  });

  it('points to „LED-Ausgabe“ in the devices tab while the LED output is off', async () => {
    await open({ ...baseConfig(), graphs: {} }, { withLed: false });
    expect(screen.queryByTestId('node-led_fine')).toBeNull();
    const hint = screen.getByTestId('standard-led-off');
    expect(hint.textContent).toContain('LED-Ausgabe');
    expect(hint.textContent).toContain('Geräte-Tab');
    expect(screen.queryByTestId('standard-replaced')).toBeNull();
  });

  it('shows neither hint while the scenarios and the LED output are on', async () => {
    await open();
    expect(screen.queryByTestId('standard-replaced')).toBeNull();
    expect(screen.queryByTestId('standard-led-off')).toBeNull();
  });
});

describe('standard scenarios: nodes without settings', () => {
  it('names the assignment and opens the devices tab on the device and bank of the toggle key', async () => {
    const openDevices = vi.fn();
    await open(ledConfig(), { context: new Map([[OPEN_DEVICES_KEY, openDevices]]) });
    await select('toggle_key1');
    const origin = screen.getByTestId('standard-origin');
    expect(origin.textContent).toContain('Screen-Modus-Taste');
    expect(origin.textContent).toContain('Kommt aus der Belegung von mc_click_1');
    expect(within(screen.getByTestId('inspector')).queryByTestId('standard-fields')).toBeNull();

    await fireEvent.click(within(origin).getByRole('button', { name: 'Im Geräte-Tab öffnen' }));
    expect(openDevices).toHaveBeenCalledWith({ device: 'midicraft', bank: 2, control: 'mc_click_1' });
  });

  it('leaves out the button when the app gives no way into the devices tab', async () => {
    await open();
    await select('toggle_key1');
    expect(screen.getByTestId('standard-origin')).toBeTruthy();
    expect(screen.queryByRole('button', { name: 'Im Geräte-Tab öffnen' })).toBeNull();
  });

  it('does not offer the origin on nodes that are no control input', async () => {
    await open();
    await select('mode');
    expect(screen.queryByTestId('standard-origin')).toBeNull();
  });
});

describe('standard scenarios: text', () => {
  it('says the structure is read-only and the values can be changed', async () => {
    await open();
    expect(screen.getByRole('note').textContent).toContain('Struktur schreibgeschützt, Werte im Inspektor änderbar');
  });

  it('calls the built-in graph Eingebaute Standard-Logik, not Standard-Szenarien', async () => {
    await open();
    expect(document.body.textContent).toContain('Eingebaute Standard-Logik');
    expect(document.body.textContent).not.toContain('Standard-Szenarien');
  });
});

describe('standard scenarios: a link names a node', () => {
  it('selects the node the devices tab pointed at and shows its fields', async () => {
    await open(ledConfig(), { node: 'led_nipple' });
    await waitFor(() => expect(field('led.nipple_note')).toBeTruthy());
    expect(field('led.fine_note')).toBeNull();
  });

  it('selects nothing without a link', async () => {
    await open();
    expect(field('led.nipple_note')).toBeNull();
  });
});
