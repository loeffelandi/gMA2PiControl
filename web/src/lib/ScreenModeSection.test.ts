import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import DevicesPage from './DevicesPage.svelte';
import MappingPage from './MappingPage.svelte';
import { schema } from './settings/fixtures';
import { OPEN_WIRING_KEY } from './settings/wiringLink';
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
  await screen.findByTestId('section-mapping.resolution');
  return { ...loaded, ...view };
}

async function devices(initial = config(), context?: Map<unknown, unknown>) {
  const loaded = await loadedStore(initial);
  const view = render(DevicesPage, {
    props: { api: loaded.daemon.api, configStore: loaded.store },
    ...(context ? { context } : {}),
  });
  await screen.findByTestId('section-mapping.screen_encoders');
  return { ...loaded, ...view };
}

describe('Screen-Modus & Encoder in the devices tab', () => {
  it('lists toggle keys and the slot targets', async () => {
    await devices();
    expect(screen.getByTestId('toggle-keys').textContent).toContain('mc_click_1');
    for (const slot of [1, 2, 3, 4]) {
      expect(field(`mapping.screen_encoders.${slot}`).textContent).toContain(`Screen-Encoder ${slot}`);
    }
  });

  it('says "durch Graph ersetzt" only while the standard scenarios are off', async () => {
    await devices();
    expect(document.querySelector('[data-testid="replaced-by-graph"]')).toBeNull();
  });

  it('points out that a graph replaced the toggle keys and the modifier', async () => {
    await devices({ ...config(), graph: { standard_scenarios: 'off' } });
    expect(screen.getByTestId('replaced-by-graph').textContent).toContain('Durch Graph ersetzt');
  });

  it('links the "durch Graph ersetzt" hints to the graph that replaced the scenarios', async () => {
    const open = vi.fn();
    await devices(
      {
        ...config(),
        led: { enabled: true },
        graph: { standard_scenarios: 'off' },
        graphs: { aus: { enabled: false, nodes: {}, wires: {} }, ersatz: { enabled: true, nodes: {}, wires: {} } },
      } as any,
      new Map([[OPEN_WIRING_KEY, open]]),
    );
    const hint = within(screen.getByTestId('replaced-by-graph')).getByTestId('wiring-link');
    expect(hint.getAttribute('href')).toBe('#/wiring/ersatz');
    await fireEvent.click(hint);
    expect(open).toHaveBeenLastCalledWith('ersatz');
    const gate = await screen.findByTestId('gate-led.mode');
    await fireEvent.click(within(gate).getByTestId('wiring-link'));
    expect(open).toHaveBeenCalledTimes(2);
  });

  it('shows no link when the app gives no way into the wiring tab', async () => {
    await devices({ ...config(), graph: { standard_scenarios: 'off' } });
    expect(screen.getByTestId('replaced-by-graph')).toBeTruthy();
    expect(document.querySelector('[data-testid="wiring-link"]')).toBeNull();
  });

  it('says so when no toggle key exists', async () => {
    await devices(baseConfig());
    expect(screen.getByTestId('toggle-keys').textContent).toContain('keine');
  });

  it('does not offer the momentary modifier: the signal graph replaced it', async () => {
    await devices();
    expect(document.querySelector('[data-testid="field-mapping.screen_mode.momentary"]')).toBeNull();
    expect(document.querySelector('[data-testid="section-mapping.screen_mode"]')).toBeNull();
  });

  it('sets a slot target and removes another with a null patch', async () => {
    const initial = config();
    initial.mapping.screen_encoders = { '2': 7 };
    const { daemon } = await devices(initial);
    await fireEvent.input(input('mapping.screen_encoders.1'), { target: { value: '6' } });
    await fireEvent.input(input('mapping.screen_encoders.2'), { target: { value: '' } });
    await save();
    await waitFor(() =>
      expect(daemon.patches()).toEqual([{ mapping: { screen_encoders: { '1': 6, '2': null } } }]),
    );
    expect(daemon.config().mapping.screen_encoders).toEqual({ '1': 6 });
  });

  it('rejects a slot target outside the catalog range before saving', async () => {
    const { daemon } = await devices();
    await fireEvent.input(input('mapping.screen_encoders.1'), { target: { value: '99' } });
    await save();
    expect(daemon.patches()).toEqual([]);
    expect(screen.getByTestId('error-mapping.screen_encoders.1').textContent).toBe(
      'muss zwischen 5 und 10 liegen',
    );
  });
});

describe('screen mode and the shared configuration', () => {
  it('saves a slot target as a leaf patch from the devices tab', async () => {
    const view = await devices();
    await fireEvent.input(input('mapping.screen_encoders.3'), { target: { value: '8' } });
    await fireEvent.click(within(screen.getByTestId('settings-screen-mode')).getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(view.daemon.patches().length).toBe(1));
    expect(view.daemon.patches()[0]).toEqual({
      mapping: { screen_encoders: { '3': 8 } },
    });
  });

  it('keeps an unsaved edit when the tab is left and comes back', async () => {
    const loaded = await loadedStore(config());
    const first = render(DevicesPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
    await screen.findByTestId('section-mapping.screen_encoders');
    await fireEvent.input(input('mapping.screen_encoders.1'), { target: { value: '6' } });
    first.unmount();
    render(DevicesPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
    await screen.findByTestId('section-mapping.screen_encoders');
    expect(screen.getByTestId('unsaved-screen-mode').textContent).toContain('1 ungespeicherte');
    expect(input('mapping.screen_encoders.1').value).toBe('6');
    expect(loaded.daemon.patches()).toEqual([]);
  });

  it('is not offered a second time in the mapping tab', async () => {
    await mapping();
    expect(document.querySelector('[data-testid="section-mapping.screen_mode"]')).toBeNull();
    expect(document.querySelector('[data-testid="section-mapping.screen_encoders"]')).toBeNull();
    expect(document.querySelector('[data-testid="toggle-keys"]')).toBeNull();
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
    const link = within(screen.getByTestId('led-link')).getByRole('link', { name: 'Zum Geräte-Tab' });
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
    expect(document.querySelector('[data-testid^="field-mapping.screen_"]')).toBeNull();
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
