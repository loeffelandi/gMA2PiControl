import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import WiringPage from './WiringPage.svelte';
import { ConfigStore } from './configStore.svelte';
import { baseConfig, fakeDaemon, fakeStatus, midicraft } from './testing';

const layers = {
  title: 'Ebenen',
  nodes: {
    key: { type: 'input.control', control: 'mc_click_1', consume: true, x: 0, y: 0 },
    layer: { type: 'input.control', control: 'mc_click_2', x: 0, y: 160 },
    switch: { type: 'route.switch', x: 300, y: 40 },
    first: { type: 'ma.hardkey', hardkey: 'FIX', x: 600, y: 0 },
    second: { type: 'ma.hardkey', hardkey: 'SET', x: 600, y: 130 },
  },
  wires: {
    'switch.in': 'key.held',
    'switch.select': 'layer.held',
    'first.in': 'switch.out0',
    'second.in': 'switch.out1',
  },
};

async function mount(
  graphs: Record<string, unknown> = { layers },
  props: { selected?: string | null } = {},
  extra: Record<string, unknown> = {},
) {
  const live = fakeStatus();
  const daemon = fakeDaemon({ ...baseConfig(), graphs, ...extra }, [midicraft]);
  const configStore = new ConfigStore(daemon.api, live.status);
  const selected: (string | null)[] = [];
  const view = render(WiringPage, {
    props: {
      api: daemon.api,
      configStore,
      status: live.status,
      selected: props.selected ?? null,
      onSelect: (id: string | null) => selected.push(id),
    },
  });
  await waitFor(() => expect(configStore.graphCatalog).not.toBeNull());
  return { daemon, configStore, selected, view, ...live };
}

const node = (id: string) => screen.getByTestId(`node-${id}`);
const port = (ref: string) => screen.getByTestId(`port-${ref}`);

describe('graph list', () => {
  it('opens on the standard graph while it is active', async () => {
    const { selected } = await mount();
    expect(selected).toEqual(['standard']);
  });

  it('opens on the active custom graph', async () => {
    const { selected } = await mount({ layers }, {}, { graph: { active: 'layers' } });
    expect(selected).toEqual(['layers']);
  });

  it('keeps the graph from the address', async () => {
    const { selected } = await mount({ layers }, { selected: 'layers' });
    expect(selected).toEqual([]);
  });

  it('lists the graphs with the standard graph first and marks drafts', async () => {
    const { configStore } = await mount();
    expect(screen.getByTestId('graph-standard').textContent).toContain('Standard');
    expect(within(screen.getByTestId('graph-layers')).getByText('Ebenen')).toBeTruthy();
    expect(screen.queryByText('Entwurf')).toBeNull();
    configStore.wiring.create('Neu');
    await waitFor(() => expect(screen.getByTestId('graph-neu')).toBeTruthy());
    expect(within(screen.getByTestId('graph-neu')).getByText('Entwurf')).toBeTruthy();
  });

  it('creates a graph as a draft and opens it', async () => {
    const { selected, daemon } = await mount();
    await fireEvent.click(screen.getByRole('button', { name: 'Neuer Graph' }));
    expect(selected.length).toBe(2);
    expect(selected[1]).toMatch(/^neuer_graph/);
    expect(daemon.patches()).toEqual([]);
  });

  it('selects a graph from the empty part of its card, not from its buttons', async () => {
    const { selected } = await mount({ layers });
    await fireEvent.click(within(screen.getByTestId('graph-layers')).getByRole('button', { name: 'Ebenen öffnen' }));
    expect(selected.at(-1)).toBe('layers');
    const before = selected.length;
    await fireEvent.click(screen.getByTestId('activate-layers'));
    expect(selected.length).toBe(before);
  });

  it('leaves the title of the standard graph alone on open', async () => {
    const { view } = await mount();
    await view.rerender({ selected: 'standard' });
    const field = await screen.findByRole('textbox', { name: 'Titel des Graphen' });
    expect(document.activeElement).not.toBe(field);
  });

  it('puts the cursor in the title field of a new graph', async () => {
    const { configStore, view } = await mount({ layers }, { selected: 'layers' });
    const id = configStore.wiring.create('Neuer Graph');
    await view.rerender({ selected: id });
    const field = await screen.findByRole('textbox', { name: 'Titel des Graphen' });
    await waitFor(() => expect(document.activeElement).toBe(field));
  });

  it('activates another graph with a patch of graph.active', async () => {
    const { daemon } = await mount();
    expect(screen.getByTestId('graph-standard').textContent).toContain('aktiv');
    await fireEvent.click(screen.getByTestId('activate-layers'));
    await waitFor(() => expect(daemon.patches()).toEqual([{ graph: { active: 'layers' } }]));
    await waitFor(() => expect(screen.getByTestId('graph-layers').textContent).toContain('aktiv'));
    expect(screen.getByTestId('activate-standard')).toBeTruthy();
  });

  it('locks activate while the switch is in flight', async () => {
    const { daemon } = await mount();
    let finish!: (value: { generation: number; config: unknown }) => void;
    const held = new Promise<{ generation: number; config: unknown }>((resolve) => {
      finish = resolve;
    });
    vi.mocked(daemon.api.updateConfig).mockImplementationOnce(() => held);
    await fireEvent.click(screen.getByTestId('activate-layers'));
    await waitFor(() =>
      expect((screen.getByTestId('activate-layers') as HTMLButtonElement).disabled).toBe(true),
    );
    finish({
      generation: daemon.generation() + 1,
      config: { ...daemon.config(), graph: { active: 'layers' } },
    });
    await waitFor(() => expect(screen.getByTestId('graph-layers').textContent).toContain('aktiv'));
  });

  it('asks before activating while a draft is open, and cancel keeps both', async () => {
    const { daemon, configStore } = await mount();
    configStore.wiring.edit('layers', (model) => ({ ...model, title: 'Entwurf' }));
    await fireEvent.click(screen.getByTestId('activate-layers'));
    const prompt = screen.getByTestId('activate-draft-prompt');
    expect(prompt.textContent).toContain('ungespeicherten Entwurf');
    await fireEvent.click(within(prompt).getByRole('button', { name: 'Abbrechen' }));
    expect(screen.queryByTestId('activate-draft-prompt')).toBeNull();
    expect(daemon.patches()).toEqual([]);
    expect(configStore.wiring.dirty('layers')).toBe(true);
  });

  it('discards the draft when activating is confirmed', async () => {
    const { daemon, configStore } = await mount();
    configStore.wiring.edit('layers', (model) => ({ ...model, title: 'Entwurf' }));
    await fireEvent.click(screen.getByTestId('activate-layers'));
    await fireEvent.click(screen.getByRole('button', { name: 'Verwerfen und aktivieren' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ graph: { active: 'layers' } }]));
    expect(configStore.wiring.dirty()).toBe(false);
  });

  it('reloads the active mark after another client writes', async () => {
    const { daemon, push } = await mount();
    daemon.externalWrite({ graph: { active: 'layers' } });
    push('config', { generation: daemon.generation() });
    await waitFor(() => expect(screen.getByTestId('graph-layers').textContent).toContain('aktiv'));
    expect(screen.getByTestId('activate-standard')).toBeTruthy();
  });

  it('does not offer delete for the active graph, with a hint', async () => {
    await mount({ layers }, {}, { graph: { active: 'layers' } });
    expect(screen.queryByRole('button', { name: 'Ebenen löschen' })).toBeNull();
    expect(screen.getByTestId('graph-layers').textContent).toContain('Zuerst einen anderen Graphen aktivieren');
  });

  it('does not offer delete for the standard graph, with a hint', async () => {
    await mount();
    expect(screen.queryByRole('button', { name: 'Standard löschen' })).toBeNull();
    expect(screen.getByTestId('graph-standard').textContent).toContain('Der Standard-Graph ist nicht löschbar');
  });

  it('asks before deleting, then removes the graph with null', async () => {
    const { daemon, selected } = await mount();
    await fireEvent.click(screen.getByRole('button', { name: 'Ebenen löschen' }));
    expect(daemon.patches()).toEqual([]);
    expect(screen.getByRole('alertdialog', { name: 'Ebenen löschen?' })).toBeTruthy();
    await fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    expect(screen.queryByRole('alertdialog')).toBeNull();
    await fireEvent.click(screen.getByRole('button', { name: 'Ebenen löschen' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Löschen' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ graphs: { layers: null } }]));
    expect(selected).toEqual(['standard']);
    await waitFor(() => expect(screen.queryByTestId('graph-layers')).toBeNull());
  });

  it('shows the fault of a graph from the status event', async () => {
    const { push } = await mount();
    push('status', {
      connected: true, authenticated: true, session: 1, queue_depth: 0, rate: 0, screen_mode: false,
      frames_sent: 0, last_frame_types: [], graphs: { layers: { active: false, fault: 'Executor 101 fehlt' } },
    });
    await waitFor(() => expect(screen.getByTestId('fault-layers').getAttribute('title')).toBe('Executor 101 fehlt'));
    await waitFor(() => expect(screen.getByText('Executor 101 fehlt')).toBeTruthy());
  });

  it('duplicates a graph as a new draft', async () => {
    const { selected, configStore } = await mount();
    await fireEvent.click(screen.getByRole('button', { name: 'Ebenen duplizieren' }));
    expect(selected).toEqual(['standard', 'ebenen_kopie']);
    expect(configStore.wiring.model('ebenen_kopie')!.title).toBe('Ebenen (Kopie)');
    expect(Object.keys(configStore.wiring.model('ebenen_kopie')!.nodes)).toHaveLength(5);
  });
});

describe('canvas', () => {
  it('draws the nodes with typed ports, the wires, and a legend for the shapes', async () => {
    await mount({ layers }, { selected: 'layers' });
    await waitFor(() => expect(node('switch')).toBeTruthy());
    expect(port('key.held').querySelector('[data-signal="bool"]')).toBeTruthy();
    expect(port('key.pressed').querySelector('[data-signal="pulse"]')).toBeTruthy();
    expect(port('key.delta').querySelector('[data-signal="delta"]')).toBeTruthy();
    expect(port('key.value').querySelector('[data-signal="number"]')).toBeTruthy();
    expect(screen.getByTestId('wire-switch.in').getAttribute('data-source')).toBe('key.held');
    expect(screen.getByTestId('palette').textContent).not.toContain('Signaltypen');
    expect(screen.getByTestId('signal-legend').textContent).toContain('Ein/Aus');
  });

  it('shows the type id under the label in the palette', async () => {
    await mount({ layers }, { selected: 'layers' });
    const entry = await screen.findByTestId('add-input.control');
    expect(entry.querySelector('.name')?.textContent).toContain('Control');
    expect(entry.querySelector('.id')?.textContent).toBe('input.control');
  });

  it('can fold the palette away', async () => {
    await mount({ layers }, { selected: 'layers' });
    await screen.findByTestId('palette');
    const toggle = await screen.findByRole('button', { name: 'Palette' });
    expect(toggle.getAttribute('aria-pressed')).toBe('true');
    await fireEvent.click(toggle);
    expect(toggle.getAttribute('aria-pressed')).toBe('false');
    expect(screen.queryByTestId('palette')).toBeNull();
    await fireEvent.click(toggle);
    expect(toggle.getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByTestId('palette')).toBeTruthy();
  });

  it('keeps one palette group open and restores it after a multi-group search', async () => {
    await mount({ layers }, { selected: 'layers' });
    const inputs = await screen.findByTestId('palette-group-Eingänge');
    const routing = screen.getByTestId('palette-group-Weichen');
    const logic = screen.getByTestId('palette-group-Logik');
    expect((inputs as HTMLDetailsElement).open).toBe(true);
    expect((routing as HTMLDetailsElement).open).toBe(false);
    expect((logic as HTMLDetailsElement).open).toBe(false);

    await fireEvent.click(within(routing).getByText('Weichen'));
    expect((inputs as HTMLDetailsElement).open).toBe(false);
    expect((routing as HTMLDetailsElement).open).toBe(true);
    expect((logic as HTMLDetailsElement).open).toBe(false);

    const search = screen.getByPlaceholderText('Knotentyp suchen');
    await fireEvent.input(search, { target: { value: 'bank' } });
    const outputs = screen.getByTestId('palette-group-Ausgänge');
    expect(screen.queryByTestId('palette-group-Weichen')).toBeNull();
    expect((screen.getByTestId('palette-group-Eingänge') as HTMLDetailsElement).open).toBe(true);
    expect((outputs as HTMLDetailsElement).open).toBe(true);

    await fireEvent.input(search, { target: { value: '' } });
    expect((screen.getByTestId('palette-group-Eingänge') as HTMLDetailsElement).open).toBe(false);
    expect((screen.getByTestId('palette-group-Weichen') as HTMLDetailsElement).open).toBe(true);
    expect((screen.getByTestId('palette-group-Logik') as HTMLDetailsElement).open).toBe(false);
  });

  it('adds a node type that the catalog lists, with no code for it', async () => {
    const { daemon, configStore } = await mount({ layers }, { selected: 'layers' });
    await waitFor(() => expect(screen.getByTestId('add-logic.not')).toBeTruthy());
    expect(daemon.api.graphNodes).toHaveBeenCalledTimes(1);
    const extended = {
      ...configStore.graphCatalog!,
      types: [
        ...configStore.graphCatalog!.types,
        {
          id: 'x.fresh', category: 'Neu', kind: 'logic', label: 'Frisch', help: 'neu', params: [], port_rules: [
            { name: 'in', direction: 'in', type: 'bool', required: true },
            { name: 'out', direction: 'out', type: 'pulse', required: false },
          ],
          ports: [
            { name: 'in', direction: 'in', type: 'bool', required: true },
            { name: 'out', direction: 'out', type: 'pulse', required: false },
          ],
        },
      ],
    };
    configStore.graphCatalog = extended as never;
    await waitFor(() => expect(screen.getByTestId('add-x.fresh')).toBeTruthy());
    await fireEvent.click(screen.getByTestId('add-x.fresh'));
    await waitFor(() => expect(screen.getByTestId('node-fresh')).toBeTruthy());
    expect(port('fresh.out').querySelector('[data-signal="pulse"]')).toBeTruthy();
  });

  it('adds a node at a free spot, selects it and saves it as one patch', async () => {
    const { daemon, configStore } = await mount({ layers }, { selected: 'layers' });
    await fireEvent.click(await screen.findByTestId('add-logic.not'));
    await waitFor(() => expect(screen.getByTestId('node-not')).toBeTruthy());
    expect(node('not').getAttribute('aria-pressed')).toBe('true');
    expect(configStore.wiring.dirty('layers')).toBe(true);
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toHaveLength(1));
    const created = daemon.patches()[0].graphs.layers.nodes.not;
    expect(created).toMatchObject({ type: 'logic.not' });
    expect(typeof created.x).toBe('number');
    expect(Object.keys(daemon.patches()[0].graphs.layers)).toEqual(['nodes']);
  });

  it('finds a node by search and selects it', async () => {
    await mount({ layers }, { selected: 'layers' });
    await screen.findByTestId('node-first');
    await fireEvent.input(screen.getByLabelText('Knoten im Graphen suchen'), { target: { value: 'SET' } });
    expect(screen.getByText('1 Treffer')).toBeTruthy();
    expect(node('second').getAttribute('aria-pressed')).toBe('true');
    expect(node('first').getAttribute('aria-pressed')).toBe('false');
  });

  it('moves through the search hits with the arrow keys', async () => {
    await mount({ layers }, { selected: 'layers' });
    await screen.findByTestId('node-first');
    const field = screen.getByLabelText('Knoten im Graphen suchen');
    await fireEvent.input(field, { target: { value: 'hardkey' } });
    expect(node('first').getAttribute('aria-pressed')).toBe('true');
    await fireEvent.keyDown(field, { key: 'ArrowDown' });
    expect(node('second').getAttribute('aria-pressed')).toBe('true');
    expect(node('first').getAttribute('aria-pressed')).toBe('false');
    await fireEvent.keyDown(field, { key: 'ArrowDown' });
    expect(node('second').getAttribute('aria-pressed')).toBe('true');
    await fireEvent.keyDown(field, { key: 'ArrowUp' });
    expect(node('first').getAttribute('aria-pressed')).toBe('true');
  });
});
