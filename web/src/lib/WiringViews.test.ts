import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from './api';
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
    {
      ...baseConfig(),
      graphs: { w: options.graph ?? live },
      graph: { active: 'w' },
      ...(options.extra ?? {}),
    },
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
    const daemon = fakeDaemon({ ...baseConfig(), graphs: { w: live }, graph: { active: 'w' } }, [midicraft]);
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
    expect(port('key.held').querySelector('[data-on]')).toBeNull();
    expect(port('key.pressed').querySelector('.pulse')).toBeNull();

    status.open();
    await waitFor(() => expect(screen.getByTestId('live-state').textContent).toContain('aktiv'));
    await waitFor(() => expect(screen.getByTestId('wire-log.in').classList.contains('on')).toBe(true));
    expect(port('key.held').querySelector('[data-on]')!.getAttribute('fill')).toBe('#6cbb89');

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
    const { daemon, configStore } = await mount();
    await screen.findByTestId('node-key');
    const before = vi.mocked(daemon.api.graphWatch).mock.calls.length;
    configStore.wiring.create('Neu');
    expect(vi.mocked(daemon.api.graphWatch).mock.calls.length).toBe(before);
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
    const daemon = fakeDaemon({ ...baseConfig(), graphs: { w: live }, graph: { active: 'w' } }, [midicraft]);
    (daemon.api.graphState as unknown as { mockRejectedValue(e: unknown): void }).mockRejectedValue(new Error('offline'));
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'w', onSelect: () => undefined },
    });
    await waitFor(() => expect(screen.getByTestId('live-state').textContent).toContain('veraltet'));
    await waitFor(() => expect(screen.getByText('offline')).toBeTruthy());
  });
});

describe('standard graph', () => {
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

  it('is editable and has no takeover button', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {} }, [midicraft]);
    daemon.setStandard(standard);
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    expect(screen.getByTestId('standard-notes').textContent).toContain('Toggle-Tasten');
    expect(screen.getByRole('note').textContent).toContain('Standard-Logik');
    expect(screen.queryByRole('button', { name: 'Zum Bearbeiten übernehmen' })).toBeNull();
    expect(screen.getByTestId('palette')).toBeTruthy();
    await fireEvent.click(port('key.held'));
    expect(port('key.held').getAttribute('aria-pressed')).toBe('true');
  });

  it('watches the standard graph itself and lights its wires when a key is pressed', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {}, graph: { active: 'standard' } }, [midicraft]);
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

  it('explains the consequence and writes graphs.standard after a structure change', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {} }, [midicraft]);
    daemon.setStandard(standard);
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    await fireEvent.click(await screen.findByTestId('add-logic.not'));
    await waitFor(() => expect(screen.getByTestId('node-not')).toBeTruthy());
    expect(configStore.wiring.dirty('standard')).toBe(true);
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    const prompt = screen.getByTestId('takeover-prompt');
    expect(prompt.textContent).toContain('ersetzt die Standard-Logik');
    expect(prompt.textContent).toContain('einfachen Felder');
    expect(daemon.patches()).toEqual([]);
    await fireEvent.click(within(prompt).getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toHaveLength(1));
    const patch = daemon.patches()[0];
    expect(Object.keys(patch.graphs)).toEqual(['standard']);
    expect(patch.graphs.standard.nodes.not).toMatchObject({ type: 'logic.not' });
    expect(configStore.wiring.isNew('standard')).toBe(false);
  });

  it('leaves everything alone when the first save is cancelled', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {} }, [midicraft]);
    daemon.setStandard(standard);
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    await fireEvent.click(await screen.findByTestId('add-logic.not'));
    await waitFor(() => expect(screen.getByTestId('node-not')).toBeTruthy());
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await fireEvent.click(within(screen.getByTestId('takeover-prompt')).getByRole('button', { name: 'Abbrechen' }));
    expect(screen.queryByTestId('takeover-prompt')).toBeNull();
    expect(daemon.patches()).toEqual([]);
    expect(configStore.wiring.dirty('standard')).toBe(true);
  });

  it('shows a lasting error when the first standard save fails', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {} }, [midicraft]);
    daemon.setStandard(standard);
    vi.mocked(daemon.api.updateConfig).mockRejectedValueOnce(
      new ApiError(500, 'io_error', 'Platte voll'),
    );
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    await fireEvent.click(await screen.findByTestId('add-logic.not'));
    await waitFor(() => expect(screen.getByTestId('node-not')).toBeTruthy());
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await fireEvent.click(within(screen.getByTestId('takeover-prompt')).getByRole('button', { name: 'Speichern' }));
    const toast = await screen.findByRole('alert');
    expect(toast.textContent).toContain('Speichern fehlgeschlagen');
    expect(toast.textContent).toContain('Platte voll');
    expect(screen.getByRole('button', { name: 'Schließen' })).toBeTruthy();
  });

  it('offers reset only when a stored standard exists, and cancel keeps it', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon(
      { ...baseConfig(), graphs: { standard: { title: 'Standard', nodes: {}, wires: {} } } },
      [midicraft],
    );
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await waitFor(() => expect(screen.getByTestId('reset-standard')).toBeTruthy());
    expect(screen.queryByTestId('standard-default')).toBeNull();
    await fireEvent.click(screen.getByTestId('reset-standard'));
    const prompt = screen.getByTestId('reset-prompt');
    await fireEvent.click(within(prompt).getByRole('button', { name: 'Abbrechen' }));
    expect(screen.queryByTestId('reset-prompt')).toBeNull();
    expect(daemon.config().graphs.standard).toBeTruthy();
  });

  it('resets the stored standard on confirmation', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon(
      { ...baseConfig(), graphs: { standard: { title: 'Standard', nodes: {}, wires: {} } } },
      [midicraft],
    );
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await fireEvent.click(await screen.findByTestId('reset-standard'));
    await fireEvent.click(within(screen.getByTestId('reset-prompt')).getByRole('button', { name: 'Zurücksetzen' }));
    await waitFor(() => expect(daemon.config().graphs.standard).toBeUndefined());
    await waitFor(() => expect(screen.getByTestId('standard-default').textContent).toContain('Vorgabe gilt'));
  });

  it('says the default applies when no stored standard exists', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: {} }, [midicraft]);
    daemon.setStandard(standard);
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await screen.findByTestId('node-key');
    expect(screen.getByTestId('standard-default').textContent).toContain('Vorgabe gilt');
    expect(screen.queryByTestId('reset-standard')).toBeNull();
  });

  it('shows a lasting error when activating fails', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: { w: live } }, [midicraft]);
    vi.mocked(daemon.api.updateConfig).mockRejectedValueOnce(
      new ApiError(422, 'validation_error', 'Graph unbekannt', 'graph.active'),
    );
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await waitFor(() => expect(screen.getByTestId('activate-w')).toBeTruthy());
    await fireEvent.click(screen.getByTestId('activate-w'));
    const toast = await screen.findByRole('alert');
    expect(toast.textContent).toContain('Speichern fehlgeschlagen');
    expect(toast.textContent).toContain('Graph unbekannt');
    expect(screen.getByRole('button', { name: 'Schließen' })).toBeTruthy();
  });

  it('shows a lasting error when reset fails', async () => {
    const status = fakeStatus();
    const daemon = fakeDaemon(
      { ...baseConfig(), graphs: { standard: { title: 'Standard', nodes: {}, wires: {} } } },
      [midicraft],
    );
    vi.mocked(daemon.api.resetStandardGraph).mockRejectedValueOnce(
      new ApiError(500, 'io_error', 'Backup fehlgeschlagen'),
    );
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: { api: daemon.api, configStore, status: status.status, selected: 'standard', onSelect: () => undefined },
    });
    await fireEvent.click(await screen.findByTestId('reset-standard'));
    await fireEvent.click(within(screen.getByTestId('reset-prompt')).getByRole('button', { name: 'Zurücksetzen' }));
    const toast = await screen.findByRole('alert');
    expect(toast.textContent).toContain('Zurücksetzen fehlgeschlagen');
    expect(toast.textContent).toContain('Backup fehlgeschlagen');
    expect(screen.getByRole('button', { name: 'Schließen' })).toBeTruthy();
  });
});

describe('templates', () => {
  async function openTemplates(): Promise<void> {
    await fireEvent.click(await screen.findByRole('button', { name: 'Vorlagen' }));
  }

  it('inserts a template as ordinary nodes with new ids and its wires', async () => {
    const { configStore } = await mount();
    await openTemplates();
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
    await openTemplates();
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
    await openTemplates();
    await fireEvent.click(await screen.findByTestId('template-layer-key'));
    const options = [...document.querySelectorAll('datalist#controls-layer-key option')].map((o) => (o as HTMLOptionElement).value);
    expect(options).toContain('mc_click_1');
  });

  it('narrows the template list to titles that match the search', async () => {
    await mount();
    await openTemplates();
    await fireEvent.input(screen.getByLabelText('Vorlage suchen'), { target: { value: 'LED' } });
    expect(screen.getByTestId('template-mode-led')).toBeTruthy();
    expect(screen.queryByTestId('template-layer-key')).toBeNull();
  });

  it('shows a template whose node type the daemon lacks as not available', async () => {
    await mount({ without: ['bank.select'] });
    await openTemplates();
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
