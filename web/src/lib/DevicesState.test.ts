import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

import DevicesPage from './DevicesPage.svelte';
import { ConfigStore } from './configStore.svelte';
import type { DeviceEntry } from './api';
import { baseConfig, fakeDaemon, fakeStatus, midicraft } from './testing';

const withLayout: DeviceEntry = {
  ...midicraft,
  layout: {
    profile: 'midicraft',
    columns: 2,
    rows: [
      {
        cells: [
          { label: 'K1', control: 'mc_click_1', col_span: 1, row_span: 1, color: null, row: 1, col: 1 },
          { label: 'F1', control: 'mc_fader_1', col_span: 1, row_span: 1, color: null, row: 1, col: 2 },
        ],
      },
    ],
  },
};

async function devicesTab(config = baseConfig(), devices: DeviceEntry[] = [midicraft]) {
  const live = fakeStatus();
  const daemon = fakeDaemon(config, devices);
  const configStore = new ConfigStore(daemon.api, live.status);
  const page = render(DevicesPage, { props: { api: daemon.api, store: live.status, configStore } });
  await waitFor(() => expect(configStore.loaded).toBe(true));
  return { daemon, configStore, page, ...live };
}

function deviceRow(view: { container: HTMLElement }, id: string): HTMLElement {
  const button = within(view.container).getByRole('button', { name: id });
  return button.closest('tr') as HTMLElement;
}

describe('configuration state of the devices tab', () => {
  it('shows a saved change in the list without reloading', async () => {
    const { daemon, page } = await devicesTab();
    await fireEvent.click(within(page.container).getByRole('button', { name: 'mc_click_1' }));
    await fireEvent.change(screen.getByLabelText('Aktion'), { target: { value: 'hardkey' } });
    await fireEvent.input(screen.getByLabelText('Hardkey'), { target: { value: 'GO' } });
    await fireEvent.click(screen.getByText('Speichern'));
    await waitFor(() => expect(deviceRow(page, 'mc_click_1').textContent).toContain('GO'));
    expect(daemon.api.configSnapshot).toHaveBeenCalledTimes(1);
  });

  it('removes an assignment and the list shows it gone', async () => {
    const config = baseConfig({ keys: { mc_click_1: { hardkey: 'GO' } } });
    const { daemon, page } = await devicesTab(config);
    await fireEvent.click(within(page.container).getByRole('button', { name: 'mc_click_1' }));
    await fireEvent.click(screen.getByText('Belegung entfernen'));
    await waitFor(() => expect(daemon.config().mapping.keys.mc_click_1).toBeUndefined());
    await waitFor(() => expect(deviceRow(page, 'mc_click_1').textContent).not.toContain('GO'));
  });

  it('keeps device and bank when the tab is left and opened again', async () => {
    const live = fakeStatus();
    const daemon = fakeDaemon(baseConfig(), [midicraft]);
    const configStore = new ConfigStore(daemon.api, live.status);
    const first = render(DevicesPage, { props: { api: daemon.api, store: live.status, configStore } });
    await waitFor(() => expect(configStore.loaded).toBe(true));
    await fireEvent.change(within(first.container).getByLabelText('Bank'), { target: { value: '2' } });
    first.unmount();
    const second = render(DevicesPage, { props: { api: daemon.api, store: live.status, configStore } });
    await waitFor(() =>
      expect((within(second.container).getByLabelText('Bank') as HTMLSelectElement).value).toBe('2'),
    );
  });

  it('drops the selection when the device disappears', async () => {
    const other: DeviceEntry = { ...midicraft, name: 'second', profile: 'second' };
    const { configStore, page, push } = await devicesTab(baseConfig(), [midicraft, other]);
    configStore.selectDevice('second');
    await waitFor(() => expect(within(page.container).getAllByText('second').length).toBeGreaterThan(0));
    push('status', {
      presence: {
        midicraft: { connected: true, path: '/dev/x', seen: true },
        second: { connected: false, path: null, seen: false },
      },
    });
    await waitFor(() => expect(configStore.selectedDevice).toBe('midicraft'));
    expect(within(page.container).queryByText('second')).toBeNull();
  });
});

describe('device tab on the shared model', () => {
  it('shows the bank settings of the selected bank', async () => {
    const config = baseConfig({
      device_banks: { midicraft: { bank_size: 7, '2': { ma_page: 4 } } },
    });
    const { configStore, page } = await devicesTab(config, [{ ...midicraft, bank_size: 7 }]);
    configStore.selectBank(2);
    await fireEvent.click(await within(page.container).findByRole('button', { name: 'Einstellungen' }));
    await waitFor(() =>
      expect((within(page.container).getByLabelText('MA-Page') as HTMLInputElement).value).toBe('4'),
    );
    expect((within(page.container).getByLabelText('Bankgröße') as HTMLInputElement).value).toBe('7');
    expect((within(page.container).getByLabelText('Kanal') as HTMLInputElement).value).toBe('2');
  });

  it('does not freeze an inherited encoder target of bank 2 into the bank layer', async () => {
    const config = baseConfig({ encoders: [{ id: 1, slot: 1 }], screen_encoders: { '1': 8 } });
    const { daemon, configStore, page } = await devicesTab(config);
    configStore.selectBank(2);
    await fireEvent.click(within(page.container).getByRole('button', { name: 'encoder.1' }));
    await fireEvent.click(screen.getByText('Speichern'));
    await waitFor(() => expect(daemon.patches().length).toBe(1));
    expect(daemon.config().mapping.device_banks.midicraft['2']).toBeUndefined();
    expect(daemon.config().mapping.screen_encoders).toEqual({ '1': 8 });
  });
});

describe('learn mode of the devices tab', () => {
  const learning = (view: { container: HTMLElement }) =>
    within(view.container).getByRole('switch', { name: 'Lernen' }) as HTMLInputElement;

  it('starts the learn mode, shows the session and opens the control', async () => {
    const { daemon, page, push } = await devicesTab();
    await fireEvent.click(learning(page));
    expect(daemon.api.startLearn).toHaveBeenCalledWith('any', 'midicraft');
    push('learn', { kind: 'any', status: 'active', control: null, device: 'midicraft' });
    await within(page.container).findByTestId('learn-active');

    push('learn', { kind: 'key', status: 'captured', control: 'mc_click_2', device: 'midicraft' });
    // The tab takes the control over; nothing is left to assign by hand.
    await waitFor(() =>
      expect(within(page.container).getByTestId('control-panel').textContent).toContain('mc_click_2'),
    );
    expect(daemon.patches()).toEqual([]);
  });

  it('resets on timeout and on cancel', async () => {
    const { daemon, page, push } = await devicesTab();
    push('learn', { kind: 'encoder', status: 'active', control: null, device: 'midicraft' });
    await within(page.container).findByTestId('learn-active');
    expect(learning(page).disabled).toBe(true);
    push('learn', { kind: 'encoder', status: 'timeout', control: null, device: 'midicraft' });
    await waitFor(() => expect(within(page.container).queryByTestId('learn-active')).toBeNull());
    expect(learning(page).disabled).toBe(false);

    push('learn', { kind: 'key', status: 'active', control: null, device: 'midicraft' });
    await within(page.container).findByTestId('learn-active');
    await fireEvent.click(within(page.container).getByText('Abbrechen'));
    expect(daemon.api.cancelLearn).toHaveBeenCalled();
    await waitFor(() => expect(within(page.container).queryByTestId('learn-active')).toBeNull());
    expect(learning(page).disabled).toBe(false);
    expect(daemon.patches()).toEqual([]);
  });

  it('shows a running note session of the daemon', async () => {
    const { daemon, page, push } = await devicesTab();
    const session = {
      active: true,
      device: 'midicraft',
      bank: 1,
      channel: 1,
      current: 'mc_fader_1',
      total: 2,
      index: 0,
    };
    daemon.setDeviceLearn(session);
    push('device_learn', session);
    await waitFor(() =>
      expect(within(page.container).getAllByText('mc_fader_1', { selector: 'strong' }).length).toBe(2),
    );
    expect(within(page.container).getByText('Überspringen')).toBeTruthy();
  });
});

describe('priority in the device tab', () => {
  const conflicting = () =>
    baseConfig({
      playbacks: { mc_click_1: { page: 1, executor: 1, kind: 'button', button: 1 } },
      keys: { mc_click_1: { hardkey: 'GO' } },
    });

  it('marks a playback target over a global key in the list and explains the layers', async () => {
    const { page } = await devicesTab(conflicting());
    const row = deviceRow(page, 'mc_click_1');
    expect(within(row).getByTestId('conflict-badge')).toBeTruthy();
    expect(within(row).getByTestId('conflict-explanation').textContent).toBe(
      'Playback-Ziel hat Vorrang vor der globalen Taste.',
    );
  });

  it('marks the conflict on the device surface with the explanation as tooltip', async () => {
    const { page } = await devicesTab(conflicting(), [withLayout]);
    const surface = within(page.container).getByTestId('device-surface');
    const badge = within(surface).getByTestId('conflict-badge');
    expect(badge.getAttribute('title')).toBe('Playback-Ziel hat Vorrang vor der globalen Taste.');
    expect(within(surface).getAllByTestId('conflict-badge').length).toBe(1);
  });
});
