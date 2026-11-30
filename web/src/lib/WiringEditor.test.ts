import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

import WiringPage from './WiringPage.svelte';
import { ConfigStore } from './configStore.svelte';
import { ApiError, type DeviceEntry } from './api';
import { PORTS_TOP } from './graph/layout';
import { presenceId } from './graph/presence';
import { setLanguage } from './locale.svelte';
import { signalLabel } from './graph/catalog';
import { baseConfig, fakeDaemon, fakeStatus, midicraft } from './testing';

const wiring = {
  title: 'Verdrahtung',
  nodes: {
    key: { type: 'input.control', control: 'mc_click_1', x: 0, y: 0 },
    other: { type: 'input.control', control: 'mc_click_2', x: 0, y: 160 },
    edge: { type: 'logic.edge', x: 300, y: 0 },
    toggle: { type: 'state.toggle', x: 300, y: 160 },
    delay: { type: 'state.delay', on_ms: 5, x: 600, y: 0 },
    not: { type: 'logic.not', x: 600, y: 160 },
    not2: { type: 'logic.not', x: 900, y: 160 },
  },
  wires: { 'edge.in': 'key.held', 'not2.in': 'not.out' },
};

async function open(graph: Record<string, unknown> = wiring, devices: DeviceEntry[] = [midicraft]) {
  const live = fakeStatus();
  const daemon = fakeDaemon({ ...baseConfig(), graphs: { w: graph }, graph: { active: 'w' } }, devices);
  const configStore = new ConfigStore(daemon.api, live.status);
  render(WiringPage, {
    props: { api: daemon.api, configStore, status: live.status, selected: 'w', onSelect: () => undefined },
  });
  const first = Object.keys(graph.nodes as object)[0];
  await waitFor(() => {
    expect(
      screen.queryByTestId(`node-${first}`) ?? screen.queryByTestId(`list-node-${first}`),
    ).toBeTruthy();
  });
  return { daemon, configStore, ...live };
}

const node = (id: string) => screen.getByTestId(`node-${id}`);
const port = (ref: string) => screen.getByTestId(`port-${ref}`);
const inspector = () => within(screen.getByTestId('inspector'));
const model = (store: ConfigStore) => store.wiring.model('w')!;

async function select(id: string) {
  await fireEvent.pointerDown(node(id), { button: 0, clientX: 1, clientY: 1 });
  await fireEvent.pointerUp(node(id));
}

describe('canvas', () => {
  it('shows numbered sessions only when someone else is on this graph', async () => {
    const { push } = await open();
    expect(screen.queryByRole('textbox', { name: 'Dein Name' })).toBeNull();
    expect(screen.queryByTestId('wiring-presence')).toBeNull();
    const mine = {
      id: presenceId(),
      name: 'User 1',
      color: '#e4572e',
      graph: 'w',
      touch: null,
      written: [],
    };
    const elsewhere = { ...mine, id: 'tab-c', name: 'User 3', graph: 'other' };
    const other = { ...mine, id: 'tab-b', name: 'User 2', color: '#17bebb' };
    push('presence', { sessions: [mine, elsewhere] });
    expect(screen.queryByTestId('wiring-presence')).toBeNull();
    push('presence', { sessions: [other, elsewhere] });
    const foreignOnly = await screen.findByTestId('wiring-presence');
    expect(foreignOnly.textContent).toContain('User 2');
    expect(foreignOnly.textContent).not.toContain('User 3');
    push('presence', { sessions: [mine, other, elsewhere] });
    const list = await screen.findByTestId('wiring-presence');
    expect(list.textContent).toContain('User 1');
    expect(list.textContent).toContain('User 2');
    expect(list.textContent).not.toContain('User 3');
  });

  it('names the device of a node and colours it, nodes without one stay plain', async () => {
    const { configStore } = await open();
    const device = configStore.devices[0].name;
    await waitFor(() => expect(node('key').getAttribute('aria-label')).toContain(`Gerät ${device}`));
    expect(node('key').querySelector('.device-band')).not.toBeNull();
    expect(node('key').querySelector('.detail')?.textContent).toContain('mc_click_1');
    expect(node('delay').getAttribute('aria-label')).not.toContain('Gerät');
    expect(node('delay').querySelector('.device-band')).toBeNull();
  });

  it('filters the canvas and the list by device chips, arranged in blocks, without touching the draft', async () => {
    const other: DeviceEntry = {
      ...midicraft,
      name: 'faderbox',
      controls: {
        ...midicraft.controls,
        inventory: [{ id: 'fb_fader_1', kind: 'fader', label: 'Fader 1' }],
        logical: ['fb_fader_1'],
      },
    };
    const { configStore } = await open(
      {
        title: 'Zwei Geräte',
        nodes: {
          key: { type: 'input.control', control: 'mc_click_1', x: 0, y: 0 },
          fader: { type: 'input.control', control: 'fb_fader_1', x: 0, y: 160 },
          delay: { type: 'state.delay', on_ms: 5, x: 300, y: 0 },
          not: { type: 'logic.not', x: 300, y: 160 },
        },
        wires: { 'delay.in': 'key.held', 'not.in': 'fader.value' },
      },
      [midicraft, other],
    );

    const filter = await screen.findByTestId('wiring-device-filter');
    expect(within(filter).getByRole('button', { name: 'Alle' })).toBeTruthy();
    const midi = within(filter).getByRole('button', { name: /midicraft/ });
    const fader = within(filter).getByRole('button', { name: /faderbox/ });
    expect(node('key')).toBeTruthy();
    expect(node('fader')).toBeTruthy();

    await fireEvent.click(midi);
    expect(midi.getAttribute('aria-pressed')).toBe('true');
    expect(node('key')).toBeTruthy();
    expect(node('delay')).toBeTruthy();
    expect(screen.queryByTestId('node-fader')).toBeNull();
    expect(screen.queryByTestId('node-not')).toBeNull();
    expect(screen.getByTestId('wire-delay.in')).toBeTruthy();
    expect(screen.getByTestId('wiring-filter-note')).toBeTruthy();

    await fireEvent.click(fader);
    expect(node('fader')).toBeTruthy();
    expect(node('key')).toBeTruthy();

    await fireEvent.click(midi);
    expect(screen.queryByTestId('node-key')).toBeNull();
    expect(node('not')).toBeTruthy();

    await fireEvent.click(screen.getByRole('button', { name: 'Liste' }));
    expect(screen.getByTestId('list-node-fader')).toBeTruthy();
    expect(screen.queryByTestId('list-node-key')).toBeNull();

    await fireEvent.click(within(filter).getByRole('button', { name: 'Alle' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Fläche' }));
    expect(node('key')).toBeTruthy();
    expect(node('fader')).toBeTruthy();
    expect(screen.queryByTestId('wiring-filter-note')).toBeNull();
    expect(model(configStore).nodes.key).toMatchObject({ x: 0, y: 0 });
    expect(configStore.wiring.canUndo('w')).toBe(false);
  });

  it('arranges all nodes in one undoable step', async () => {
    const { configStore } = await open();
    await fireEvent.click(screen.getByRole('button', { name: 'Anordnen' }));
    const moved = model(configStore).nodes;
    expect(moved.key.x).toBeLessThan(moved.edge.x!);
    expect(moved.not.x).toBeLessThan(moved.not2.x!);
    expect(configStore.wiring.canUndo('w')).toBe(true);
    await fireEvent.click(screen.getByRole('button', { name: 'Rückgängig' }));
    expect(model(configStore).nodes.edge).toMatchObject({ x: 300, y: 0 });
  });
});

describe('wiring by clicking', () => {
  it('highlights the inputs of the same type for an armed output and connects on click', async () => {
    const { configStore, daemon } = await open();
    await fireEvent.click(port('key.pressed'));
    expect(port('key.pressed').getAttribute('aria-pressed')).toBe('true');
    expect(port('toggle.toggle').classList.contains('candidate-free')).toBe(true);
    expect(port('edge.in').classList.contains('candidate-free')).toBe(false); // bool, not pulse
    await fireEvent.click(port('toggle.toggle'));
    expect(model(configStore).wires['toggle.toggle']).toBe('key.pressed');
    expect(port('key.pressed').getAttribute('aria-pressed')).toBe('false');
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ graphs: { w: { wires: { 'toggle.toggle': 'key.pressed' } } } }]));
  });

  it('explains why a wire is refused and changes nothing', async () => {
    const { configStore } = await open();
    await fireEvent.click(port('key.pressed'));
    await fireEvent.click(port('edge.in'));
    expect(screen.getByTestId('wiring-notice').textContent).toBe(
      'Signaltypen passen nicht: key.pressed ist Impuls, edge.in erwartet Ein/Aus',
    );
    expect(model(configStore).wires['edge.in']).toBe('key.held');
    expect(configStore.wiring.dirty('w')).toBe(false);
  });

  it('refuses a node wired to itself', async () => {
    await open();
    await fireEvent.click(port('not.out'));
    await fireEvent.click(port('not.in'));
    expect(screen.getByTestId('wiring-notice').textContent).toBe(
      'Ein Knoten darf nicht mit sich selbst verbunden werden',
    );
  });

  it('refuses a loop without a state node and names its members', async () => {
    const { configStore } = await open();
    await fireEvent.click(port('not2.out'));
    await fireEvent.click(port('not.in'));
    expect(screen.getByTestId('wiring-notice').textContent).toMatch(/^Schleife ohne Zustandsknoten: not, not2/);
    expect(model(configStore).wires['not.in']).toBeUndefined();
  });

  it('allows the same loop through a state node', async () => {
    const { configStore } = await open({
      ...wiring,
      wires: { 'toggle.toggle': 'edge.rising', 'edge.in': 'toggle.out' },
    });
    expect(model(configStore).wires['edge.in']).toBe('toggle.out');
    expect(node('toggle').classList.contains('loop')).toBe(false);
    expect(screen.getByTestId('problems').textContent).not.toContain('Schleife');
  });

  it('asks before it replaces the wire of a taken input, and keeps it on cancel', async () => {
    const { configStore } = await open();
    await fireEvent.click(port('other.held'));
    expect(port('edge.in').classList.contains('candidate-taken')).toBe(true);
    await fireEvent.click(port('edge.in'));
    const prompt = screen.getByTestId('replace-prompt');
    expect(prompt.textContent).toContain('edge.in');
    expect(prompt.textContent).toContain('key.held');
    await fireEvent.click(within(prompt).getByRole('button', { name: 'Abbrechen' }));
    expect(model(configStore).wires['edge.in']).toBe('key.held');
    await fireEvent.click(port('other.held'));
    await fireEvent.click(port('edge.in'));
    await fireEvent.click(within(screen.getByTestId('replace-prompt')).getByRole('button', { name: 'Ersetzen' }));
    expect(model(configStore).wires['edge.in']).toBe('other.held');
    expect(screen.queryByTestId('replace-prompt')).toBeNull();
  });

  it('cancels with a second click on the armed output and with Escape', async () => {
    await open();
    await fireEvent.click(port('key.held'));
    await fireEvent.click(port('key.held'));
    expect(port('key.held').getAttribute('aria-pressed')).toBe('false');
    await fireEvent.click(port('key.held'));
    await fireEvent.keyDown(screen.getByTestId('wiring-canvas'), { key: 'Escape' });
    expect(port('key.held').getAttribute('aria-pressed')).toBe('false');
  });

  it('marks a required input that has no wire', async () => {
    await open();
    expect(port('not.in').classList.contains('missing')).toBe(true);
    expect(port('edge.in').classList.contains('missing')).toBe(false);
  });

  it('wires by dragging from an output onto an input', async () => {
    const { configStore } = await open();
    const from = port('key.pressed');
    await fireEvent.pointerDown(from, { button: 0, clientX: 210, clientY: 60 });
    await fireEvent.pointerMove(from, { clientX: 260, clientY: 190 });
    // The toggle input `toggle.toggle` sits at the left edge of the toggle node, in its first row.
    await fireEvent.pointerUp(from, { clientX: 300, clientY: 160 + PORTS_TOP + 12 });
    expect(model(configStore).wires['toggle.toggle']).toBe('key.pressed');
    expect(configStore.wiring.canUndo('w')).toBe(true);
  });

  it('drops a drag on empty space without a wire', async () => {
    const { configStore } = await open();
    const from = port('key.pressed');
    await fireEvent.pointerDown(from, { button: 0, clientX: 210, clientY: 60 });
    await fireEvent.pointerMove(from, { clientX: 500, clientY: 500 });
    await fireEvent.pointerUp(from, { clientX: 500, clientY: 500 });
    expect(configStore.wiring.dirty('w')).toBe(false);
    expect(from.getAttribute('aria-pressed')).toBe('false');
  });

  it('selects a wire and deletes it with the keyboard', async () => {
    const { configStore } = await open();
    const hit = screen.getByTestId('wire-edge.in').querySelector('.hit')!;
    await fireEvent.click(hit);
    expect(inspector().getByText('Leitung')).toBeTruthy();
    await fireEvent.keyDown(screen.getByTestId('wiring-canvas'), { key: 'Delete' });
    expect(model(configStore).wires['edge.in']).toBeUndefined();
  });

  it('moves a node by dragging and as one undo step, snapped to the grid', async () => {
    const { configStore } = await open();
    const target = node('edge');
    await fireEvent.pointerDown(target, { button: 0, clientX: 310, clientY: 10 });
    await fireEvent.pointerMove(target, { clientX: 333, clientY: 47 });
    await fireEvent.pointerMove(target, { clientX: 351, clientY: 73 });
    await fireEvent.pointerUp(target);
    expect(model(configStore).nodes.edge).toMatchObject({ x: 340, y: 60 });
    configStore.wiring.undo('w');
    expect(model(configStore).nodes.edge).toMatchObject({ x: 300, y: 0 });
  });

  it('zooms with the buttons and fits the graph', async () => {
    await open();
    const canvas = screen.getByTestId('wiring-canvas');
    const group = canvas.querySelector('svg > g')!;
    const before = group.getAttribute('transform');
    await fireEvent.click(screen.getByRole('button', { name: 'Vergrößern' }));
    expect(group.getAttribute('transform')).not.toBe(before);
    await fireEvent.click(screen.getByRole('button', { name: 'Einpassen' }));
    expect(group.getAttribute('transform')).toMatch(/^scale\(/);
  });

  it('zooms in when the wheel scrolls down', async () => {
    await open();
    const svg = screen.getByTestId('wiring-canvas').querySelector('svg')!;
    const group = svg.querySelector(':scope > g')!;
    const scaleOf = (t: string | null) => Number(/scale\(([^)]+)\)/.exec(t ?? '')?.[1]);
    const before = scaleOf(group.getAttribute('transform'));
    await fireEvent.wheel(svg, { deltaY: 100, clientX: 100, clientY: 80 });
    expect(scaleOf(group.getAttribute('transform'))).toBeGreaterThan(before);
  });
});

describe('inspector', () => {
  it('edits a parameter through the catalog field and saves only that parameter', async () => {
    const { daemon, configStore } = await open();
    await select('key');
    const input = document.getElementById('field-graphs-w-nodes-key-control') as HTMLSelectElement;
    expect(input).toBeTruthy();
    await fireEvent.change(input, { target: { value: 'mc_click_2' } });
    expect(model(configStore).nodes.key.params).toMatchObject({ control: 'mc_click_2' });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ graphs: { w: { nodes: { key: { control: 'mc_click_2' } } } } }]));
  });

  it('edits an LED node by colour, percent and key instead of numbers', async () => {
    const withLed: DeviceEntry = {
      ...midicraft,
      led: {
        protocol: 'midicraft-v2',
        palette: [
          { name: 'white', index: 0, css: '#ffffff' },
          { name: 'red', index: 1, css: '#ff0000' },
        ],
        notes: null,
        levels: 'steps',
        output: false,
      },
    };
    const lamp = { type: 'led.set', device: 'midicraft', note: 60, color_on: 0, x: 0, y: 0 };
    const { configStore, daemon } = await open({ title: 'LED', nodes: { lamp }, wires: {} }, [withLed]);
    await waitFor(() => expect(configStore.devices).toHaveLength(1));
    await select('lamp');
    const note = inspector().getByLabelText('LED') as HTMLSelectElement;
    expect(note.selectedOptions[0].textContent).toBe('mc_click_1');
    await fireEvent.click(inspector().getAllByRole('button', { name: 'Rot' })[0]);
    expect(inspector().getByLabelText('Helligkeit aus')).toBeInstanceOf(HTMLSelectElement);
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ graphs: { w: { nodes: { lamp: { color_on: 1 } } } } }]));
  });

  it('names inputs and outputs for people and explains the optional ones', async () => {
    const lamp = { type: 'led.set', device: 'midicraft', note: 60, x: 0, y: 0 };
    await open({ title: 'LED', nodes: { key: { type: 'input.control', control: 'mc_click_1', x: 0, y: 0 }, lamp }, wires: {} });
    await select('lamp');
    const text = screen.getByTestId('inspector').textContent ?? '';
    for (const wanted of ['Leuchtet', 'Ein/Aus · Pflicht', 'Farbe', 'Zahl · optional', 'Helligkeit']) {
      expect(text).toContain(wanted);
    }
    expect(text).toContain('ersetzt die feste Farbe');
    for (const technical of ['(bool)', '(number)', '(pulse)']) expect(text).not.toContain(technical);
    await select('key');
    const outputs = screen.getByTestId('inspector').textContent ?? '';
    expect(outputs).toContain('gehalten');
    expect(outputs).toContain('gedrückt');
  });

  it('names signal types in English, including the required marker', async () => {
    setLanguage('en');
    const lamp = { type: 'led.set', device: 'midicraft', note: 60, x: 0, y: 0 };
    await open({ title: 'Foyer', nodes: { lamp }, wires: {} });
    await select('lamp');
    const text = screen.getByTestId('inspector').textContent ?? '';
    expect(text).toContain('On/Off · required');
    expect(text).toContain('Number · optional');
    expect(text).toContain('optional');
    expect(signalLabel('pulse')).toBe('Pulse');
    expect(signalLabel('delta')).toBe('Encoder steps');
    expect(signalLabel('bool')).toBe('On/Off');
    expect(signalLabel('number')).toBe('Number');
    expect(screen.getByText('Foyer')).toBeTruthy();
    setLanguage('de');
  });

  it('blocks saving while a field is invalid and says which', async () => {
    await open();
    await select('delay');
    const input = document.getElementById('field-graphs-w-nodes-delay-on_ms') as HTMLInputElement;
    await fireEvent.input(input, { target: { value: '-5' } });
    expect((screen.getByRole('button', { name: 'Speichern' }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByTestId('save-blocked').textContent).toContain('delay');
    expect(screen.getByTestId('save-blocked').textContent).toContain('Einschaltzeit muss zwischen 0 und 3600000 liegen');
    await fireEvent.input(input, { target: { value: '5' } });
    expect(screen.queryByTestId('save-blocked')).toBeNull();
  });

  it('lists the outputs of the right type as sources and makes the same wire as dragging', async () => {
    const { configStore } = await open();
    await select('toggle');
    const list = inspector().getByRole('combobox', { name: /Umschalten/ }) as HTMLSelectElement;
    const options = [...list.options].map((option) => option.textContent?.trim());
    expect(options).toContain('key · Control · gedrückt');
    expect(options).toContain('edge · Flanke · wird an');
    expect(options).not.toContain('key · Control · gehalten'); // a level cannot feed a pulse input
    await fireEvent.change(list, { target: { value: 'key.pressed' } });
    expect(model(configStore).wires['toggle.toggle']).toBe('key.pressed');
    await fireEvent.change(list, { target: { value: '' } });
    expect(model(configStore).wires['toggle.toggle']).toBeUndefined();
  });

  it('offers a loop-causing source as disabled with the reason', async () => {
    await open();
    await select('not');
    const list = inspector().getAllByRole('combobox')[0] as HTMLSelectElement;
    const loop = [...list.options].find((option) => option.value === 'not2.out')!;
    expect(loop.disabled).toBe(true);
    expect(loop.title).toMatch(/^Schleife ohne Zustandsknoten/);
  });

  it('learns a control for an input node and takes it over', async () => {
    const { daemon, configStore, push } = await open();
    await select('key');
    await fireEvent.click(inspector().getByRole('button', { name: 'Taste lernen' }));
    expect(daemon.api.startLearn).toHaveBeenCalledWith('key', undefined);
    push('learn', { kind: 'key', status: 'active', control: null, device: 'midicraft' });
    await waitFor(() => expect(screen.getByTestId('learn-active')).toBeTruthy());
    push('learn', { kind: 'key', status: 'captured', control: 'mc_click_2', device: 'midicraft' });
    await waitFor(() => expect(screen.getByTestId('learn-detected')).toBeTruthy());
    await fireEvent.click(within(screen.getByTestId('learn-detected')).getByRole('button', { name: 'Zuweisen' }));
    expect(model(configStore).nodes.key.params).toMatchObject({ control: 'mc_click_2' });
    expect(configStore.detectedControl).toBeNull();
  });

  it('cancels a running learn session', async () => {
    const { daemon, push } = await open();
    await select('key');
    await fireEvent.click(inspector().getByRole('button', { name: 'Taste lernen' }));
    push('learn', { kind: 'key', status: 'active', control: null, device: null });
    await waitFor(() => screen.getByTestId('learn-active'));
    await fireEvent.click(within(screen.getByTestId('learn-active')).getByRole('button', { name: 'Abbrechen' }));
    expect(daemon.api.cancelLearn).toHaveBeenCalled();
  });

  it('offers no learn for nodes that are not inputs', async () => {
    await open();
    await select('edge');
    expect(inspector().queryByRole('button', { name: 'Taste lernen' })).toBeNull();
  });

  it('lists what is open on the graph, and selects the node on click', async () => {
    await open();
    const problems = screen.getByTestId('problems');
    expect(problems.textContent).toContain('delay: Pflichteingang in ist nicht verdrahtet');
    expect(problems.textContent).toContain('not: Pflichteingang in ist nicht verdrahtet');
    await fireEvent.click(within(problems).getAllByRole('button')[0]);
    expect(inspector().getAllByText('Eingänge').length).toBeGreaterThan(0);
  });
});

describe('daemon errors', () => {
  it('marks the parameter, node and wire a rejected save names, and keeps the draft', async () => {
    const { daemon, configStore } = await open();
    await select('key');
    const input = document.getElementById('field-graphs-w-nodes-key-control') as HTMLSelectElement;
    await fireEvent.change(input, { target: { value: 'mc_click_2' } });
    (daemon.api.updateConfig as unknown as { mockRejectedValueOnce(e: unknown): void }).mockRejectedValueOnce(
      new ApiError(422, 'validation_error', 'Control „mc_click_2“ kennt keinen Port held', 'graphs.w.nodes.key.control'),
    );
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(screen.getByTestId('error-graphs.w.nodes.key.control')).toBeTruthy());
    expect(screen.getByTestId('error-graphs.w.nodes.key.control').textContent).toContain('kennt keinen Port');
    expect(node('key').classList.contains('failed')).toBe(true);
    expect(configStore.wiring.dirty('w')).toBe(true);

    (daemon.api.updateConfig as unknown as { mockRejectedValueOnce(e: unknown): void }).mockRejectedValueOnce(
      new ApiError(422, 'validation_error', 'Eingang passt nicht', 'graphs.w.wires.edge.in'),
    );
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(port('edge.in').classList.contains('failed')).toBe(true));
    expect(screen.getByTestId('wire-edge.in').classList.contains('failed')).toBe(true);
  });

  it('shows a conflict and keeps the draft', async () => {
    const { daemon, configStore } = await open();
    await select('edge');
    await fireEvent.click(screen.getByRole('button', { name: 'Löschen' }));
    daemon.externalWrite({ graphs: { w: { title: 'Anders' } } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(screen.getByTestId('config-conflict')).toBeTruthy());
    expect(configStore.wiring.dirty('w')).toBe(true);
  });
});

describe('copy and delete', () => {
  it('deletes the selection with its wires and brings it back with undo', async () => {
    const { configStore } = await open();
    await select('edge');
    await fireEvent.click(screen.getByRole('button', { name: 'Löschen' }));
    expect(model(configStore).nodes.edge).toBeUndefined();
    expect(model(configStore).wires['edge.in']).toBeUndefined();
    await fireEvent.click(screen.getByRole('button', { name: 'Rückgängig' }));
    expect(model(configStore).nodes.edge).toBeDefined();
    expect(model(configStore).wires['edge.in']).toBe('key.held');
    await fireEvent.click(screen.getByRole('button', { name: 'Wiederholen' }));
    expect(model(configStore).nodes.edge).toBeUndefined();
  });

  it('copies two wired nodes and pastes them with new ids and the wire between them', async () => {
    const { configStore } = await open();
    await select('not');
    await fireEvent.pointerDown(node('not2'), { button: 0, shiftKey: true, clientX: 1, clientY: 1 });
    await fireEvent.pointerUp(node('not2'));
    await fireEvent.click(screen.getAllByRole('button', { name: 'Kopieren' })[0]);
    await fireEvent.click(screen.getByRole('button', { name: 'Einfügen' }));
    const copy = model(configStore);
    expect(Object.keys(copy.nodes)).toEqual(expect.arrayContaining(['not3', 'not4']));
    expect(copy.wires['not4.in']).toBe('not3.out');
    expect(copy.nodes.not3.x).toBe(copy.nodes.not.x! + 40);
  });

  it('forgets undo steps after a save', async () => {
    const { configStore } = await open();
    await select('edge');
    await fireEvent.click(screen.getByRole('button', { name: 'Löschen' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(configStore.wiring.dirty('w')).toBe(false));
    expect((screen.getByRole('button', { name: 'Rückgängig' }) as HTMLButtonElement).disabled).toBe(true);
  });

  it('discards a draft with its history', async () => {
    const { configStore } = await open();
    await select('edge');
    await fireEvent.click(screen.getByRole('button', { name: 'Löschen' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    expect(model(configStore).nodes.edge).toBeDefined();
    expect(configStore.wiring.canUndo('w')).toBe(false);
  });
});

describe('view survives reload', () => {
  it('restores list mode, device filter, panels and the selected node', async () => {
    sessionStorage.setItem(
      'ma2pi.ui.v1',
      JSON.stringify({
        v: 1,
        wiring: {
          mode: 'list',
          deviceFilters: ['midicraft'],
          showPalette: false,
          showInspector: false,
          node: 'key',
        },
      }),
    );
    await open();
    expect(screen.getByRole('button', { name: 'Liste' }).getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByRole('button', { name: 'Palette' }).getAttribute('aria-pressed')).toBe('false');
    expect(screen.getByRole('button', { name: 'Inspektor' }).getAttribute('aria-pressed')).toBe(
      'false',
    );
    expect(screen.getByTestId('list-node-key').getAttribute('aria-pressed')).toBe('true');
    const filter = screen.getByTestId('wiring-device-filter');
    expect(within(filter).getByRole('button', { name: /midicraft/ }).getAttribute('aria-pressed')).toBe(
      'true',
    );
  });

  it('writes view, filter and node to sessionStorage', async () => {
    await open();
    await select('delay');
    await fireEvent.click(screen.getByRole('button', { name: 'Liste' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Palette' }));
    await fireEvent.click(
      within(screen.getByTestId('wiring-device-filter')).getByRole('button', { name: /midicraft/ }),
    );
    await waitFor(() => {
      const saved = JSON.parse(sessionStorage.getItem('ma2pi.ui.v1') ?? '{}') as {
        wiring?: { mode?: string; node?: string; deviceFilters?: string[]; showPalette?: boolean };
      };
      expect(saved.wiring?.mode).toBe('list');
      expect(saved.wiring?.node).toBe('delay');
      expect(saved.wiring?.deviceFilters).toContain('midicraft');
      expect(saved.wiring?.showPalette).toBe(false);
    });
  });

  it('drops a node that no longer exists', async () => {
    sessionStorage.setItem(
      'ma2pi.ui.v1',
      JSON.stringify({ v: 1, wiring: { mode: 'canvas', node: 'ghost' } }),
    );
    await open();
    expect(screen.queryByTestId('node-ghost')).toBeNull();
    expect(screen.getByTestId('node-key').getAttribute('aria-pressed')).toBe('false');
  });
});
