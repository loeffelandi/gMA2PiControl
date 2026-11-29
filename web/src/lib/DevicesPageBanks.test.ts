import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import DevicesPage from './DevicesPage.svelte';
import type { ApiClient, DeviceEntry } from './api';
import { buildBankSettingsPatch } from './assignment';
import { buildBankSelectPatch } from './bankSelect';
import { schema } from './settings/fixtures';
import { StatusStore, type WebSocketLike } from './status';

const device: DeviceEntry = {
  name: 'banktest',
  backend: 'midi',
  profile: 'bank-test',
  vendor_id: 0x04d8,
  product_id: 0x1234,
  vendor_product: '04d8:1234',
  name_contains: 'Bank Test',
  detected: { path: '/dev/snd/midiC9D0' },
  layout: null,
  bank_size: 5,
  controls: {
    keys: [],
    notes: [],
    encoders: [],
    midi_encoders: [],
    values: [],
    inventory: [
      { id: 'bt_fader', kind: 'fader', label: 'Fader' },
      { id: 'bt_button', kind: 'button', label: null },
    ],
    banks: [
      { number: 1, channel: 1, notes: { '70': 'bt_fader' } },
      { number: 2, channel: 2, notes: {} },
    ],
    logical: ['bt_fader', 'bt_button'],
  },
};

const baseConfig = {
  profiles: { 'bank-test': { banks: device.controls.banks } },
  layouts: {},
  mapping: {
    keys: {},
    playbacks: {},
    modifiers: { ma: {} },
    device_banks: { banktest: { bank_size: 5 } } as Record<string, unknown>,
    bank_select: { modifier: '', assign: [] as unknown[] },
  },
};

function configWith(software: boolean, assign: unknown[] = []) {
  return {
    ...baseConfig,
    mapping: {
      ...baseConfig.mapping,
      device_banks: { banktest: { bank_size: 5, ...(software ? { software_banks: true } : {}) } },
      bank_select: { modifier: 'ma', assign },
    },
  };
}

function fakeApi(cfg: Record<string, unknown>) {
  return {
    devices: vi.fn().mockResolvedValue([device]),
    config: vi.fn().mockResolvedValue(cfg),
    configSnapshot: vi.fn().mockResolvedValue({ config: cfg, generation: 1 }),
    configSchema: vi.fn().mockResolvedValue(schema),
    updateConfig: vi.fn().mockResolvedValue({}),
    deviceLearnStatus: vi.fn().mockResolvedValue({ active: false }),
  } as unknown as ApiClient;
}

function sentPatch(api: ApiClient): any {
  const calls = vi.mocked(api.updateConfig).mock.calls;
  return calls[calls.length - 1]?.[0];
}

class FakeSocket implements WebSocketLike {
  static last: FakeSocket | null = null;
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;

  constructor(public readonly url: string) {
    FakeSocket.last = this;
  }

  close(): void {}

  emitOpen(): void {
    this.onopen?.();
  }

  emitMessage(payload: unknown): void {
    this.onmessage?.({ data: JSON.stringify(payload) });
  }
}

const liveStatus = {
  connected: true,
  authenticated: true,
  session: 1,
  queue_depth: 0,
  rate: 0,
  screen_mode: false,
  frames_sent: 0,
  last_frame_types: [],
  reconnects: 0,
  last_error: null,
  generation: 1,
  busy: false,
  banks: { banktest: { active: 2, shown: 1 } },
  activity: { devices: {}, log: [] },
};

function connected(): { store: StatusStore; socket: FakeSocket } {
  const store = new StatusStore({ factory: (url) => new FakeSocket(url), reconnectBaseMs: 10 });
  store.connect();
  const socket = FakeSocket.last!;
  socket.emitOpen();
  socket.emitMessage({ type: 'status', data: liveStatus });
  return { store, socket };
}

/** The bank settings sit behind the "Einstellungen" button of the device. */
async function openSettings(): Promise<void> {
  await fireEvent.click(await screen.findByRole('button', { name: 'Einstellungen' }));
}

describe('active bank in the live status', () => {
  it('shows the active bank beside the editor selection and follows bank events', async () => {
    const api = fakeApi(configWith(true));
    const { store, socket } = connected();
    render(DevicesPage, { props: { api, store } });

    await waitFor(() => expect(screen.getByTestId('live-bank')).toBeTruthy());
    expect(within(screen.getByTestId('live-bank')).getByTestId('bank-badge').textContent?.trim()).toBe(
      'Bank 2',
    );
    // The editor selection is a separate thing and stays on bank 1.
    expect((screen.getByLabelText('Bank') as HTMLSelectElement).value).toBe('1');

    socket.emitMessage({
      type: 'bank',
      data: { device: 'banktest', active: 4, shown: 1, source: 'graph' },
    });
    await waitFor(() =>
      expect(within(screen.getByTestId('live-bank')).getByTestId('bank-badge').textContent?.trim()).toBe(
        'Bank 4',
      ),
    );
  });

  it('shows no badge for a device without software banks', async () => {
    const api = fakeApi(configWith(false));
    const store = new StatusStore({ factory: (url) => new FakeSocket(url), reconnectBaseMs: 10 });
    store.connect();
    FakeSocket.last!.emitOpen();
    FakeSocket.last!.emitMessage({ type: 'status', data: { ...liveStatus, banks: {} } });
    render(DevicesPage, { props: { api, store } });

    await openSettings();
    await waitFor(() => expect(screen.getByText('Einstellungen speichern')).toBeTruthy());
    expect(screen.queryByTestId('bank-badge')).toBeNull();
    expect(screen.queryByTestId('live-bank')).toBeNull();
  });
});

describe('software bank editor', () => {
  it('saves software banks and the start bank with the bank settings', async () => {
    const api = fakeApi(configWith(false));
    render(DevicesPage, { props: { api } });
    await openSettings();
    await waitFor(() => expect(screen.getByLabelText('Software-Bänke')).toBeTruthy());

    expect(screen.queryByLabelText('Start-Bank')).toBeNull();
    await fireEvent.click(screen.getByLabelText('Software-Bänke'));
    await fireEvent.input(screen.getByLabelText('Start-Bank'), { target: { value: '2' } });
    await fireEvent.click(screen.getByText('Einstellungen speichern'));

    await waitFor(() => expect(api.updateConfig).toHaveBeenCalled());
    const entry = sentPatch(api).mapping.device_banks.banktest;
    expect(entry.software_banks).toBe(true);
    expect(entry.hardware_bank).toBe(2);
  });

  it('leaves the software keys out when they were not touched', async () => {
    const api = fakeApi(configWith(false));
    render(DevicesPage, { props: { api } });
    await openSettings();
    await waitFor(() => expect(screen.getByText('Einstellungen speichern')).toBeTruthy());

    await fireEvent.click(screen.getByText('Einstellungen speichern'));
    await waitFor(() => expect(api.updateConfig).toHaveBeenCalled());
    const entry = sentPatch(api).mapping.device_banks.banktest;
    expect(entry).not.toHaveProperty('software_banks');
    expect(entry).not.toHaveProperty('hardware_bank');
  });

  it('offers the bank keys only when a device uses software banks', async () => {
    const api = fakeApi(configWith(false));
    render(DevicesPage, { props: { api } });
    await openSettings();
    await waitFor(() => expect(screen.getByText('Einstellungen speichern')).toBeTruthy());
    expect(screen.queryByTestId('bank-select')).toBeNull();
  });

  it('edits and saves the keys that switch the bank', async () => {
    const api = fakeApi(configWith(true, [{ control: 'u1', device: 'banktest', bank: 1 }]));
    render(DevicesPage, { props: { api } });
    await openSettings();
    await waitFor(() => expect(screen.getByTestId('bank-select')).toBeTruthy());
    expect(screen.getAllByTestId('bank-select-row')).toHaveLength(1);

    await fireEvent.click(screen.getByText('Taste hinzufügen'));
    const rows = screen.getAllByTestId('bank-select-row');
    expect(rows).toHaveLength(2);
    await fireEvent.input(within(rows[1]).getByLabelText('Taste'), { target: { value: 'u2' } });
    await fireEvent.input(within(rows[1]).getByLabelText('Bank'), { target: { value: '2' } });
    await fireEvent.click(screen.getByText('Bank-Tasten speichern'));

    await waitFor(() => expect(api.updateConfig).toHaveBeenCalled());
    expect(sentPatch(api).mapping.bank_select).toEqual({
      modifier: 'ma',
      assign: [
        { control: 'u1', device: 'banktest', bank: 1 },
        { control: 'u2', device: 'banktest', bank: 2 },
      ],
    });
  });

  it('removes a row', async () => {
    const api = fakeApi(configWith(true, [{ control: 'u1', device: 'banktest', bank: 1 }]));
    render(DevicesPage, { props: { api } });
    await openSettings();
    await waitFor(() => expect(screen.getByTestId('bank-select')).toBeTruthy());

    await fireEvent.click(screen.getByLabelText('Zeile entfernen'));
    await fireEvent.click(screen.getByText('Bank-Tasten speichern'));
    await waitFor(() => expect(api.updateConfig).toHaveBeenCalled());
    expect(sentPatch(api).mapping.bank_select.assign).toEqual([]);
  });
});

describe('patch builders', () => {
  it('bank settings patch carries software keys only when given', () => {
    const input = { device: 'd', profile: 'p', bank: 1, bankSize: 5, channel: 1, maPage: null };
    const plain = buildBankSettingsPatch(null, input);
    expect(plain.mapping.device_banks.d).not.toHaveProperty('software_banks');
    const soft = buildBankSettingsPatch(null, { ...input, softwareBanks: true, hardwareBank: null });
    expect(soft.mapping.device_banks.d.software_banks).toBe(true);
    expect(soft.mapping.device_banks.d.hardware_bank).toBeNull();
    expect(() => buildBankSettingsPatch(null, { ...input, hardwareBank: 0 })).toThrow(/Start-Bank/);
  });

  it('bank select patch is validated with the config path', () => {
    const row = { control: 'u1', device: 'd', bank: 1 };
    expect(buildBankSelectPatch({ modifier: ' ma ', assign: [row] }).mapping.bank_select).toEqual({
      modifier: 'ma',
      assign: [row],
    });
    expect(() => buildBankSelectPatch({ modifier: '', assign: [{ ...row, control: ' ' }] })).toThrow(
      /Control fehlt/,
    );
    expect(() => buildBankSelectPatch({ modifier: '', assign: [{ ...row, bank: 0 }] })).toThrow(/Bank/);
    expect(() => buildBankSelectPatch({ modifier: '', assign: [row, row] })).toThrow(/doppelt/);
  });
});
