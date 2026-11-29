import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

import WiringPage from './WiringPage.svelte';
import { ConfigStore } from './configStore.svelte';
import { baseConfig, fakeDaemon, fakeStatus, midicraft } from './testing';

const live = {
  title: 'Live',
  nodes: {
    key: { type: 'input.control', control: 'mc_click_1', x: 0, y: 0 },
    toggle: { type: 'state.toggle', x: 300, y: 0 },
    scale: { type: 'route.scale', x: 300, y: 160 },
    log: { type: 'debug.log', label: 'x', x: 600, y: 0 },
    enc: { type: 'input.control', control: 'encoder.1', x: 0, y: 160 },
  },
  wires: { 'toggle.toggle': 'key.pressed', 'log.in': 'toggle.out', 'scale.in': 'enc.delta' },
};

async function mount(
  options: {
    graph?: Record<string, unknown>;
    selected?: string | null;
    extra?: Record<string, unknown>;
    /** Node types the daemon does not offer (an older daemon). */
    without?: string[];
    onSelect?: (id: string | null) => void;
  } = {},
) {
  const status = fakeStatus();
  const daemon = fakeDaemon(
    { ...baseConfig(), graphs: { w: options.graph ?? live }, ...(options.extra ?? {}) },
    [midicraft],
  );
  if (options.without) {
    const lacking = options.without;
    const mocked = vi.mocked(daemon.api.graphNodes);
    const full = mocked.getMockImplementation()!;
    mocked.mockImplementation(async () => {
      const catalog = await full();
      return { ...catalog, types: catalog.types.filter((type) => !lacking.includes(type.id)) };
    });
  }
  const configStore = new ConfigStore(daemon.api, status.status);
  const selected: (string | null)[] = [];
  const view = render(WiringPage, {
    props: {
      api: daemon.api,
      configStore,
      status: status.status,
      selected: options.selected === undefined ? 'w' : options.selected,
      onSelect: options.onSelect ?? ((id: string | null) => selected.push(id)),
    },
  });
  await waitFor(() => expect(configStore.graphCatalog).not.toBeNull());
  return { daemon, configStore, selected, view, ...status };
}

const node = (id: string) => screen.getByTestId(`node-${id}`);
const port = (ref: string) => screen.getByTestId(`port-${ref}`);

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('live view', () => {
  it('marks a wire and a marker on, shows numbers, and flashes a pulse once per event', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: { w: live } }, [midicraft]);
    daemon.setGraphState({
      signals: {},
      graphs: {
        w: {
          active: true,
          fault: null,
          nodes: {
            key: { out: { held: true, value: 3.5 }, state: {} },
            toggle: { out: { out: true }, state: { on: true } },
          },
        },
      },
    });
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'w', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    // a socket that never opened: values stay visible but must not look active
    await waitFor(() => expect(port('key.value').textContent).toContain('3.5'));
    expect(screen.getByTestId('live-state').textContent).toContain('veraltet');
    expect(screen.getByTestId('wire-log.in').classList.contains('stale')).toBe(true);
    expect(screen.getByTestId('wire-log.in').classList.contains('on')).toBe(false);
    expect(port('key.held').querySelector('[data-shape="circle"]')!.getAttribute('fill')).toBe('var(--surface-inset)');
    expect(port('key.pressed').querySelector('.pulse')).toBeNull();

    status.open();
    await waitFor(() => expect(screen.getByTestId('live-state').textContent).toContain('aktiv'));
    await waitFor(() => expect(screen.getByTestId('wire-log.in').classList.contains('on')).toBe(true));
    expect(port('key.held').querySelector('[data-shape="circle"]')!.getAttribute('fill')).toBe('#6cbb89');

    status.push('graph_signals', { graph: 'w', nodes: {}, signals: {}, events: { key: { pressed: true } } });
    await waitFor(() => expect(port('key.pressed').querySelector('.pulse')).not.toBeNull());
    const flash = screen.getByTestId('wire-toggle.toggle').querySelector('.flash');
    expect(flash).not.toBeNull();
    expect(flash!.getAttribute('data-flash-count')).toBe('1');

    status.push('graph_signals', { graph: 'w', nodes: {}, signals: {}, events: { key: { pressed: true } } });
    await waitFor(() =>
      expect(screen.getByTestId('wire-toggle.toggle').querySelector('.flash')!.getAttribute('data-flash-count')).toBe(
        '2',
      ),
    );

    status.push('graph_signals', { graph: 'w', nodes: { toggle: { out: false } }, signals: {} });
    await waitFor(() => expect(screen.getByTestId('wire-log.in').classList.contains('on')).toBe(false));
  });

  it('shows the live note only for the stored graph and says so while a draft exists', async () => {
    const { configStore } = await mount();
    await screen.findByTestId('live-state');
    configStore.wiring.edit('w', (model) => ({ ...model, title: 'Neu' }));
    await waitFor(() => expect(screen.getByTestId('live-state').textContent).toMatch(/veraltet|gespeicherten Stand/));
  });

  it('keeps no live session for a graph that was never saved', async () => {
    const { daemon, configStore } = await mount({ selected: null });
    configStore.wiring.create('Neu');
    expect(daemon.api.graphWatch).not.toHaveBeenCalled();
  });

  it('renews the lease while the tab is open and stops when it is left', async () => {
    vi.useFakeTimers({ toFake: ['setInterval', 'clearInterval'] });
    const { daemon, view } = await mount();
    await screen.findByTestId('node-key');
    const calls = () => (daemon.api.graphWatch as unknown as { mock: { calls: unknown[] } }).mock.calls.length;
    const first = calls();
    expect(first).toBeGreaterThanOrEqual(1);
    await vi.advanceTimersByTimeAsync(10_000);
    expect(calls()).toBeGreaterThanOrEqual(first + 2);
    view.unmount();
    const after = calls();
    await vi.advanceTimersByTimeAsync(30_000);
    expect(calls()).toBe(after);
  });

  it('marks the values stale when the live read fails', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: { w: live } }, [midicraft]);
    (daemon.api.graphState as unknown as { mockRejectedValue(e: unknown): void }).mockRejectedValue(new Error('offline'));
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'w', onSelect: () => undefined },
    });
    await waitFor(() => expect(screen.getByTestId('live-state').textContent).toContain('veraltet'));
    await waitFor(() => expect(screen.getByText('offline')).toBeTruthy());
  });
});

describe('standard scenarios', () => {
  const standard = {
    active: true,
    notes: ['2 Toggle-Tasten aus mapping.screen_mode'],
    graph: {
      nodes: {
        key: { type: 'input.control', control: 'mc_click_1' },
        sig: { type: 'status.signal', name: 'screen_mode', signal: 'bool' },
      },
      wires: { 'sig.in': 'key.held' },
    },
  };

  it('is read-only: no editing, no saving, no palette entries', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {} }, [midicraft]);
    daemon.setStandard(standard);
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    expect(screen.getByTestId('standard-notes').textContent).toContain('Toggle-Tasten');
    expect(screen.getByRole('note').textContent).toContain('Struktur schreibgeschützt');
    expect(screen.queryByRole('button', { name: 'Speichern' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'Knoten löschen' })).toBeNull();
    // clicking a port does not start a wire, dragging does not move
    await fireEvent.click(port('key.held'));
    expect(port('key.held').getAttribute('aria-pressed')).toBe('false');
    await fireEvent.pointerDown(node('key'), { button: 0, clientX: 10, clientY: 10 });
    await fireEvent.pointerMove(node('key'), { clientX: 200, clientY: 200 });
    await fireEvent.pointerUp(node('key'));
    expect(configStore.wiring.dirty()).toBe(false);
    // no input has a source list that can be changed
    for (const select of within(screen.getByTestId('inspector')).queryAllByRole('combobox')) {
      expect((select as HTMLSelectElement).disabled).toBe(true);
    }
  });

  it('watches the standard graph itself and lights its wires when a key is pressed', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {}, graph: { standard_scenarios: 'on' } }, [midicraft]);
    daemon.setStandard(standard);
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    await waitFor(() => expect(daemon.api.graphWatch).toHaveBeenCalledWith('standard'));
    expect(daemon.api.graphWatch).not.toHaveBeenCalledWith('standard_banks');
    status.open();
    await waitFor(() => expect(screen.getByTestId('live-state').textContent).toContain('aktiv'));
    expect(screen.getByTestId('wire-sig.in').classList.contains('on')).toBe(false);
    status.push('graph_signals', { graph: 'standard', nodes: { key: { held: true } }, signals: {} });
    await waitFor(() => expect(screen.getByTestId('wire-sig.in').classList.contains('on')).toBe(true));
  });

  it('explains the consequence and writes the graph plus the switch in one patch', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {}, graph: { standard_scenarios: 'on' } }, [midicraft]);
    daemon.setStandard(standard);
    const configStore = new ConfigStore(daemon.api, status.status);
    const taken: (string | null)[] = [];
    render(WiringPage, {
      props: {
        api: daemon.api, configStore, status: status.status, selected: 'standard',
        onSelect: (id: string | null) => taken.push(id),
      },
    });
    await screen.findByTestId('node-key');
    await fireEvent.click(screen.getByRole('button', { name: 'Zum Bearbeiten übernehmen' }));
    const prompt = screen.getByTestId('takeover-prompt');
    expect(prompt.textContent).toContain('ausgeschaltet');
    expect(prompt.textContent).toContain('standard-kopie');
    expect(daemon.patches()).toEqual([]);
    await fireEvent.click(within(prompt).getByRole('button', { name: 'Übernehmen' }));
    await waitFor(() => expect(daemon.patches()).toHaveLength(1));
    const patch = daemon.patches()[0];
    expect(patch.graph).toEqual({ standard_scenarios: 'off' });
    expect(Object.keys(patch.graphs)).toEqual(['standard-kopie']);
    expect(patch.graphs['standard-kopie'].wires).toEqual({ 'sig.in': 'key.held' });
    expect(patch.graphs['standard-kopie'].nodes.key).toMatchObject({ type: 'input.control', control: 'mc_click_1' });
    expect(typeof patch.graphs['standard-kopie'].nodes.key.x).toBe('number');
    await waitFor(() => expect(taken).toEqual(['standard-kopie']));
    expect(configStore.wiring.ids).toEqual(['standard-kopie']);
  });

  it('leaves everything alone when the takeover is cancelled', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {} }, [midicraft]);
    daemon.setStandard(standard);
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    await fireEvent.click(screen.getByRole('button', { name: 'Zum Bearbeiten übernehmen' }));
    await fireEvent.click(within(screen.getByTestId('takeover-prompt')).getByRole('button', { name: 'Abbrechen' }));
    expect(screen.queryByTestId('takeover-prompt')).toBeNull();
    expect(daemon.patches()).toEqual([]);
  });

  it('says so when the scenarios are already off', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {}, graph: { standard_scenarios: 'off' } }, [midicraft]);
    daemon.setStandard({ ...standard, active: false });
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    expect(screen.getByTestId('graph-standard').parentElement!.textContent).toContain('aus');
    await fireEvent.click(screen.getByRole('button', { name: 'Zum Bearbeiten übernehmen' }));
    expect(screen.getByTestId('takeover-prompt').textContent).toContain('schon ausgeschaltet');
  });
});

describe('templates', () => {
  it('inserts a template as ordinary nodes with new ids and its wires', async () => {
    const { configStore } = await mount();
    await fireEvent.click(await screen.findByTestId('template-layer-key'));
    await fireEvent.click(within(screen.getByTestId('template-form-layer-key')).getByRole('button', { name: 'Einfügen' }));
    const model = configStore.wiring.model('w')!;
    expect(Object.keys(model.nodes)).toEqual(
      expect.arrayContaining(['layer', 'switch', 'base', 'second', 'key2']),
    );
    expect(model.wires['switch.select']).toBe('layer.held');
    expect(model.wires['switch.in']).toBe('key2.held');
    expect(model.nodes.base.params).toEqual({ hardkey: 'GO_PLUS' });
    expect(configStore.wiring.canUndo('w')).toBe(true);
    expect(screen.getByText('5 Knoten ausgewählt')).toBeTruthy();
  });

  it('takes the slot values and refuses an empty one', async () => {
    const { configStore } = await mount();
    await fireEvent.click(await screen.findByTestId('template-mode-led'));
    const note = screen.getByLabelText('LED-Note');
    await fireEvent.input(note, { target: { value: '' } });
    expect(screen.getByRole('alert').textContent).toBe('LED-Note: ganze Zahl erforderlich');
    const form = within(screen.getByTestId('template-form-mode-led'));
    expect((form.getByRole('button', { name: 'Einfügen' }) as HTMLButtonElement).disabled).toBe(true);
    await fireEvent.input(note, { target: { value: '33' } });
    await fireEvent.input(screen.getByLabelText('Name des Signals'), { target: { value: 'dark' } });
    await fireEvent.click(form.getByRole('button', { name: 'Einfügen' }));
    const model = configStore.wiring.model('w')!;
    expect(model.nodes.led.params).toMatchObject({ note: 33, device: 'asl-mk2-e4b3' });
    expect(model.nodes.signal.params).toMatchObject({ name: 'dark' });
  });

  it('offers the controls of the connected devices for control slots', async () => {
    await mount();
    await fireEvent.click(await screen.findByTestId('template-layer-key'));
    const options = [...document.querySelectorAll('datalist#controls-layer-key option')].map((o) => (o as HTMLOptionElement).value);
    expect(options).toContain('mc_click_1');
  });

  it('shows a template whose node type the daemon lacks as not available', async () => {
    await mount({ without: ['bank.select'] });
    const bank = await screen.findByTestId('template-bank-modifier');
    expect((bank as HTMLButtonElement).disabled).toBe(true);
    expect(bank.closest('li')!.textContent).toContain('bank.select');
  });
});

describe('list view and accessibility', () => {
  it('lists nodes and wires with the same editing options as the canvas', async () => {
    const { configStore } = await mount();
    await fireEvent.click(screen.getByRole('button', { name: 'Liste' }));
    expect(screen.queryByTestId('wiring-canvas')).toBeNull();
    const list = screen.getByTestId('wiring-list');
    expect(within(list).getByTestId('list-node-toggle')).toBeTruthy();
    await fireEvent.click(within(list).getByTestId('list-node-toggle'));
    const inspector = within(screen.getByTestId('inspector'));
    const source = inspector.getAllByRole('combobox')[0] as HTMLSelectElement;
    expect(source.value).toBe('key.pressed');
    await fireEvent.change(source, { target: { value: '' } });
    expect(configStore.wiring.model('w')!.wires['toggle.toggle']).toBeUndefined();
    await fireEvent.click(within(list).getByRole('button', { name: 'Leitung toggle.out nach log.in löschen' }));
    expect(configStore.wiring.model('w')!.wires['log.in']).toBeUndefined();
    await fireEvent.click(screen.getByRole('button', { name: 'Rückgängig' }));
    expect(configStore.wiring.model('w')!.wires['log.in']).toBe('toggle.out');
  });

  it('starts in the list on a narrow window', async () => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: true, media: query, addEventListener() {}, removeEventListener() {} }));
    await mount();
    await screen.findByTestId('wiring-list');
    expect(screen.queryByTestId('wiring-canvas')).toBeNull();
    expect(screen.getByRole('button', { name: 'Liste' }).getAttribute('aria-pressed')).toBe('true');
  });

  it('names the canvas, nodes and ports for assistive technology', async () => {
    await mount();
    const canvas = await screen.findByTestId('wiring-canvas');
    expect(canvas.getAttribute('aria-label')).toContain('5 Knoten, 3 Leitungen');
    expect(canvas.getAttribute('aria-label')).toContain('Listenansicht');
    expect(node('toggle').getAttribute('role')).toBe('button');
    expect(node('toggle').getAttribute('aria-label')).toBe('Knoten toggle, Umschalter');
    expect(node('toggle').getAttribute('tabindex')).toBe('0');
    expect(port('toggle.toggle').getAttribute('aria-label')).toBe(
      'Eingang Umschalten von toggle, Impuls, verbunden mit key.pressed',
    );
    expect(port('log.in').getAttribute('aria-label')).toContain('Eingang von log, Ein/Aus, verbunden mit toggle.out');
    expect(port('toggle.out').getAttribute('aria-label')).toBe('Ausgang Zustand von toggle, Ein/Aus');
    expect(screen.getByTestId('wire-log.in').querySelector('title')!.textContent).toBe('toggle.out → log.in');
  });

  it('operates a node and a wire with the keyboard alone', async () => {
    const { configStore } = await mount();
    await screen.findByTestId('node-key');
    await fireEvent.keyDown(node('key'), { key: 'Enter' });
    expect(node('key').getAttribute('aria-pressed')).toBe('true');
    await fireEvent.keyDown(node('key'), { key: 'ArrowRight' });
    expect(configStore.wiring.model('w')!.nodes.key.x).toBe(20);
    await fireEvent.keyDown(port('key.held'), { key: 'Enter' });
    expect(port('key.held').getAttribute('aria-pressed')).toBe('true');
    await fireEvent.keyDown(port('key.held'), { key: ' ' });
    expect(port('key.held').getAttribute('aria-pressed')).toBe('false');
    await fireEvent.keyDown(port('key.held'), { key: 'Enter' });
    await fireEvent.keyDown(port('log.in'), { key: 'Enter' });
    expect(configStore.wiring.model('w')!.wires['log.in']).toBe('toggle.out');
    await fireEvent.keyDown(node('key'), { key: 'Enter' });
    await fireEvent.keyDown(screen.getByTestId('wiring-canvas'), { key: 'z', ctrlKey: true });
  });

  it('undoes with the keyboard shortcut', async () => {
    const { configStore } = await mount();
    await screen.findByTestId('node-key');
    await fireEvent.keyDown(node('key'), { key: 'Enter' });
    await fireEvent.keyDown(node('key'), { key: 'ArrowDown' });
    expect(configStore.wiring.dirty('w')).toBe(true);
    node('key').focus();
    await fireEvent.keyDown(node('key'), { key: 'z', ctrlKey: true });
    expect(configStore.wiring.dirty('w')).toBe(false);
  });
});
