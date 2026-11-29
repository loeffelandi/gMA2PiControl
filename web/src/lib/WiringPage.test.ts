import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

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
  it('opens on the standard scenarios while they are on', async () => {
    const { selected } = await mount();
    expect(selected).toEqual(['standard']);
  });

  it('opens on the graph that replaced the standard scenarios', async () => {
    const off = { ...layers, enabled: false };
    const { selected } = await mount({ off, layers }, {}, { graph: { standard_scenarios: 'off' } });
    expect(selected).toEqual(['layers']);
  });

  it('keeps the graph from the address', async () => {
    const { selected } = await mount({ layers }, { selected: 'layers' });
    expect(selected).toEqual([]);
  });

  it('lists the graphs with the standard scenarios and marks drafts', async () => {
    const { configStore } = await mount();
    expect(screen.getByTestId('graph-standard').textContent).toContain('Eingebaute Standard-Logik');
    expect(screen.getByTestId('graph-standard').textContent).not.toContain('Standard-Szenarien');
    expect(within(screen.getByTestId('graph-layers')).getByText('Ebenen')).toBeTruthy();
    expect(screen.queryByText('Entwurf')).toBeNull();
    configStore.wiring.create('Neu');
    await waitFor(() => expect(screen.getByTestId('graph-neu')).toBeTruthy());
    expect(within(screen.getByTestId('graph-neu')).getByText('Entwurf')).toBeTruthy();
  });

  it('creates a graph as a draft and opens it', async () => {
    const { selected, daemon } = await mount();
    await fireEvent.input(screen.getByPlaceholderText('Titel des neuen Graphen'), { target: { value: 'Zweit' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Neuer Graph' }));
    expect(selected).toEqual(['standard', 'zweit']);
    expect(daemon.patches()).toEqual([]);
  });

  it('turns a graph off with a patch of just that field', async () => {
    const { daemon, configStore } = await mount();
    await fireEvent.click(screen.getByRole('switch', { name: 'Ebenen aktiv' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ graphs: { layers: { enabled: false } } }]));
    expect(configStore.wiring.storedModel('layers')!.enabled).toBe(false);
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
    expect(port('key.held').querySelector('[data-shape="circle"]')).toBeTruthy();
    expect(port('key.pressed').querySelector('[data-shape="diamond"]')).toBeTruthy();
    expect(port('key.delta').querySelector('[data-shape="arrow"]')).toBeTruthy();
    expect(port('key.value').querySelector('[data-shape="square"]')).toBeTruthy();
    expect(screen.getByTestId('wire-switch.in').getAttribute('data-source')).toBe('key.held');
    expect(screen.getByTestId('palette').textContent).toContain('Signaltypen');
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
    expect(port('fresh.out').querySelector('[data-shape="diamond"]')).toBeTruthy();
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
    await fireEvent.click(screen.getByRole('button', { name: 'Suchen' }));
    expect(screen.getByText('1 gefunden')).toBeTruthy();
    expect(node('second').getAttribute('aria-pressed')).toBe('true');
    expect(node('first').getAttribute('aria-pressed')).toBe('false');
  });
});
