import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

import DevicesPage from './DevicesPage.svelte';
import type { DeviceEntry, DeviceLayout } from './api';
import { LONG_PRESS_MS } from './selectGesture';
import { OPEN_WIRING_KEY } from './settings/wiringLink';
import { loadedStore, type FakeDaemon } from './testing';

const layout: DeviceLayout = {
  profile: 'panel',
  columns: 8,
  rows: [
    {
      cells: [
        ...['k1', 'k2', 'k3', 'k4', 'k5'].map((control, index) => ({
          label: control.toUpperCase(),
          control,
          col_span: 1,
          row_span: 1,
          color: null,
          row: 1,
          col: index + 1,
        })),
        { label: 'ENC', control: 'encoder.1', col_span: 1, row_span: 1, color: null, row: 1, col: 6 },
        { label: 'FAD', control: 'fader1', col_span: 1, row_span: 1, color: null, row: 1, col: 7 },
        { label: 'ACC', control: 'enc_abs', col_span: 1, row_span: 1, color: null, row: 1, col: 8 },
      ],
    },
  ],
};

const banks = [
  { number: 1, channel: 1, notes: { '60': 'k1', '61': 'k2', '62': 'k3', '63': 'k4', '64': 'k5' } },
  { number: 2, channel: 2, notes: { '60': 'k1' } },
];

const panelDevice: DeviceEntry = {
  name: 'panel',
  backend: 'midi',
  profile: 'panel',
  vendor_id: 1,
  product_id: 2,
  vendor_product: '0001:0002',
  name_contains: 'Panel',
  detected: { path: '/dev/snd/midiC1D0' },
  layout,
  bank_size: 5,
  controls: {
    keys: [],
    notes: [],
    encoders: [],
    midi_encoders: [],
    values: [],
    inventory: [
      ...['k1', 'k2', 'k3', 'k4', 'k5'].map((id) => ({ id, kind: 'button', label: id })),
      { id: 'encoder.1', kind: 'relative-encoder', label: 'Enc', encoder_id: 1 },
      { id: 'fader1', kind: 'fader', label: 'Fader' },
      { id: 'enc_abs', kind: 'encoder', label: 'Abs' },
    ],
    banks,
    logical: ['k1', 'k2', 'k3', 'k4', 'k5', 'encoder.1', 'fader1', 'enc_abs'],
  },
} as unknown as DeviceEntry;

// A device without a layout: its controls are listed as rows.
const listDevice: DeviceEntry = {
  ...panelDevice,
  name: 'lister',
  profile: 'lister',
  layout: null,
  controls: {
    ...panelDevice.controls,
    inventory: [
      { id: 'r1', kind: 'button', label: 'r1' },
      { id: 'r2', kind: 'button', label: 'r2' },
      { id: 'r3', kind: 'button', label: 'r3' },
    ],
    banks: [
      { number: 1, channel: 1, notes: { '60': 'r1', '61': 'r2', '62': 'r3' } },
      { number: 2, channel: 2, notes: {} },
    ],
    logical: ['r1', 'r2', 'r3'],
  },
} as unknown as DeviceEntry;

function configOf(extra: Record<string, any> = {}): Record<string, any> {
  return {
    profiles: {
      panel: { banks, led_feedback: { protocol: 'midicraft-v2' } },
      lister: { banks: listDevice.controls.banks },
    },
    midi_remote: { enabled: false },
    graphs: {},
    mapping: {
      keys: { k2: { hardkey: 'GOTO' } },
      playbacks: { k1: { page: 1, executor: 5, kind: 'button', button: 1 } },
      encoders: [{ id: 1, slot: 2 }],
      screen_encoders: {},
      modifiers: {},
      device_banks: { panel: { bank_size: 5 }, lister: { bank_size: 5 } },
    },
    ...extra,
  };
}

interface Opened {
  daemon: FakeDaemon;
  store: Awaited<ReturnType<typeof loadedStore>>['store'];
  wiring: ReturnType<typeof vi.fn>;
}

async function open(
  config: Record<string, any> = configOf(),
  devices: DeviceEntry[] = [panelDevice, listDevice],
): Promise<Opened> {
  const { store, daemon } = await loadedStore(config, { devices });
  const wiring = vi.fn();
  render(DevicesPage, {
    props: { api: daemon.api, configStore: store },
    context: new Map([[OPEN_WIRING_KEY, wiring]]),
  });
  await screen.findByTestId('device-surface');
  return { daemon, store, wiring };
}

const cell = (control: string): HTMLElement =>
  document.querySelector(`[data-control="${control}"]`) as HTMLElement;
const panel = () => screen.queryByTestId('control-panel');
const heading = () => panel()?.querySelector('h3')?.textContent?.trim() ?? null;
const selectedCells = () =>
  [...document.querySelectorAll('.surface .cell.selected')].map((node) => node.getAttribute('data-control'));

const order = (): string[] =>
  [...screen.getByTestId('selection-order').querySelectorAll('button')].map((node) =>
    (node.textContent ?? '').replace(/\s+/g, ' ').trim(),
  );

async function click(control: string, init: MouseEventInit = {}): Promise<void> {
  await fireEvent.click(cell(control), init);
}

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe('selection', () => {
  it('shows a hint instead of a panel while nothing is selected', async () => {
    await open();
    expect(panel()).toBeNull();
    expect(screen.getByTestId('panel-hint').textContent).toContain('Ein Klick auf ein Control');
  });

  it('selects exactly one control with a click', async () => {
    await open();
    await click('k1');
    expect(selectedCells()).toEqual(['k1']);
    expect(heading()).toBe('k1 · Bank 1');
    await click('k2');
    expect(selectedCells()).toEqual(['k2']);
    expect(heading()).toBe('k2 · Bank 1');
    expect(screen.queryByTestId('panel-hint')).toBeNull();
  });

  it('extends the selection with Shift and Ctrl-click in click order, and takes one out again', async () => {
    await open();
    await click('k3');
    await click('k1', { shiftKey: true });
    await click('k2', { ctrlKey: true });
    expect(heading()).toBe('3 Controls · Bank 1');
    expect(order()).toEqual(['1. k3 ×', '2. k1 ×', '3. k2 ×']);
    await click('k1', { shiftKey: true });
    expect(order()).toEqual(['1. k3 ×', '2. k2 ×']);
  });

  it('selects on right-click without the browser menu', async () => {
    await open();
    const event = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, button: 2 });
    cell('k2').dispatchEvent(event);
    expect(event.defaultPrevented).toBe(true);
    await waitFor(() => expect(heading()).toBe('k2 · Bank 1'));
    // inside a selection the right-click acts on it instead of narrowing it down
    await click('k1', { shiftKey: true });
    cell('k2').dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, button: 2 }));
    await waitFor(() => expect(heading()).toBe('2 Controls · Bank 1'));
  });

  it('selects on a long press', async () => {
    await open();
    vi.useFakeTimers();
    cell('k3').dispatchEvent(new MouseEvent('pointerdown', { bubbles: true, cancelable: true, button: 0 }));
    vi.advanceTimersByTime(LONG_PRESS_MS + 10);
    cell('k3').dispatchEvent(new MouseEvent('pointerup', { bubbles: true, cancelable: true, button: 0 }));
    vi.useRealTimers();
    await waitFor(() => expect(heading()).toBe('k3 · Bank 1'));
  });

  it('selects in the list the same way', async () => {
    await open();
    await fireEvent.click(screen.getByText('lister'));
    const row = (id: string) => document.querySelector(`tr[data-control="${id}"]`) as HTMLElement;
    await waitFor(() => expect(row('r1')).toBeTruthy());

    await fireEvent.click(row('r1'));
    expect(heading()).toBe('r1 · Bank 1');
    await fireEvent.click(row('r3'), { shiftKey: true });
    await fireEvent.click(row('r2'), { ctrlKey: true });
    expect(order()).toEqual(['1. r1 ×', '2. r3 ×', '3. r2 ×']);
    expect([...document.querySelectorAll('tr.selected')].map((node) => node.getAttribute('data-control'))).toEqual([
      'r1',
      'r2',
      'r3',
    ]);

    const menu = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, button: 2 });
    row('r2').dispatchEvent(menu);
    expect(menu.defaultPrevented).toBe(true);

    await fireEvent.click(row('r3'));
    expect(heading()).toBe('r3 · Bank 1');
  });

  it('empties the selection when the device changes', async () => {
    await open();
    await click('k1');
    await click('k2', { shiftKey: true });
    expect(panel()).toBeTruthy();
    await fireEvent.click(screen.getByText('lister'));
    await waitFor(() => expect(panel()).toBeNull());
    await fireEvent.click(screen.getByText('panel'));
    await screen.findByTestId('device-surface');
    expect(panel()).toBeNull();
    expect(selectedCells()).toEqual([]);
  });

  it('empties the selection when the bank changes', async () => {
    await open();
    await click('k1');
    expect(panel()).toBeTruthy();
    await fireEvent.change(screen.getByLabelText('Bank'), { target: { value: '2' } });
    await waitFor(() => expect(panel()).toBeNull());
    expect(selectedCells()).toEqual([]);
  });

  it('brings the panel into view when something is selected', async () => {
    const scroll = vi.fn();
    HTMLElement.prototype.scrollIntoView = scroll;
    await open();
    await click('k1');
    await waitFor(() => expect(scroll).toHaveBeenCalled());
    expect(scroll.mock.contexts.some((node) => (node as HTMLElement).dataset.testid === 'control-panel')).toBe(
      true,
    );
  });
});

const pick = (control: string): HTMLInputElement =>
  screen.getByLabelText(`${control} mitnehmen`) as HTMLInputElement;
const bar = () => screen.queryByTestId('selection-bar');

describe('checkboxes and the selection bar', () => {
  it('keeps plain clicks as single selection and shows no bar for an empty selection', async () => {
    await open();
    expect(bar()).toBeNull();
    await click('k1');
    await click('k2');
    expect(selectedCells()).toEqual(['k2']);
    expect(screen.getByTestId('selection-count').textContent).toBe('1 ausgewählt');
    expect(screen.queryByTestId('selection-order')).toBeNull();
  });

  it('adds controls in click order with the checkboxes, also from an empty selection', async () => {
    await open();
    await fireEvent.click(pick('k3'));
    expect(heading()).toBe('k3 · Bank 1');
    await fireEvent.click(pick('k1'));
    await fireEvent.click(pick('k2'));
    expect(heading()).toBe('3 Controls · Bank 1');
    expect(order()).toEqual(['1. k3 ×', '2. k1 ×', '3. k2 ×']);
    expect(screen.getByTestId('selection-count').textContent).toBe('3 ausgewählt');
    expect(selectedCells()).toEqual(['k1', 'k2', 'k3']);
    expect(pick('k1').checked).toBe(true);
    expect(pick('k4').checked).toBe(false);
  });

  it('does not select the cell a second time, and a plain click still replaces the picks', async () => {
    await open();
    await click('k1');
    await fireEvent.click(pick('k2'));
    expect(order()).toEqual(['1. k1 ×', '2. k2 ×']);
    await click('k4');
    expect(selectedCells()).toEqual(['k4']);
    expect(pick('k2').checked).toBe(false);
  });

  it('takes a control out with its checkbox and with its chip', async () => {
    await open();
    await fireEvent.click(pick('k1'));
    await fireEvent.click(pick('k2'));
    await fireEvent.click(pick('k3'));
    await fireEvent.click(pick('k2'));
    expect(order()).toEqual(['1. k1 ×', '2. k3 ×']);
    await fireEvent.click(within(screen.getByTestId('selection-order')).getByText('1. k1 ×'));
    expect(selectedCells()).toEqual(['k3']);
    expect(pick('k1').checked).toBe(false);
  });

  it('empties the selection with "Auswahl leeren"', async () => {
    await open();
    await fireEvent.click(pick('k1'));
    await fireEvent.click(pick('k2'));
    await fireEvent.click(screen.getByText('Auswahl leeren'));
    expect(panel()).toBeNull();
    expect(bar()).toBeNull();
    expect(selectedCells()).toEqual([]);
    expect(screen.getByTestId('panel-hint').textContent).toContain('Haken');
  });

  it('assigns the picked controls stepwise in click order', async () => {
    const { daemon } = await open();
    await fireEvent.click(pick('k2'));
    await fireEvent.click(pick('k1'));
    expect(heading()).toBe('2 Controls · Bank 1');
    expect(screen.getByLabelText('Aktion')).toBeTruthy();
    expect(daemon.patches()).toEqual([]);
  });

  it('asks about an unsaved draft before a toggle and keeps the box as it was', async () => {
    await open();
    await click('k3');
    await fireEvent.change(screen.getByLabelText('Aktion'), { target: { value: 'command' } });
    await fireEvent.input(screen.getByLabelText('Command'), { target: { value: 'Go+' } });

    await fireEvent.click(pick('k1'));
    expect(screen.getByTestId('confirm-switch')).toBeTruthy();
    expect(heading()).toBe('k3 · Bank 1');
    await waitFor(() => expect(pick('k1').checked).toBe(false));

    await fireEvent.click(screen.getByText('Verwerfen und wechseln'));
    expect(order()).toEqual(['1. k3 ×', '2. k1 ×']);
    expect(pick('k1').checked).toBe(true);
  });

  it('asks before "Auswahl leeren" drops a draft', async () => {
    await open();
    await click('k3');
    await fireEvent.change(screen.getByLabelText('Aktion'), { target: { value: 'command' } });
    await fireEvent.input(screen.getByLabelText('Command'), { target: { value: 'Go+' } });
    await fireEvent.click(screen.getByText('Auswahl leeren'));
    expect(screen.getByTestId('confirm-switch')).toBeTruthy();
    expect(heading()).toBe('k3 · Bank 1');
    await fireEvent.click(screen.getByText('Verwerfen und wechseln'));
    expect(panel()).toBeNull();
  });
});

describe('checkboxes in the list', () => {
  const row = (id: string) => document.querySelector(`tr[data-control="${id}"]`) as HTMLElement;
  const all = () => screen.getByTestId('pick-all') as HTMLInputElement;

  async function openList(): Promise<Opened> {
    const opened = await open();
    await fireEvent.click(screen.getByText('lister'));
    await waitFor(() => expect(row('r1')).toBeTruthy());
    return opened;
  }

  it('picks rows without the row click selecting them', async () => {
    await openList();
    await fireEvent.click(pick('r2'));
    await fireEvent.click(pick('r1'));
    expect(order()).toEqual(['1. r2 ×', '2. r1 ×']);
    expect(row('r3').classList.contains('selected')).toBe(false);
    // a click on the row itself replaces the picks
    await fireEvent.click(row('r3'));
    expect(heading()).toBe('r3 · Bank 1');
    expect(pick('r1').checked).toBe(false);
  });

  it('a right-click or long press on the checkbox does not select the row', async () => {
    await openList();
    const menu = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, button: 2 });
    pick('r2').dispatchEvent(menu);
    expect(panel()).toBeNull();
    expect(row('r2').classList.contains('selected')).toBe(false);
  });

  it('the header checkbox picks all rows, keeps the click order and clears again', async () => {
    await openList();
    expect(all().checked).toBe(false);
    await fireEvent.click(pick('r3'));
    expect(all().checked).toBe(false);
    expect(all().indeterminate).toBe(true);

    await fireEvent.click(all());
    await waitFor(() => expect(all().checked).toBe(true));
    expect(order()).toEqual(['1. r3 ×', '2. r1 ×', '3. r2 ×']);
    expect(all().indeterminate).toBe(false);

    await fireEvent.click(all());
    await waitFor(() => expect(panel()).toBeNull());
    expect(all().checked).toBe(false);
  });
});

describe('the panel', () => {
  it('says what an executor control does', async () => {
    await open();
    await click('k1');
    expect(screen.getByTestId('control-sentence').textContent).toBe(
      'Drücken: Executor 5, Taste 1, Page 1 · geerbt (global)',
    );
  });

  it('says what a hardkey control does', async () => {
    await open();
    await click('k2');
    expect(screen.getByTestId('control-sentence').textContent).toBe('Drücken: Hardkey GOTO · geerbt (global)');
  });

  it('says what an encoder does', async () => {
    await open();
    await click('encoder.1');
    expect(screen.getByTestId('control-sentence').textContent).toBe('Drehen: Attribut-Slot 2 · geerbt (global)');
  });

  it('says a free control is not assigned and offers the actions', async () => {
    await open();
    await click('k3');
    expect(screen.getByTestId('control-sentence').textContent).toBe('Nicht belegt');
    const actions = Array.from((screen.getByLabelText('Aktion') as HTMLSelectElement).options).map(
      (option) => option.value,
    );
    expect(actions).toEqual(expect.arrayContaining(['hardkey', 'command', 'executor']));
  });

  it('offers the tabs Control and Feedback', async () => {
    await open();
    await click('k1');
    const tabs = within(screen.getByRole('tablist')).getAllByRole('tab');
    expect(tabs.map((tab) => tab.textContent?.trim())).toEqual(['Control', 'Feedback']);
    expect(tabs[0].getAttribute('aria-selected')).toBe('true');
  });

  it('has no modal dialog: the form sits in the panel', async () => {
    await open();
    await click('k3');
    expect(document.querySelector('dialog')).toBeNull();
    expect(within(screen.getByTestId('control-panel')).getByLabelText('Aktion')).toBeTruthy();
  });

  it('keeps the draft when the tab is switched there and back', async () => {
    await open();
    await click('k3');
    await fireEvent.change(screen.getByLabelText('Aktion'), { target: { value: 'command' } });
    await fireEvent.input(screen.getByLabelText('Command'), { target: { value: 'Go+' } });
    await fireEvent.click(screen.getByRole('tab', { name: 'Feedback' }));
    await fireEvent.click(screen.getByRole('tab', { name: 'Control' }));
    expect((screen.getByLabelText('Command') as HTMLInputElement).value).toBe('Go+');
  });

  it('saves the assignment as one patch', async () => {
    const { daemon } = await open();
    await click('k3');
    await fireEvent.change(screen.getByLabelText('Aktion'), { target: { value: 'hardkey' } });
    await fireEvent.input(screen.getByLabelText('Hardkey'), { target: { value: 'GO' } });
    await fireEvent.change(screen.getByLabelText('Geltungsbereich'), { target: { value: 'bank' } });
    await fireEvent.click(screen.getByText('Speichern'));
    await waitFor(() => expect(daemon.patches().length).toBe(1));
    expect(JSON.stringify(daemon.patches()[0])).toContain('"GO"');
  });

  it('stays open after saving and shows the new assignment', async () => {
    const { daemon } = await open();
    await click('k3');
    await fireEvent.change(screen.getByLabelText('Aktion'), { target: { value: 'command' } });
    await fireEvent.input(screen.getByLabelText('Command'), { target: { value: 'Go+' } });
    await fireEvent.click(screen.getByText('Speichern'));
    await waitFor(() => expect(daemon.patches().length).toBe(1));
    await waitFor(() =>
      expect(screen.getByTestId('control-sentence').textContent).toBe('Drücken: Command „Go+“ · geerbt (global)'),
    );
    expect(heading()).toBe('k3 · Bank 1');
  });

  it('drops the draft with "Verwerfen"', async () => {
    const { daemon } = await open();
    await click('k3');
    await fireEvent.change(screen.getByLabelText('Aktion'), { target: { value: 'command' } });
    await fireEvent.input(screen.getByLabelText('Command'), { target: { value: 'Go+' } });
    await fireEvent.click(screen.getByText('Verwerfen'));
    expect((screen.getByLabelText('Aktion') as HTMLSelectElement).value).toBe('executor');
    expect(daemon.patches()).toEqual([]);
  });
});

describe('changing the selection with an unsaved draft', () => {
  async function dirtyOnK3(): Promise<Opened> {
    const opened = await open();
    await click('k3');
    await fireEvent.change(screen.getByLabelText('Aktion'), { target: { value: 'command' } });
    await fireEvent.input(screen.getByLabelText('Command'), { target: { value: 'Go+' } });
    return opened;
  }

  it('does not ask while the panel is untouched', async () => {
    await open();
    await click('k3');
    await click('k1');
    expect(screen.queryByTestId('confirm-switch')).toBeNull();
    expect(heading()).toBe('k1 · Bank 1');
  });

  it('asks first, and "Weiter bearbeiten" keeps control and draft', async () => {
    await dirtyOnK3();
    await click('k1');
    expect(screen.getByTestId('confirm-switch')).toBeTruthy();
    expect(heading()).toBe('k3 · Bank 1');
    await fireEvent.click(screen.getByText('Weiter bearbeiten'));
    expect(screen.queryByTestId('confirm-switch')).toBeNull();
    expect(heading()).toBe('k3 · Bank 1');
    expect((screen.getByLabelText('Command') as HTMLInputElement).value).toBe('Go+');
  });

  it('switches and drops the draft after "Verwerfen und wechseln"', async () => {
    const { daemon } = await dirtyOnK3();
    await click('k1');
    await fireEvent.click(screen.getByText('Verwerfen und wechseln'));
    expect(heading()).toBe('k1 · Bank 1');
    expect(screen.queryByTestId('confirm-switch')).toBeNull();
    await click('k3');
    expect((screen.getByLabelText('Aktion') as HTMLSelectElement).value).toBe('executor');
    expect(daemon.patches()).toEqual([]);
  });

  it('asks before the bank changes and keeps showing the open bank meanwhile', async () => {
    await dirtyOnK3();
    const select = screen.getByLabelText('Bank') as HTMLSelectElement;
    await fireEvent.change(select, { target: { value: '2' } });
    expect(screen.getByTestId('confirm-switch')).toBeTruthy();
    expect(select.value).toBe('1');
    await fireEvent.click(screen.getByText('Verwerfen und wechseln'));
    await waitFor(() => expect(panel()).toBeNull());
    expect((screen.getByLabelText('Bank') as HTMLSelectElement).value).toBe('2');
  });

  it('asks before another device opens', async () => {
    await dirtyOnK3();
    await fireEvent.click(screen.getByText('lister'));
    expect(screen.getByTestId('confirm-switch')).toBeTruthy();
    expect(heading()).toBe('k3 · Bank 1');
  });
});

describe('distributed assignment', () => {
  it('gives five selected buttons the executors 1 to 5 in click order', async () => {
    const { daemon } = await open(
      configOf({ mapping: { ...configOf().mapping, keys: {}, playbacks: {} } }),
    );
    for (const [index, control] of ['k5', 'k4', 'k3', 'k2', 'k1'].entries()) {
      await click(control, index === 0 ? {} : { shiftKey: true });
    }
    expect(screen.getByTestId('control-sentence').textContent).toContain('5 Controls ausgewählt');
    expect(screen.getByText('Vorschau: 1, 2, 3, 4, 5')).toBeTruthy();
    await fireEvent.click(screen.getByText('Speichern'));
    await waitFor(() => expect(daemon.patches().length).toBe(1));
    const playbacks = daemon.config().mapping.playbacks;
    expect(
      ['k5', 'k4', 'k3', 'k2', 'k1'].map((control) => playbacks[control].executor),
    ).toEqual([1, 2, 3, 4, 5]);
  });

  it('steps by the given width', async () => {
    await open(configOf({ mapping: { ...configOf().mapping, keys: {}, playbacks: {} } }));
    await click('k1');
    await click('k2', { shiftKey: true });
    await click('k3', { shiftKey: true });
    await fireEvent.input(screen.getByLabelText('Executor'), { target: { value: '10' } });
    await fireEvent.input(screen.getByLabelText('Schrittweite'), { target: { value: '5' } });
    expect(screen.getByText('Vorschau: 10, 15, 20')).toBeTruthy();
  });
});

describe('settings of a group in the Control tab', () => {
  const group = (id: string) => screen.queryByTestId(id);

  it('shows resolution and acceleration of all attribute encoders, folded and labelled', async () => {
    await open();
    await click('encoder.1');
    const box = screen.getByTestId('group-attribute-encoders');
    expect(box.tagName).toBe('DETAILS');
    expect((box as HTMLDetailsElement).open).toBe(false);
    expect(
      within(box).getByText('Gilt für alle Attribut-Encoder: Auflösung und Beschleunigung'),
    ).toBeTruthy();
    expect(within(box).getByTestId('section-mapping.resolution')).toBeTruthy();
    expect(within(box).getByTestId('section-mapping.acceleration')).toBeTruthy();
    expect(group('group-value-acceleration')).toBeNull();
  });

  it('writes the curve to mapping.encoder_acceleration.curve', async () => {
    const { daemon } = await open();
    await click('encoder.1');
    const box = screen.getByTestId('group-attribute-encoders');
    await fireEvent.change(within(box).getByLabelText('Beschleunigungskurve'), {
      target: { value: 'exponential' },
    });
    await fireEvent.click(within(box).getByRole('button', { name: 'Speichern' }));
    await waitFor(() =>
      expect(daemon.patches()).toEqual([{ mapping: { encoder_acceleration: { curve: 'exponential' } } }]),
    );
  });

  it('shows the value acceleration for an accelerated value encoder only', async () => {
    const mapping = {
      ...configOf().mapping,
      playbacks: {
        enc_abs: { page: 1, executor: 3, kind: 'fader', accelerated: true },
      },
    };
    await open(configOf({ mapping }));
    await click('enc_abs');
    const box = screen.getByTestId('group-value-acceleration');
    expect(
      within(box).getByText('Gilt für alle beschleunigten Wert-Encoder: Beschleunigung'),
    ).toBeTruthy();
    expect(within(box).getByTestId('section-mapping.value_acceleration')).toBeTruthy();
    expect(group('group-attribute-encoders')).toBeNull();
  });

  it('shows no value acceleration for a plain fader', async () => {
    const mapping = {
      ...configOf().mapping,
      playbacks: { fader1: { page: 1, executor: 3, kind: 'fader' } },
    };
    await open(configOf({ mapping }));
    await click('fader1');
    expect(group('group-value-acceleration')).toBeNull();
    expect(group('group-attribute-encoders')).toBeNull();
  });

  it('shows no encoder settings for a key', async () => {
    await open();
    await click('k2');
    expect(group('group-attribute-encoders')).toBeNull();
    expect(group('group-value-acceleration')).toBeNull();
    expect(screen.queryByTestId('settings-control-encoders')).toBeNull();
    expect(screen.queryByText(/Beschleunigungskurve/)).toBeNull();
  });
});

describe('the Feedback tab', () => {
  const asl: DeviceEntry = {
    ...panelDevice,
    name: 'asl',
    profile: 'asl',
    layout: {
      profile: 'asl',
      columns: 2,
      rows: [
        {
          cells: [
            { label: 'NIP', control: 'nipple_key', col_span: 1, row_span: 1, color: null, row: 1, col: 1 },
            { label: 'FRE', control: 'plain_key', col_span: 1, row_span: 1, color: null, row: 1, col: 2 },
          ],
        },
      ],
    },
    controls: {
      ...panelDevice.controls,
      inventory: [
        { id: 'nipple_key', kind: 'button', label: 'Nipple' },
        { id: 'plain_key', kind: 'button', label: 'Frei' },
      ],
      banks: [{ number: 1, channel: 1, notes: { '11': 'nipple_key' } }],
      logical: ['nipple_key', 'plain_key'],
    },
  } as unknown as DeviceEntry;

  const standardGraph = {
    active: true,
    notes: [],
    graph: {
      nodes: { led_nipple: { type: 'led.set', device: 'asl', note: 11 } },
      wires: {},
    },
    settings: {},
  };

  function aslConfig(extra: Record<string, any> = {}): Record<string, any> {
    return {
      ...configOf(),
      profiles: { ...configOf().profiles, asl: { banks: asl.controls.banks } },
      ...extra,
    };
  }

  async function openFeedback(
    config: Record<string, any>,
    control: string,
    options: { devices?: DeviceEntry[]; standard?: Record<string, any> } = {},
  ): Promise<Opened> {
    const opened = await open(config, options.devices ?? [asl, panelDevice]);
    if (options.standard) opened.daemon.setStandard(options.standard);
    // The page reads the standard graph when the tab opens.
    await click(control);
    await fireEvent.click(screen.getByRole('tab', { name: 'Feedback' }));
    await screen.findByTestId('control-feedback');
    return opened;
  }

  it('says an executor control shows the state of its executor, with the scope of the fields', async () => {
    await openFeedback(configOf({ feedback: { enabled: true } }), 'k1', { devices: [panelDevice] });
    const origin = await screen.findByTestId('led-origin-executor');
    expect(origin.textContent).toContain('Die LED zeigt den Zustand von Executor 5 (Page 1).');
    const fields = screen.getByTestId('settings-control-feedback');
    expect(within(fields).getByLabelText('Aus-Zustand')).toBeTruthy();
    expect(within(fields).getByLabelText('Ersatzfarbe')).toBeTruthy();
    expect(fields.textContent).toContain('Gilt für alle Tasten von panel');
    expect(fields.textContent).toContain('Profil „panel“');
  });

  it('says so when the executor feedback is switched off', async () => {
    await openFeedback(configOf({ feedback: { enabled: false } }), 'k1', { devices: [panelDevice] });
    const origin = await screen.findByTestId('led-origin-executor');
    expect(origin.textContent).toContain('Das Executor-Feedback ist ausgeschaltet');
  });

  it('sends a changed executor-feedback field through the shared write path', async () => {
    const { daemon } = await openFeedback(configOf({ feedback: { enabled: true } }), 'k1', {
      devices: [panelDevice],
    });
    const fields = screen.getByTestId('settings-control-feedback');
    await fireEvent.change(within(fields).getByLabelText('Aus-Zustand'), { target: { value: 'off' } });
    await fireEvent.click(within(fields).getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ feedback: { off_state: 'off' } }]));
  });

  it('names the LED node of the standard scenarios and links to it in the wiring', async () => {
    const { wiring } = await openFeedback(aslConfig(), 'nipple_key', {
      standard: standardGraph,
    });
    const origin = await screen.findByTestId('led-origin-graph');
    expect(origin.textContent).toContain('Die Nipple-LED der eingebauten Standard-Logik leuchtet, solange die Taste gedrückt ist.');
    await fireEvent.click(within(origin).getByTestId('open-led-node'));
    expect(wiring).toHaveBeenCalledWith('standard', 'led_nipple');
  });

  it('names the LED node of an enabled graph and links to it', async () => {
    const config = aslConfig({
      graph: { standard_scenarios: 'off' },
      graphs: {
        lichter: {
          title: 'Lichter',
          enabled: true,
          nodes: { nip: { type: 'led.set', device: 'asl', note: 11 } },
          wires: {},
        },
      },
    });
    const { wiring } = await openFeedback(config, 'nipple_key', { standard: standardGraph });
    const origin = await screen.findByTestId('led-origin-graph');
    expect(origin.textContent).toContain('Graphen „Lichter“');
    // the standard scenarios are off: their node no longer drives the LED
    expect(screen.getAllByTestId('led-origin-graph')).toHaveLength(1);
    await fireEvent.click(within(origin).getByTestId('open-led-node'));
    expect(wiring).toHaveBeenCalledWith('lichter', 'nip');
  });

  it('ignores the LED node of a disabled graph', async () => {
    const config = aslConfig({
      graphs: {
        aus: {
          enabled: false,
          nodes: { nip: { type: 'led.set', device: 'asl', note: 11 } },
          wires: {},
        },
      },
    });
    await openFeedback(config, 'nipple_key');
    expect(screen.getByTestId('led-origin-none')).toBeTruthy();
    expect(screen.queryByTestId('led-origin-graph')).toBeNull();
  });

  it('says there is no feedback for a control without a LED', async () => {
    await openFeedback(aslConfig(), 'plain_key', { standard: standardGraph });
    expect(screen.getByTestId('led-origin-none').textContent).toContain(
      'Dieses Control hat keine Rückmeldung.',
    );
    expect(screen.queryByTestId('open-led-node')).toBeNull();
  });

  it('claims no feedback when the standard graph cannot be read', async () => {
    const { store, daemon } = await loadedStore(aslConfig(), { devices: [asl] });
    vi.mocked(daemon.api.graphStandard).mockRejectedValue(new Error('offline'));
    render(DevicesPage, { props: { api: daemon.api, configStore: store } });
    await screen.findByTestId('device-surface');
    await click('nipple_key');
    await fireEvent.click(screen.getByRole('tab', { name: 'Feedback' }));
    expect(await screen.findByTestId('led-origin-none')).toBeTruthy();
  });

  it('works with a daemon that cannot report the standard graph', async () => {
    const { store, daemon } = await loadedStore(configOf(), { devices: [panelDevice] });
    (daemon.api as unknown as { graphStandard?: unknown }).graphStandard = undefined;
    render(DevicesPage, { props: { api: daemon.api, configStore: store } });
    await screen.findByTestId('device-surface');
    await click('k3');
    await fireEvent.click(screen.getByRole('tab', { name: 'Feedback' }));
    expect(await screen.findByTestId('led-origin-none')).toBeTruthy();
  });
});

describe('opened from another tab', () => {
  it('selects the control a link names and reports it taken over', async () => {
    const { store, daemon } = await loadedStore(configOf(), { devices: [panelDevice, listDevice] });
    const onFocused = vi.fn();
    render(DevicesPage, {
      props: { api: daemon.api, configStore: store, focusControl: 'k2', onFocused },
    });
    await screen.findByTestId('device-surface');
    await waitFor(() => expect(heading()).toBe('k2 · Bank 1'));
    expect(selectedCells()).toEqual(['k2']);
    expect(onFocused).toHaveBeenCalled();
  });

  it('gives up on a control the device does not have', async () => {
    const { store, daemon } = await loadedStore(configOf(), { devices: [panelDevice] });
    const onFocused = vi.fn();
    render(DevicesPage, {
      props: { api: daemon.api, configStore: store, focusControl: 'gone', onFocused },
    });
    await screen.findByTestId('device-surface');
    await waitFor(() => expect(onFocused).toHaveBeenCalled());
    expect(panel()).toBeNull();
  });
});

describe('surface and list', () => {
  const toggle = () => screen.queryByRole('group', { name: 'Ansicht' });
  const surfaceButton = () => screen.getByRole('button', { name: 'Fläche' });
  const listButton = () => screen.getByRole('button', { name: 'Liste' });
  const row = (id: string) => document.querySelector(`tr[data-control="${id}"]`) as HTMLElement;

  it('offers the toggle for a device with a layout, opening as surface', async () => {
    await open();
    expect(toggle()).toBeTruthy();
    expect(surfaceButton().getAttribute('aria-pressed')).toBe('true');
    expect(listButton().getAttribute('aria-pressed')).toBe('false');
    expect(screen.getByTestId('device-surface')).toBeTruthy();
    expect(screen.queryByTestId('control-list')).toBeNull();
  });

  it('switches between surface and list, keeping the selection', async () => {
    await open();
    await click('k1');
    await fireEvent.click(listButton());
    expect(screen.queryByTestId('device-surface')).toBeNull();
    expect(screen.getByTestId('control-list')).toBeTruthy();
    expect(listButton().getAttribute('aria-pressed')).toBe('true');
    expect(row('k1').classList.contains('selected')).toBe(true);
    expect(heading()).toBe('k1 · Bank 1');

    await fireEvent.click(surfaceButton());
    expect(screen.getByTestId('device-surface')).toBeTruthy();
    expect(screen.queryByTestId('control-list')).toBeNull();
    expect(selectedCells()).toEqual(['k1']);
  });

  it('remembers the choice per device', async () => {
    await open();
    await fireEvent.click(listButton());
    await fireEvent.click(screen.getByText('lister'));
    await waitFor(() => expect(row('r1')).toBeTruthy());
    await fireEvent.click(screen.getByText('panel'));
    expect(await screen.findByTestId('control-list')).toBeTruthy();
    expect(screen.queryByTestId('device-surface')).toBeNull();
  });

  it('has no toggle for a device without a layout, which shows the list', async () => {
    await open();
    await fireEvent.click(screen.getByText('lister'));
    await waitFor(() => expect(row('r1')).toBeTruthy());
    expect(toggle()).toBeNull();
    expect(screen.queryByRole('button', { name: 'Fläche' })).toBeNull();
    expect(screen.queryByTestId('device-surface')).toBeNull();
  });

  it('lists the origin and says when a control is not bound in the bank', async () => {
    await open();
    await fireEvent.click(listButton());
    // k1 is a global executor entry, bound in bank 1.
    expect(row('k1').textContent).toContain('Exec 5');
    expect(row('k1').textContent).toContain('global');
    expect(row('k1').textContent).not.toContain('in dieser Bank nicht gebunden');

    await fireEvent.change(screen.getByLabelText('Bank'), { target: { value: '2' } });
    await waitFor(() => expect(row('k2').textContent).toContain('in dieser Bank nicht gebunden'));
    expect(row('k1').textContent).not.toContain('in dieser Bank nicht gebunden');
    // An encoder has no note to bind.
    expect(row('encoder.1').textContent).not.toContain('in dieser Bank nicht gebunden');
  });

  it('saves the same patch whether the control was picked in the list or on the surface', async () => {
    const steps = async (): Promise<void> => {
      await fireEvent.change(screen.getByLabelText('Aktion'), { target: { value: 'hardkey' } });
      await fireEvent.input(screen.getByLabelText('Hardkey'), { target: { value: 'GO' } });
      await fireEvent.change(screen.getByLabelText('Geltungsbereich'), { target: { value: 'bank' } });
      await fireEvent.click(screen.getByText('Speichern'));
    };

    const onSurface = await open();
    await click('k3');
    await steps();
    await waitFor(() => expect(onSurface.daemon.patches().length).toBe(1));

    document.body.innerHTML = '';
    const inList = await open();
    await fireEvent.click(listButton());
    await fireEvent.click(row('k3'));
    expect(heading()).toBe('k3 · Bank 1');
    await steps();
    await waitFor(() => expect(inList.daemon.patches().length).toBe(1));

    expect(inList.daemon.patches()).toEqual(onSurface.daemon.patches());
    expect(JSON.stringify(inList.daemon.patches()[0])).toContain('"GO"');
  });
});
