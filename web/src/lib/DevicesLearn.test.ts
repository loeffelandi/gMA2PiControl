import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

import DevicesPage from './DevicesPage.svelte';
import WiringPage from './WiringPage.svelte';
import { ApiError, type DeviceEntry } from './api';
import { ConfigStore } from './configStore.svelte';
import { LEARN_IDLE_MS, LEARN_RETRY_MS } from './learnMode.svelte';
import { baseConfig, fakeDaemon, fakeStatus, midicraft } from './testing';

const withLayout: DeviceEntry = {
  ...midicraft,
  layout: {
    profile: 'midicraft',
    columns: 3,
    rows: [
      {
        cells: [
          { label: 'K1', control: 'mc_click_1', col_span: 1, row_span: 1, color: null, row: 1, col: 1 },
          { label: 'K2', control: 'mc_click_2', col_span: 1, row_span: 1, color: null, row: 1, col: 2 },
          { label: 'E1', control: 'encoder.1', col_span: 1, row_span: 1, color: null, row: 1, col: 3 },
        ],
      },
    ],
  },
};

const captured = (control: string | null, kind: 'key' | 'encoder' = 'key', extra = {}) => ({
  kind,
  status: 'captured',
  control,
  device: 'midicraft',
  raw: null,
  direction: 0,
  detents: 0,
  elapsed: 0.2,
  timed_out: false,
  ...extra,
});

const unknownNote = captured(null, 'key', { note: 37, channel: 2 });

async function setup(config = baseConfig()) {
  const live = fakeStatus();
  const daemon = fakeDaemon(config, [withLayout]);
  const configStore = new ConfigStore(daemon.api, live.status);
  const view = render(DevicesPage, {
    props: { api: daemon.api, store: live.status, configStore },
  });
  await screen.findByTestId('device-surface');
  return { daemon, configStore, view, ...live };
}

const lernen = () => screen.getByRole('switch', { name: 'Lernen' }) as HTMLInputElement;
const cell = (label: string) => screen.getByText(label).closest('button')!;
const panel = () => screen.getByTestId('control-panel');

async function switchOn(daemon: { api: { startLearn: unknown } }) {
  await fireEvent.click(lernen());
  await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalled());
}

afterEach(() => {
  vi.useRealTimers();
});

describe('learn switch', () => {
  it('starts a detection of kind any for the selected device', async () => {
    const { daemon } = await setup();
    expect(lernen().checked).toBe(false);
    await fireEvent.click(lernen());
    await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalledWith('any', 'midicraft'));
    expect(lernen().checked).toBe(true);
    expect(await screen.findByTestId('learn-active')).toBeTruthy();
    // The one-off buttons are gone.
    expect(screen.queryByText('Taste erkennen')).toBeNull();
    expect(screen.queryByText('Encoder erkennen')).toBeNull();
    expect(screen.queryByText('Anlernen')).toBeNull();
  });

  it('selects, flashes and opens a known key, then starts the next session', async () => {
    const { daemon, push } = await setup();
    await switchOn(daemon);
    push('learn', captured('mc_click_2'));

    await waitFor(() => expect(panel().textContent).toContain('mc_click_2'));
    expect(cell('K2').classList.contains('selected')).toBe(true);
    expect(cell('K2').classList.contains('flash')).toBe(true);
    await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalledTimes(2));
    expect(vi.mocked(daemon.api.startLearn).mock.calls[1]).toEqual(['any', 'midicraft']);
    expect(lernen().checked).toBe(true);
    // No MA frame and no configuration change: learning only looks.
    expect(daemon.patches()).toEqual([]);
  });

  it('recognises an encoder without a preselected kind', async () => {
    const { daemon, push } = await setup();
    await switchOn(daemon);
    push('learn', captured('encoder.1', 'encoder', { direction: 1, detents: 3 }));

    await waitFor(() => expect(panel().textContent).toContain('encoder.1'));
    expect(cell('E1').classList.contains('selected')).toBe(true);
    await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalledTimes(2));
  });

  it('keeps learning across several controls', async () => {
    const { daemon, push } = await setup();
    await switchOn(daemon);
    push('learn', captured('mc_click_1'));
    await waitFor(() => expect(panel().textContent).toContain('mc_click_1'));
    await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalledTimes(2));
    push('learn', captured('mc_click_2'));
    await waitFor(() => expect(panel().textContent).toContain('mc_click_2'));
    await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalledTimes(3));
  });

  it('retries while the daemon still holds the key-up lock', async () => {
    const { daemon, push } = await setup();
    await switchOn(daemon);
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    vi.mocked(daemon.api.startLearn).mockRejectedValueOnce(
      new ApiError(409, 'learn_busy', 'Es läuft bereits eine Learn-Sitzung'),
    );
    push('learn', captured('mc_click_1'));
    await vi.advanceTimersByTimeAsync(0);
    expect(daemon.api.startLearn).toHaveBeenCalledTimes(2);
    await vi.advanceTimersByTimeAsync(LEARN_RETRY_MS + 10);
    expect(daemon.api.startLearn).toHaveBeenCalledTimes(3);
    expect(lernen().checked).toBe(true);
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('ends when the switch goes off and cancels the session', async () => {
    const { daemon } = await setup();
    await switchOn(daemon);
    await fireEvent.click(lernen());
    await waitFor(() => expect(daemon.api.cancelLearn).toHaveBeenCalledOnce());
    expect(lernen().checked).toBe(false);
    expect(screen.queryByTestId('learn-active')).toBeNull();
  });

  it('ends and cancels the session when the tab is left', async () => {
    const { daemon, view } = await setup();
    await switchOn(daemon);
    view.unmount();
    expect(daemon.api.cancelLearn).toHaveBeenCalledOnce();
  });

  it('ends after 15 seconds without input', async () => {
    const { daemon } = await setup();
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    await fireEvent.click(lernen());
    await vi.advanceTimersByTimeAsync(0);
    expect(daemon.api.startLearn).toHaveBeenCalledOnce();

    await vi.advanceTimersByTimeAsync(LEARN_IDLE_MS - 100);
    expect(lernen().checked).toBe(true);
    await vi.advanceTimersByTimeAsync(200);
    expect(lernen().checked).toBe(false);
    expect(daemon.api.cancelLearn).toHaveBeenCalledOnce();
    expect(screen.getByTestId('learn-notice').textContent).toContain('15 s');
  });

  it('ends when the daemon reports the idle timeout', async () => {
    const { daemon, push } = await setup();
    await switchOn(daemon);
    push('learn', { ...captured(null), status: 'timeout', timed_out: true, kind: 'any' });
    await waitFor(() => expect(lernen().checked).toBe(false));
    expect(screen.getByTestId('learn-notice')).toBeTruthy();
    // The session is over on the daemon's side: nothing left to cancel.
    expect(daemon.api.cancelLearn).not.toHaveBeenCalled();
    expect(daemon.api.startLearn).toHaveBeenCalledOnce();
  });

  it('restarts the idle time with every session', async () => {
    const { daemon, push } = await setup();
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
    await fireEvent.click(lernen());
    await vi.advanceTimersByTimeAsync(0);
    await vi.advanceTimersByTimeAsync(LEARN_IDLE_MS - 1000);
    push('learn', captured('mc_click_1'));
    await vi.advanceTimersByTimeAsync(0);
    expect(daemon.api.startLearn).toHaveBeenCalledTimes(2);
    await vi.advanceTimersByTimeAsync(LEARN_IDLE_MS - 1000);
    expect(lernen().checked).toBe(true);
  });

  it('ends when another device is chosen', async () => {
    const live = fakeStatus();
    const other: DeviceEntry = { ...withLayout, name: 'second', profile: 'second' };
    const daemon = fakeDaemon(baseConfig(), [withLayout, other]);
    const configStore = new ConfigStore(daemon.api, live.status);
    render(DevicesPage, { props: { api: daemon.api, store: live.status, configStore } });
    await screen.findByTestId('device-surface');
    await switchOn(daemon);
    await fireEvent.click(screen.getByRole('button', { name: /second/ }));
    await waitFor(() => expect(daemon.api.cancelLearn).toHaveBeenCalledOnce());
    expect(lernen().checked).toBe(false);
  });
});

describe('unknown note', () => {
  it('names note and channel and asks for a field', async () => {
    const { daemon, push } = await setup();
    await switchOn(daemon);
    push('learn', unknownNote);
    const hint = await screen.findByTestId('learn-unknown');
    expect(hint.textContent).toContain('Note 37 auf Kanal 2 – Feld anklicken');
    // The mode keeps listening for the next note.
    await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalledTimes(2));
  });

  it('binds the note to the field whose checkbox is ticked', async () => {
    const { daemon, push } = await setup();
    await switchOn(daemon);
    push('learn', unknownNote);
    await screen.findByTestId('learn-unknown');

    await fireEvent.click(screen.getByLabelText('mc_click_2 mitnehmen'));
    await waitFor(() =>
      expect(daemon.api.bindDeviceLearn).toHaveBeenCalledWith({
        device: 'midicraft',
        bank: 1,
        control: 'mc_click_2',
        channel: 2,
        note: 37,
      }),
    );
  });

  it('binds the note to the clicked field and saves at once', async () => {
    const { daemon, push } = await setup();
    await switchOn(daemon);
    push('learn', unknownNote);
    await screen.findByTestId('learn-unknown');

    await fireEvent.click(cell('K2'));
    await waitFor(() =>
      expect(daemon.api.bindDeviceLearn).toHaveBeenCalledWith({
        device: 'midicraft',
        bank: 1,
        control: 'mc_click_2',
        channel: 2,
        note: 37,
      }),
    );
    await waitFor(() => expect(screen.queryByTestId('learn-unknown')).toBeNull());
    // The bound field opens in the panel; the configuration was read again.
    await waitFor(() => expect(panel().textContent).toContain('mc_click_2'));
    expect(daemon.api.configSnapshot).toHaveBeenCalledTimes(2);
    expect(daemon.patches()).toEqual([]);
  });

  it('shows the daemon message for a wrong channel and keeps the note', async () => {
    const { daemon, push } = await setup();
    vi.mocked(daemon.api.bindDeviceLearn).mockRejectedValue(
      new ApiError(422, 'device_learn_failed', 'Gerät sendet auf Kanal 2, erwartet wird Kanal 1'),
    );
    await switchOn(daemon);
    push('learn', unknownNote);
    await screen.findByTestId('learn-unknown');

    await fireEvent.click(cell('K1'));
    const message = await screen.findByTestId('learn-bind-error');
    expect(message.textContent).toBe('Gerät sendet auf Kanal 2, erwartet wird Kanal 1');
    expect(screen.getByTestId('learn-unknown')).toBeTruthy();
    expect(screen.queryByTestId('control-panel')).toBeNull();
  });

  it('shows the daemon message for a note that is taken and can bind again elsewhere', async () => {
    const { daemon, push } = await setup();
    vi.mocked(daemon.api.bindDeviceLearn).mockRejectedValueOnce(
      new ApiError(
        409,
        'device_learn_conflict',
        'Note 37 ist bereits in Bank 1 dem Control mc_click_1 zugeordnet',
      ),
    );
    await switchOn(daemon);
    push('learn', unknownNote);
    await screen.findByTestId('learn-unknown');

    await fireEvent.click(cell('K2'));
    expect((await screen.findByTestId('learn-bind-error')).textContent).toBe(
      'Note 37 ist bereits in Bank 1 dem Control mc_click_1 zugeordnet',
    );

    await fireEvent.click(cell('K1'));
    await waitFor(() => expect(screen.queryByTestId('learn-bind-error')).toBeNull());
    expect(daemon.api.bindDeviceLearn).toHaveBeenCalledTimes(2);
  });

  it('drops the note on Verwerfen', async () => {
    const { daemon, push } = await setup();
    await switchOn(daemon);
    push('learn', unknownNote);
    await screen.findByTestId('learn-unknown');
    await fireEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    expect(screen.queryByTestId('learn-unknown')).toBeNull();
    await fireEvent.click(cell('K1'));
    expect(daemon.api.bindDeviceLearn).not.toHaveBeenCalled();
    await waitFor(() => expect(panel().textContent).toContain('mc_click_1'));
  });
});

describe('guided run inside the learn mode', () => {
  const session = {
    active: true,
    device: 'midicraft',
    bank: 1,
    channel: 1,
    current: 'mc_click_2',
    total: 2,
    index: 0,
    captured: [],
    paused: false,
    error: null,
  };

  async function guided() {
    const ctx = await setup();
    vi.mocked(ctx.daemon.api.startDeviceLearn).mockResolvedValue(session);
    await switchOn(ctx.daemon);
    await fireEvent.click(screen.getByRole('button', { name: 'Alle ungebundenen der Reihe nach' }));
    await waitFor(() => expect(ctx.daemon.api.startDeviceLearn).toHaveBeenCalledWith('midicraft', 1));
    return ctx;
  }

  it('is offered inside the mode only and gives the detection slot up', async () => {
    const { daemon } = await setup();
    expect(screen.queryByRole('button', { name: 'Alle ungebundenen der Reihe nach' })).toBeNull();
    await switchOn(daemon);
    await fireEvent.click(screen.getByRole('button', { name: 'Alle ungebundenen der Reihe nach' }));
    await waitFor(() => expect(daemon.api.cancelLearn).toHaveBeenCalledOnce());
    await waitFor(() => expect(daemon.api.startDeviceLearn).toHaveBeenCalledWith('midicraft', 1));
  });

  it('shows progress and calls the last button Fertig', async () => {
    const { push } = await guided();
    push('device_learn', session);
    const box = await screen.findByTestId('learn-session');
    expect(box.textContent).toContain('0 / 2');
    expect(within(box).getByRole('button', { name: 'Fertig' })).toBeTruthy();
    expect(within(box).queryByRole('button', { name: 'Speichern' })).toBeNull();
    expect(screen.getByText(/das markierte Feld/)).toBeTruthy();
    expect(cell('K2').classList.contains('active')).toBe(true);
  });

  it('finishes by itself after the last control and takes the detection up again', async () => {
    const { daemon, push } = await guided();
    push('device_learn', { ...session, current: 'mc_click_2', index: 1 });
    await screen.findByTestId('learn-session');
    expect(daemon.api.finishDeviceLearn).not.toHaveBeenCalled();

    push('device_learn', { ...session, current: null, index: 2, captured: [{ note: 61, control: 'mc_click_2' }] });
    await waitFor(() => expect(daemon.api.finishDeviceLearn).toHaveBeenCalledOnce());
    // Saved: the session is gone and the learn mode listens again.
    await waitFor(() => expect(screen.queryByTestId('learn-session')).toBeNull());
    await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalledTimes(2));
    expect(lernen().checked).toBe(true);
  });

  it('finishes once even when the status arrives twice', async () => {
    const { daemon, push } = await guided();
    const done = { ...session, current: null, index: 2 };
    vi.mocked(daemon.api.finishDeviceLearn).mockImplementation(
      () => new Promise((resolve) => setTimeout(() => resolve({}), 30)),
    );
    push('device_learn', done);
    push('device_learn', { ...done });
    await waitFor(() => expect(daemon.api.finishDeviceLearn).toHaveBeenCalled());
    await waitFor(() => expect(screen.queryByTestId('learn-session')).toBeNull());
    expect(daemon.api.finishDeviceLearn).toHaveBeenCalledOnce();
  });

  it('discards on Abbrechen and listens again', async () => {
    const { daemon, push } = await guided();
    push('device_learn', session);
    const box = await screen.findByTestId('learn-session');
    await fireEvent.click(within(box).getByRole('button', { name: 'Abbrechen' }));
    await waitFor(() => expect(daemon.api.cancelDeviceLearn).toHaveBeenCalledOnce());
    expect(daemon.api.finishDeviceLearn).not.toHaveBeenCalled();
    expect(daemon.patches()).toEqual([]);
    await waitFor(() => expect(screen.queryByTestId('learn-session')).toBeNull());
    await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalledTimes(2));
  });

  it('cancels the guided run together with the switch and with the tab', async () => {
    const first = await guided();
    first.push('device_learn', session);
    await screen.findByTestId('learn-session');
    await fireEvent.click(lernen());
    await waitFor(() => expect(first.daemon.api.cancelDeviceLearn).toHaveBeenCalledOnce());
    first.view.unmount();
    document.body.innerHTML = '';

    const second = await guided();
    second.push('device_learn', session);
    await waitFor(() => expect(second.configStore.deviceLearn?.active).toBe(true));
    second.view.unmount();
    expect(second.daemon.api.cancelDeviceLearn).toHaveBeenCalled();
    expect(second.daemon.api.finishDeviceLearn).not.toHaveBeenCalled();
  });

  it('runs again for one control from the panel', async () => {
    const { daemon } = await setup();
    vi.mocked(daemon.api.startDeviceLearn).mockResolvedValue({ ...session, current: 'mc_click_1', total: 1 });
    await fireEvent.click(cell('K1'));
    await fireEvent.click(await screen.findByRole('button', { name: 'Erneut anlernen' }));
    await waitFor(() =>
      expect(daemon.api.startDeviceLearn).toHaveBeenCalledWith('midicraft', 1, 'mc_click_1'),
    );
  });
});

describe('one session across devices and wiring', () => {
  const graph = {
    title: 'Verdrahtung',
    nodes: { key: { type: 'input.control', control: 'mc_click_1', x: 0, y: 0 } },
    wires: {},
  };

  async function both() {
    const live = fakeStatus();
    const daemon = fakeDaemon({ ...baseConfig(), graphs: { w: graph }, graph: { active: 'w' } }, [withLayout]);
    const configStore = new ConfigStore(daemon.api, live.status);
    const wiring = render(WiringPage, {
      props: { api: daemon.api, configStore, status: live.status, selected: 'w', onSelect: () => undefined },
    });
    const devices = render(DevicesPage, {
      props: { api: daemon.api, store: live.status, configStore },
    });
    await within(devices.container).findByTestId('device-surface');
    const node = await within(wiring.container).findByTestId('node-key');
    await fireEvent.pointerDown(node, { button: 0, clientX: 1, clientY: 1 });
    await fireEvent.pointerUp(node);
    return { daemon, configStore, wiring, devices, ...live };
  }

  it('locks the switch while the wiring inspector detects, and names that session', async () => {
    const { daemon, wiring, devices, push } = await both();
    const inspector = within(within(wiring.container).getByTestId('inspector'));
    await fireEvent.click(inspector.getByRole('button', { name: 'Taste lernen' }));
    push('learn', { kind: 'key', status: 'active', control: null, device: 'midicraft' });

    const lock = await within(devices.container).findByTestId('learn-locked');
    expect(lock.textContent).toContain('Control-Erkennung');
    const field = within(devices.container).getByRole('switch', { name: 'Lernen' }) as HTMLInputElement;
    expect(field.disabled).toBe(true);
    await fireEvent.click(field);
    expect(daemon.api.startLearn).toHaveBeenCalledTimes(1);

    push('learn', { kind: 'key', status: 'cancelled', control: null, device: 'midicraft' });
    await waitFor(() => expect(field.disabled).toBe(false));
  });

  it('shows the mode of the devices tab as running in the wiring and the guided run too', async () => {
    const { daemon, wiring, devices, push } = await both();
    await fireEvent.click(within(devices.container).getByRole('switch', { name: 'Lernen' }));
    await waitFor(() => expect(daemon.api.startLearn).toHaveBeenCalledWith('any', 'midicraft'));
    const inspector = within(within(wiring.container).getByTestId('inspector'));
    await waitFor(() => expect(inspector.getByTestId('learn-active')).toBeTruthy());
    // One session: the wiring cannot start a second one.
    expect((inspector.getByRole('button', { name: 'Taste lernen' }) as HTMLButtonElement).disabled).toBe(true);

    vi.mocked(daemon.api.startDeviceLearn).mockResolvedValue({
      active: true, device: 'midicraft', bank: 1, channel: 1, current: 'mc_click_2', total: 1, index: 0,
    });
    await fireEvent.click(
      within(devices.container).getByRole('button', { name: 'Alle ungebundenen der Reihe nach' }),
    );
    push('device_learn', {
      active: true, device: 'midicraft', bank: 1, channel: 1, current: 'mc_click_2', total: 1, index: 0,
    });
    const note = await inspector.findByTestId('note-learn-active');
    expect(note.textContent).toContain('midicraft');
    expect(inspector.queryByTestId('learn-active')).toBeNull();
  });
});
