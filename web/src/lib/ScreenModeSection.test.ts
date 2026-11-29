import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import DevicesPage from './DevicesPage.svelte';
import MappingPage from './MappingPage.svelte';
import { schema } from './settings/fixtures';
import { sectionsOf } from './settings/layout';
import { baseConfig, fakeStatus, loadedStore } from './testing';

const field = (path: string) => screen.getByTestId(`field-${path}`);
const input = (path: string) =>
  document.getElementById(`field-${path.replaceAll('.', '-')}`) as HTMLInputElement;
const save = () => fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));

function config(extra: Record<string, any> = {}) {
  const base = baseConfig({
    keys: { mc_click_1: { screen_mode: true } },
    modifiers: { mc_click_2: { hardkey: 'FIX' } },
  });
  return { ...base, ...extra };
}

async function mapping(initial = config(), props: Record<string, unknown> = {}) {
  const loaded = await loadedStore(initial);
  const view = render(MappingPage, { props: { api: loaded.daemon.api, configStore: loaded.store, ...props } });
  await screen.findByTestId('settings-mapping');
  await screen.findByTestId('section-mapping.screen_mode');
  return { ...loaded, ...view };
}

async function devices(initial = config()) {
  const loaded = await loadedStore(initial);
  const view = render(DevicesPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
  await screen.findByTestId('section-mapping.screen_mode');
  return { ...loaded, ...view };
}

describe('Screen-Modus & Encoder in the mapping tab', () => {
  it('lists toggle keys, the momentary modifier and the slot targets', async () => {
    await mapping();
    expect(screen.getByRole('heading', { name: 'Screen-Modus & Encoder' })).toBeTruthy();
    expect(screen.getByTestId('toggle-keys').textContent).toContain('mc_click_1');
    expect(input('mapping.screen_mode.momentary').value).toBe('auto');
    for (const slot of [1, 2, 3, 4]) {
      expect(field(`mapping.screen_encoders.${slot}`).textContent).toContain(`Screen-Encoder ${slot}`);
    }
  });

  it('says so when no toggle key exists', async () => {
    await mapping(baseConfig());
    expect(screen.getByTestId('toggle-keys').textContent).toContain('keine');
  });

  it('shows the control "auto" resolves to, and "aus" when there is none', async () => {
    const live = fakeStatus();
    const loaded = await loadedStore(config(), { status: live.status });
    render(MappingPage, { props: { api: loaded.daemon.api, configStore: loaded.store, store: live.status } });
    await screen.findByTestId('section-mapping.screen_mode');

    live.push('status', { connected: true, bindings: { momentary: 'ma', fine: null, nipple: null } });
    await waitFor(() =>
      expect(within(field('mapping.screen_mode.momentary')).getByTestId('auto-control').textContent).toBe(
        'automatisch: ma',
      ),
    );
    live.push('status', { connected: true, bindings: { momentary: null } });
    await waitFor(() =>
      expect(within(field('mapping.screen_mode.momentary')).getByTestId('auto-control').textContent).toBe(
        'automatisch: aus (kein Control gefunden)',
      ),
    );
  });

  it('offers the controls of the connected devices', async () => {
    await mapping();
    const options = [...input('mapping.screen_mode.momentary').querySelectorAll('option')].map((o) => o.value);
    expect(options).toEqual(expect.arrayContaining(['auto', 'none', 'mc_click_1', 'mc_encoder_1']));
  });

  it('sets a slot target and removes another with a null patch', async () => {
    const initial = config();
    initial.mapping.screen_encoders = { '2': 7 };
    const { daemon } = await mapping(initial);
    await fireEvent.input(input('mapping.screen_encoders.1'), { target: { value: '6' } });
    await fireEvent.input(input('mapping.screen_encoders.2'), { target: { value: '' } });
    await save();
    await waitFor(() =>
      expect(daemon.patches()).toEqual([{ mapping: { screen_encoders: { '1': 6, '2': null } } }]),
    );
    expect(daemon.config().mapping.screen_encoders).toEqual({ '1': 6 });
  });

  it('rejects a slot target outside the catalog range before saving', async () => {
    const { daemon } = await mapping();
    await fireEvent.input(input('mapping.screen_encoders.1'), { target: { value: '99' } });
    await save();
    expect(daemon.patches()).toEqual([]);
    expect(screen.getByTestId('error-mapping.screen_encoders.1').textContent).toBe(
      'muss zwischen 5 und 10 liegen',
    );
  });

  it('lets the daemon refuse an unknown control at the field', async () => {
    const { ApiError } = await import('./api');
    const { daemon } = await mapping();
    daemon.api.updateConfig = (async () => {
      throw new ApiError(400, 'invalid_config', 'unbekanntes Control „ghost“', 'mapping.screen_mode.momentary');
    }) as typeof daemon.api.updateConfig;
    await fireEvent.change(input('mapping.screen_mode.momentary'), { target: { value: 'mc_click_1' } });
    await save();
    expect((await screen.findByTestId('error-mapping.screen_mode.momentary')).textContent).toBe(
      'unbekanntes Control „ghost“',
    );
    expect(daemon.config().mapping.screen_mode).toBeUndefined();
  });
});

describe('the same change from both tabs', () => {
  async function edit(tab: 'mapping' | 'devices') {
    const view = tab === 'mapping' ? await mapping() : await devices();
    await fireEvent.change(input('mapping.screen_mode.momentary'), { target: { value: 'mc_click_2' } });
    await fireEvent.input(input('mapping.screen_encoders.3'), { target: { value: '8' } });
    await save();
    await waitFor(() => expect(view.daemon.patches().length).toBe(1));
    const result = { patch: view.daemon.patches()[0], config: view.daemon.config().mapping };
    view.unmount();
    return result;
  }

  it('produces the same patch and the same stored configuration', async () => {
    const fromMapping = await edit('mapping');
    const fromDevices = await edit('devices');
    expect(fromDevices.patch).toEqual(fromMapping.patch);
    expect(fromMapping.patch).toEqual({
      mapping: { screen_mode: { momentary: 'mc_click_2' }, screen_encoders: { '3': 8 } },
    });
    expect(fromDevices.config).toEqual(fromMapping.config);
  });

  it('shows a saved value in the other tab without reloading', async () => {
    const loaded = await loadedStore(config());
    const mappingView = render(MappingPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
    const devicesView = render(DevicesPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
    const fieldIn = (container: HTMLElement) =>
      container.querySelector<HTMLSelectElement>('#field-mapping-screen_mode-momentary')!;
    await waitFor(() => expect(fieldIn(devicesView.container)).not.toBeNull());
    await waitFor(() => expect(fieldIn(mappingView.container)).not.toBeNull());
    const loads = vi.mocked(loaded.daemon.api.configSnapshot).mock.calls.length;

    await fireEvent.change(fieldIn(mappingView.container), { target: { value: 'none' } });
    await fireEvent.click(within(mappingView.container).getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(loaded.daemon.patches().length).toBe(1));

    await waitFor(() => expect(fieldIn(devicesView.container).value).toBe('none'));
    expect(vi.mocked(loaded.daemon.api.configSnapshot).mock.calls.length).toBe(loads);
  });

  it('keeps an unsaved edit when the tab is left and comes back', async () => {
    const loaded = await loadedStore(config());
    const first = render(MappingPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
    await screen.findByTestId('section-mapping.screen_mode');
    await fireEvent.input(input('mapping.screen_encoders.1'), { target: { value: '6' } });
    first.unmount();
    render(MappingPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
    await screen.findByTestId('section-mapping.screen_mode');
    expect(screen.getByTestId('unsaved-mapping').textContent).toContain('1 ungespeicherte');
    expect(input('mapping.screen_encoders.1').value).toBe('6');
    expect(loaded.daemon.patches()).toEqual([]);
  });
});

describe('resolution and acceleration', () => {
  it('saves wheel and attribute resolution, modifiers and both accelerations as leaf patches', async () => {
    const { daemon } = await mapping();
    await fireEvent.input(input('mapping.encoder_resolution.wheel.fine'), { target: { value: '0.2' } });
    await fireEvent.input(input('mapping.encoder_resolution.attribute.ultra'), { target: { value: '0.02' } });
    await fireEvent.change(input('mapping.encoder_resolution.modifiers.fine'), {
      target: { value: 'mc_click_2' },
    });
    await fireEvent.change(input('mapping.encoder_acceleration.curve'), {
      target: { value: schema.fields.find((f) => f.path === 'mapping.encoder_acceleration.curve')!.enum![1] },
    });
    await fireEvent.input(input('mapping.value_acceleration.window'), { target: { value: '0.25' } });
    await save();
    const curve = schema.fields.find((f) => f.path === 'mapping.encoder_acceleration.curve')!.enum![1];
    await waitFor(() =>
      expect(daemon.patches()).toEqual([
        {
          mapping: {
            encoder_resolution: {
              wheel: { fine: 0.2 },
              attribute: { ultra: 0.02 },
              modifiers: { fine: 'mc_click_2' },
            },
            encoder_acceleration: { curve },
            value_acceleration: { window: 0.25 },
          },
        },
      ]),
    );
    // Applied by the write itself: shown as saved, and no restart is asked for.
    await waitFor(() => expect(screen.queryByTestId('unsaved-mapping')).toBeNull());
    expect(screen.queryByTestId('restart-mapping')).toBeNull();
    expect(input('mapping.encoder_resolution.wheel.fine').value).toBe('0.2');
    expect(daemon.config().mapping.encoder_resolution.modifiers.fine).toBe('mc_click_2');
  });

  it('never asks for a restart: no mapping field needs one', () => {
    const fields = sectionsOf(schema, { scope: 'mapping' }).flatMap((section) => section.fields);
    expect(fields.length).toBeGreaterThan(10);
    expect(fields.filter((spec) => spec.restart_required)).toEqual([]);
  });

  it('flags the exclusive lower bound of the fast rate against the slow rate', async () => {
    const { daemon } = await mapping();
    const slow = input('mapping.value_acceleration.slow_rate');
    await fireEvent.input(slow, { target: { value: '5' } });
    await fireEvent.input(input('mapping.value_acceleration.fast_rate'), { target: { value: '5' } });
    await save();
    expect(daemon.patches()).toEqual([]);
    expect(screen.getByTestId('error-mapping.value_acceleration.fast_rate').textContent).toBe(
      'muss größer als 5 sein',
    );
  });
});

describe('the LED link', () => {
  it('points at the LED section of the devices tab and opens it', async () => {
    const onOpenLed = vi.fn();
    await mapping(config(), { onOpenLed });
    const link = within(screen.getByTestId('led-link')).getByRole('link', { name: 'Zum LED-Abschnitt' });
    expect(link.getAttribute('href')).toBe('#settings-devices');
    await fireEvent.click(link);
    expect(onOpenLed).toHaveBeenCalledOnce();
  });

  it('has no link when the page cannot switch tabs', async () => {
    await mapping();
    expect(screen.queryByTestId('led-link')).toBeNull();
  });

  it('does not duplicate any LED field in the mapping tab', async () => {
    await mapping(config(), { onOpenLed: vi.fn() });
    expect(document.querySelector('[data-testid^="section-led"]')).toBeNull();
    expect(document.querySelector('[data-testid^="field-led."]')).toBeNull();
  });

  it('registers each LED group exactly once, in the devices tab', async () => {
    await devices();
    const ledGroups = new Set(schema.fields.map((spec) => spec.group).filter((group) => group.startsWith('led.')));
    for (const group of ledGroups) {
      expect(screen.getAllByTestId(`section-${group}`), group).toHaveLength(1);
    }
    expect(document.getElementById('settings-devices')).not.toBeNull();
    expect(screen.getByTestId('settings-devices').contains(screen.getByTestId('section-led.mode'))).toBe(true);
  });

  it('assigns each catalog group to exactly one scope and so to one tab', () => {
    const scopes = new Map<string, Set<string>>();
    for (const spec of schema.fields) {
      scopes.set(spec.group, (scopes.get(spec.group) ?? new Set()).add(spec.scope));
    }
    for (const [group, set] of scopes) expect(set.size, group).toBe(1);
  });
});
