import { fireEvent, render, screen, within } from '@testing-library/svelte';
import { tick } from 'svelte';
import { describe, expect, it, vi } from 'vitest';

import type { DeviceEntry, FieldSpec } from '../api';
import { midicraft } from '../testing';
import Field from './Field.svelte';
import { specOf } from './fixtures';
import { colorNameOf, fromPercent, ledDeviceOf, stepOf, toPercent } from './leds';
import { setLanguage } from '../locale.svelte';

const asl: DeviceEntry = {
  ...midicraft,
  name: 'asl',
  profile: 'asl-mk2-e4b3',
  layout: {
    profile: 'asl-mk2-e4b3',
    columns: 2,
    rows: [
      {
        cells: [
          {
            label: 'Taste 3',
            control: 'asl_button_3',
            col_span: 1,
            row_span: 1,
            color: null,
            row: 0,
            col: 0,
          },
        ],
      },
    ],
  },
  controls: {
    ...midicraft.controls,
    notes: [
      { note: 9, control: 'asl_bank' },
      { note: 11, control: 'asl_button_3' },
    ],
    banks: [],
  },
  led: {
    protocol: 'asl-mk2',
    palette: [
      { name: 'red', index: 48, css: '#ff0000' },
      { name: 'green', index: 12, css: '#00ff00' },
    ],
    notes: null,
    levels: 'percent',
    output: true,
  },
};

const encoders: DeviceEntry = {
  ...midicraft,
  name: 'midicraft-enc',
  led: {
    protocol: 'midicraft-v2',
    palette: [
      { name: 'white', index: 0, css: '#ffffff' },
      { name: 'red', index: 1, css: '#ff0000' },
    ],
    notes: [62],
    levels: 'steps',
    output: false,
  },
};

const cherry: DeviceEntry = { ...midicraft, name: 'cherry', led: null };
const devices = [asl, encoders, cherry];

function nodeSpec(
  path: string,
  type: FieldSpec['type'],
  extra: Partial<FieldSpec> = {},
): FieldSpec {
  return {
    path,
    group: 'node',
    scope: 'mapping',
    type,
    default: 0,
    label: path,
    help: '',
    ...extra,
  };
}

function setup(spec: FieldSpec, value: unknown, extra: Record<string, unknown> = {}) {
  const onchange = vi.fn();
  render(Field, {
    props: {
      spec,
      path: spec.path,
      value,
      stored: value,
      onchange,
      devices,
      ...extra,
    },
  });
  return onchange;
}

const control = (path: string) => document.getElementById(`field-${path.replaceAll('.', '-')}`)!;

describe('level conversion', () => {
  it('maps 50 % to 64 and back', () => {
    expect(fromPercent(50)).toBe(64);
    expect(toPercent(64)).toBe(50);
    expect(toPercent(127)).toBe(100);
  });

  it('reads stepped levels the way the device shows them', () => {
    expect(stepOf(0)).toBe(0);
    expect(stepOf(40)).toBe(25);
    expect(stepOf(64)).toBe(127);
  });
});

describe('colour names', () => {
  const palette = [
    ['white', 127],
    ['red', 48],
    ['orange', 52],
    ['yellow', 60],
    ['green', 12],
    ['pink', 59],
  ].map(([name, index]) => ({ name: name as string, index: index as number }));

  it('names the standard colours of the ASL', () => {
    expect(colorNameOf(116, palette)).toBe('Orange'); // looks like 52
    expect(colorNameOf(123, palette)).toBe('Rosa'); // looks like 59
    expect(colorNameOf(121, palette)).toBe('Hellorange');
    expect(colorNameOf(8, palette)).toBe('Dunkelgrün');
  });

  it('names greys and the primaries without a palette', () => {
    expect(colorNameOf(21, [])).toBe('Dunkelgrau');
    expect(colorNameOf(3, [])).toBe('Blau');
    expect(colorNameOf(0, [])).toBe('Schwarz');
  });

  it('uses the English colour names without changing the stored index', async () => {
    setLanguage('en');
    expect(colorNameOf(8, [])).toBe('Dark green');
    expect(colorNameOf(116, [{ name: 'orange', index: 52 }])).toBe('Orange');
    expect(colorNameOf(123, [{ name: 'pink', index: 59 }])).toBe('Pink');
    expect(colorNameOf(121, [])).toBe('Light orange');
    const onchange = setup(specOf('led.screen_color'), 12);
    expect(screen.getByTestId('color-name').textContent?.trim()).toBe('Green');
    await fireEvent.click(screen.getByRole('button', { name: 'Red' }));
    expect(onchange).toHaveBeenLastCalledWith(48);
    setLanguage('de');
  });
});

describe('device resolution', () => {
  it('follows a sibling parameter, the [led] device and the profile in the path', () => {
    expect(
      ledDeviceOf(nodeSpec('color_on', 'color-index', { led_device: 'device' }), devices, {
        siblings: { device: 'midicraft-enc' },
      })?.name,
    ).toBe('midicraft-enc');
    expect(ledDeviceOf(specOf('led.screen_color'), devices)?.name).toBe('asl');
    expect(
      ledDeviceOf(specOf('profiles.*.led_feedback.bright_level'), devices, {
        path: 'profiles.midicraft.led_feedback.bright_level',
      })?.name,
    ).toBe('midicraft-enc');
    expect(
      ledDeviceOf(nodeSpec('color_on', 'color-index', { led_device: 'device' }), devices, {
        siblings: { device: 'cherry' },
      }),
    ).toBeNull();
  });
});

describe('colour picker', () => {
  it('saves the device index of the picked colour and keeps the index in the tooltip', async () => {
    const onchange = setup(specOf('led.screen_color'), 48);
    expect(screen.getByTestId('color-name').textContent?.trim()).toBe('Rot');
    const green = screen.getByRole('button', { name: 'Grün' });
    expect(green.getAttribute('title')).toBe('Grün · Index 12');
    await fireEvent.click(green);
    expect(onchange).toHaveBeenLastCalledWith(12);
  });

  it('names a stored index outside the palette instead of calling it own colour', () => {
    setup(specOf('led.screen_color'), 8);
    expect(screen.getByTestId('color-name').textContent?.trim()).toBe('Dunkelgrün');
  });

  it('calls an unnamed colour of a device without preview own colour', () => {
    const spec = nodeSpec('color_on', 'color-index', {
      led_device: 'device',
      min: 0,
      max: 127,
    });
    setup(spec, 9, { siblings: { device: 'midicraft-enc' } });
    expect(screen.getByTestId('color-name').textContent?.trim()).toBe('eigene Farbe');
  });

  it('offers further colours only where the device takes any index', () => {
    const spec = nodeSpec('color_on', 'color-index', {
      led_device: 'device',
      min: 0,
      max: 127,
    });
    setup(spec, 1, { siblings: { device: 'midicraft-enc' } });
    expect(screen.queryByText('Weitere Farben')).toBeNull();
    expect(screen.getByRole('button', { name: 'Rot' }).getAttribute('aria-pressed')).toBe('true');
  });

  it('falls back to the index while no device is known', () => {
    setup(specOf('led.screen_color'), 48, { devices: [] });
    expect((control('led.screen_color') as HTMLInputElement).value).toBe('48');
  });
});

describe('brightness', () => {
  it('shows percent and saves the MIDI value', async () => {
    const onchange = setup(specOf('led.brightness'), 64);
    const field = screen.getByTestId('field-led.brightness');
    expect(within(field).getByTestId('level-percent').textContent).toBe('50 %');
    await fireEvent.input(control('led.brightness'), {
      target: { value: '100' },
    });
    expect(onchange).toHaveBeenLastCalledWith(127);
  });

  it('offers off, dimmed and bright on a stepped device', async () => {
    const spec = nodeSpec('level_off', 'led-level', {
      led_device: 'device',
      min: 0,
      max: 127,
    });
    const onchange = setup(spec, 40, { siblings: { device: 'midicraft-enc' } });
    const select = control('level_off') as HTMLSelectElement;
    expect(select.selectedOptions[0].textContent).toBe('gedimmt');
    await fireEvent.change(select, { target: { value: '0' } });
    expect(onchange).toHaveBeenLastCalledWith(0);
    await fireEvent.change(select, { target: { value: '25' } });
    const stored = onchange.mock.lastCall![0] as number;
    expect(stored).toBeGreaterThan(0);
    expect(stored).toBeLessThan(64);
    setLanguage('en');
    await tick();
    expect((control('level_off') as HTMLSelectElement).selectedOptions[0].textContent).toBe('dimmed');
    expect(onchange.mock.lastCall![0]).toBe(stored);
    setLanguage('de');
  });
});

describe('LED key', () => {
  it('names the key instead of the note and saves the note', async () => {
    const spec = nodeSpec('note', 'note', {
      led_device: 'device',
      min: 0,
      max: 127,
    });
    const onchange = setup(spec, 11, { siblings: { device: 'asl' } });
    const select = control('note') as HTMLSelectElement;
    expect(select.selectedOptions[0].textContent).toBe('Taste 3 · asl_button_3');
    await fireEvent.change(select, { target: { value: '9' } });
    expect(onchange).toHaveBeenLastCalledWith(9);
    await fireEvent.change(select, { target: { value: '11' } });
    expect(onchange).toHaveBeenLastCalledWith(11);
  });

  it('keeps only keys with an LED and an unknown stored note', () => {
    const spec = nodeSpec('note', 'note', {
      led_device: 'device',
      min: 0,
      max: 127,
    });
    setup(spec, 99, { siblings: { device: 'midicraft-enc' } });
    const options = [...(control('note') as HTMLSelectElement).options].map(
      (option) => option.textContent,
    );
    expect(options).toEqual(['mc_click_2', 'Note 99']);
  });
});

describe('device choice', () => {
  it('offers only devices with LEDs for an LED device field', async () => {
    const onchange = setup(specOf('led.device'), 'asl');
    const select = control('led.device') as HTMLSelectElement;
    expect([...select.options].map((option) => option.value)).toEqual(['', 'asl', 'midicraft-enc']);
    await fireEvent.change(select, { target: { value: '' } });
    expect(onchange).toHaveBeenLastCalledWith(null);
  });

  it('offers every device and "any" for a source filter', () => {
    const spec = nodeSpec('device', 'device-ref', { default: '' });
    setup(spec, '');
    const options = [...(control('device') as HTMLSelectElement).options].map(
      (option) => option.textContent,
    );
    expect(options).toEqual(['jedes Gerät', 'asl', 'midicraft-enc', 'cherry']);
  });
});
