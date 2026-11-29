import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import DevicesPage from './DevicesPage.svelte';
import type { DeviceEntry } from './api';
import { schema } from './settings/fixtures';
import { groupsOf } from './settings/layout';
import { OPEN_WIRING_KEY } from './settings/wiringLink';
import { baseConfig, loadedStore, midicraft } from './testing';

/** A device that drives the LEDs of the standard scenarios, with a layout-less control list. */
const asl: DeviceEntry = {
  ...midicraft,
  name: 'asl',
  profile: 'asl',
  led: { protocol: 'asl-mk2', palette: [], notes: null, levels: 'percent', output: true },
} as unknown as DeviceEntry;

function configOf(extra: Record<string, any> = {}): Record<string, any> {
  const config = baseConfig();
  config.profiles.asl = { banks: midicraft.controls.banks };
  config.mapping.device_banks.asl = { bank_size: 5 };
  return { ...config, ...extra };
}

async function open(
  config: Record<string, any> = configOf(),
  devices: DeviceEntry[] = [asl],
  context: Map<unknown, unknown> = new Map(),
) {
  const loaded = await loadedStore(config, { devices });
  const view = render(DevicesPage, {
    props: { api: loaded.daemon.api, configStore: loaded.store },
    context,
  });
  await screen.findByRole('button', { name: 'Einstellungen' });
  return { ...loaded, ...view };
}

const settingsButton = () => screen.getByRole('button', { name: 'Einstellungen' });
const openSettings = () => fireEvent.click(settingsButton());
const input = (path: string) =>
  document.getElementById(`field-${path.replaceAll('.', '-')}`) as HTMLInputElement;

/** Catalog fields whose place is not the devices tab's device settings. */
const FOREIGN_GROUPS = ['led.mode', 'led.fine', 'led.nipple', 'mapping.screen_mode', 'mapping.screen_encoders'];

function foreignFieldsShown(): string[] {
  const shown = [...document.querySelectorAll('[data-testid^="field-"]')].map((node) =>
    (node.getAttribute('data-testid') as string).slice('field-'.length),
  );
  const foreign = schema.fields
    .filter((spec) => FOREIGN_GROUPS.includes(spec.group))
    .map((spec) => spec.path.replace('.*', ''));
  return shown.filter((path) => foreign.some((entry) => path === entry || path.startsWith(`${entry}.`)));
}

describe('device settings', () => {
  it('sit behind the button "Einstellungen" and are closed at first', async () => {
    await open();
    expect(settingsButton().getAttribute('aria-expanded')).toBe('false');
    expect(screen.queryByTestId('device-settings')).toBeNull();
    expect(screen.queryByLabelText('Bankgröße')).toBeNull();

    await openSettings();
    expect(settingsButton().getAttribute('aria-expanded')).toBe('true');
    expect(screen.getByTestId('device-settings')).toBeTruthy();
    expect(screen.getByLabelText('Bankgröße')).toBeTruthy();

    await openSettings();
    expect(screen.queryByTestId('device-settings')).toBeNull();
  });

  it('save the bank size and leave no settings section below the surface', async () => {
    const { daemon } = await open();
    await openSettings();
    await fireEvent.input(screen.getByLabelText('Bankgröße'), { target: { value: '10' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Einstellungen speichern' }));

    await waitFor(() => expect(daemon.patches().length).toBe(1));
    expect(daemon.patches()[0].mapping.device_banks.asl.bank_size).toBe(10);
    expect(daemon.config().mapping.device_banks.asl.bank_size).toBe(10);

    // Nothing but the device settings and the panel of the selection.
    for (const id of ['screen-mode', 'key-leds']) {
      expect(screen.queryByTestId(`settings-${id}`), id).toBeNull();
    }
    for (const title of ['ASL-LEDs', 'Screen-Modus', /^Tasten-LEDs/]) {
      expect(screen.queryByRole('heading', { name: title }), String(title)).toBeNull();
    }
    expect(document.querySelector('[data-testid^="section-"]')).not.toBeNull();
    expect(
      [...document.querySelectorAll('[data-testid^="settings-"]')].map((node) => node.getAttribute('data-testid')),
    ).toEqual(['settings-devices']);
  });

  it('offer the LED output and the MIDI channels of the LED device with an explanation', async () => {
    await open();
    await openSettings();
    const panel = screen.getByTestId('device-led-settings');
    for (const group of groupsOf('device')) {
      expect(within(panel).getByTestId(`section-${group}`), group).toBeTruthy();
    }
    expect(within(panel).getByTestId('field-led.enabled')).toBeTruthy();
    expect(within(panel).getByTestId('field-led.color_channel')).toBeTruthy();
    expect(panel.textContent).toContain('Modus-, Fine- und Nipple-LED');
    expect(panel.textContent).toContain('Verdrahtung');
  });

  it('leave the LED output out for a device that does not drive the LEDs', async () => {
    await open(configOf(), [midicraft]);
    await openSettings();
    expect(screen.getByLabelText('Bankgröße')).toBeTruthy();
    expect(screen.queryByTestId('device-led-settings')).toBeNull();
    expect(document.querySelector('[data-testid="field-led.enabled"]')).toBeNull();
  });

  it('point to the wiring tab for the LED functions', async () => {
    const wiring = vi.fn();
    await open(configOf(), [asl], new Map([[OPEN_WIRING_KEY, wiring]]));
    await openSettings();
    await fireEvent.click(screen.getByRole('button', { name: 'Zur Verdrahtung' }));
    expect(wiring).toHaveBeenCalledWith(null);
  });

  it('save the LED output as a leaf patch and say that the LEDs stay dark while it is off', async () => {
    const { daemon } = await open(configOf({ led: { enabled: true } }));
    await openSettings();
    expect(screen.queryByTestId('led-output-off')).toBeNull();

    await fireEvent.click(input('led.enabled'));
    const panel = screen.getByTestId('settings-devices');
    await fireEvent.click(within(panel).getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ led: { enabled: false } }]));

    expect((await screen.findByTestId('led-output-off')).textContent).toContain(
      'Modus-, Fine- und Nipple-LED bleiben dunkel',
    );
    // The channels are explained as without effect, the switch and its device stay plain.
    expect(screen.getByTestId('field-led.color_channel').getAttribute('data-inactive')).toBe('true');
    expect(screen.getByTestId('field-led.enabled').getAttribute('data-inactive')).toBe('false');
    expect(screen.getByTestId('field-led.device').getAttribute('data-inactive')).toBe('false');
  });

  it('keep an unsaved LED output when the tab is left, and open again with it', async () => {
    const loaded = await loadedStore(configOf(), { devices: [asl] });
    const first = render(DevicesPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
    await openSettings();
    await fireEvent.click(input('led.enabled'));
    expect(loaded.store.drafts.dirty('devices')).toBe(true);
    first.unmount();

    render(DevicesPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
    expect((await screen.findByTestId('unsaved-devices')).textContent).toContain('1 ungespeicherte');
    expect(loaded.daemon.patches()).toEqual([]);
  });
});

describe('the devices tab', () => {
  it('offers no field of the mode, fine and nipple LED nor of the screen mode', async () => {
    await open(
      configOf({
        led: { enabled: true },
        mapping: { ...configOf().mapping, screen_encoders: { '1': 6 }, keys: { mc_click_1: { screen_mode: true } } },
      }),
    );
    expect(foreignFieldsShown()).toEqual([]);
    expect(screen.queryByTestId('section-led.mode')).toBeNull();

    await openSettings();
    expect(foreignFieldsShown()).toEqual([]);
    for (const group of FOREIGN_GROUPS) {
      expect(document.querySelector(`[data-testid="section-${group}"]`), group).toBeNull();
    }

    // Not with a selected encoder or on the feedback tab of a key either.
    await fireEvent.click(document.querySelector('[data-control="encoder.1"]') as HTMLElement);
    expect(await screen.findByTestId('control-panel')).toBeTruthy();
    expect(foreignFieldsShown()).toEqual([]);
    await fireEvent.click(screen.getByRole('tab', { name: 'Feedback' }));
    expect(foreignFieldsShown()).toEqual([]);
  });

  it('names no screen-mode section: neither "Screen-Modus", "ASL-LEDs" nor "Tasten-LEDs"', async () => {
    await open();
    for (const text of [/^Screen-Modus/, /^ASL-LEDs/, /^Tasten-LEDs/, /Toggle-Tasten/]) {
      expect(screen.queryByText(text), String(text)).toBeNull();
    }
  });
});
