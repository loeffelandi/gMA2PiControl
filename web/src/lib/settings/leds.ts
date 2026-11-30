import { getContext, setContext } from 'svelte';

import type { DeviceEntry, DeviceLed, FieldSpec } from '../api';
import { t } from '../locale.svelte';

const DEVICES_KEY = Symbol('devices');

type Devices = () => readonly DeviceEntry[];

/** Makes the configured devices available to every field below (palettes, LED keys). */
export function provideDevices(devices: Devices): void {
  setContext(DEVICES_KEY, devices);
}

export function useDevices(): Devices {
  return getContext<Devices | undefined>(DEVICES_KEY) ?? (() => []);
}

/**
 * The device a colour, level or LED-note field addresses (see `FieldSpec.led_device`),
 * `null` while it is unknown (no device chosen yet, or none with LEDs).
 */
export function ledDeviceOf(
  spec: FieldSpec,
  devices: readonly DeviceEntry[],
  context: { path?: string; siblings?: Record<string, unknown> } = {},
): DeviceEntry | null {
  const source = spec.led_device;
  if (!source) return null;
  const withLed = devices.filter((device) => device.led);
  if (source === '@led') return withLed.find((device) => device.led?.output) ?? null;
  if (source === '@profile') {
    const profile = context.path?.match(/^profiles\.([^.]+)\./)?.[1];
    return withLed.find((device) => device.profile === profile) ?? null;
  }
  const name = context.siblings?.[source];
  return withLed.find((device) => device.name === name) ?? null;
}

const COLOR_LABELS: Record<string, string> = {
  white: 'Weiß',
  red: 'Rot',
  orange: 'Orange',
  yellow: 'Gelb',
  yellowgreen: 'Gelbgrün',
  green: 'Grün',
  seagreen: 'Meergrün',
  cyan: 'Cyan',
  lavender: 'Lavendel',
  blue: 'Blau',
  violet: 'Violett',
  magenta: 'Magenta',
  pink: 'Rosa',
  cto: 'Warmweiß',
  ctb: 'Kaltweiß',
};

export function colorLabel(name: string): string {
  return t(COLOR_LABELS[name] ?? name);
}

/** Display colour of an ASL index (2 bits per channel, like the swatch). */
function aslRgb(index: number): [number, number, number] {
  return [((index >> 4) & 3) * 85, ((index >> 2) & 3) * 85, (index & 3) * 85];
}

/** A German name for a display colour: hue word, with "hell" or "dunkel" where needed. */
function nameOfRgb([r, g, b]: [number, number, number]): string {
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  if (max === 0) return 'Schwarz';
  const value = max / 255;
  const saturation = (max - min) / max;
  if (saturation < 0.2) return value > 0.9 ? 'Weiß' : value > 0.5 ? 'Grau' : 'Dunkelgrau';
  let hue = 0;
  if (max !== min) {
    const delta = max - min;
    if (max === r) hue = 60 * (((g - b) / delta + 6) % 6);
    else if (max === g) hue = 60 * ((b - r) / delta + 2);
    else hue = 60 * ((r - g) / delta + 4);
  }
  const base =
    hue < 15 || hue >= 345
      ? 'Rot'
      : hue < 45
        ? 'Orange'
        : hue < 70
          ? 'Gelb'
          : hue < 100
            ? 'Gelbgrün'
            : hue < 150
              ? 'Grün'
              : hue < 170
                ? 'Meergrün'
                : hue < 200
                  ? 'Cyan'
                  : hue < 250
                    ? 'Blau'
                    : hue < 290
                      ? 'Violett'
                      : hue < 330
                        ? 'Magenta'
                        : 'Rosa';
  if (value <= 0.67) return `Dunkel${base.toLowerCase()}`;
  if (saturation < 0.7) return `Hell${base.toLowerCase()}`;
  return base;
}

/**
 * The name shown for an ASL colour index that is not in the palette: the palette
 * colour that looks the same (the swatch uses the low six bits), else a derived name.
 */
export function colorNameOf(
  index: number,
  palette: readonly { name: string; index: number }[],
): string {
  const alike = palette.find((entry) => (entry.index & 63) === (index & 63));
  return alike ? colorLabel(alike.name) : t(nameOfRgb(aslRgb(index)));
}

/** Brightness 0–127 as percent and back (both rounded). */
export function toPercent(level: number): number {
  return Math.round((level * 100) / 127);
}

export function fromPercent(percent: number): number {
  return Math.round((percent * 127) / 100);
}

/** The three levels a stepped device shows; values follow the runtime thresholds. */
export const LEVEL_STEPS = [
  { value: 0, label: 'aus' },
  { value: 25, label: 'gedimmt' },
  { value: 127, label: 'hell' },
] as const;

export function stepOf(level: number): number {
  if (level <= 0) return 0;
  return level < 64 ? 25 : 127;
}

/** A key whose LED a note field can address. */
export interface LedKey {
  note: number;
  control: string;
  /** Printed label from the layout, if any. */
  label: string | null;
}

/** Keys of `device` that have an LED, in note order. */
export function ledKeys(device: DeviceEntry, led: DeviceLed): LedKey[] {
  const labels = new Map<string, string>();
  for (const row of device.layout?.rows ?? []) {
    for (const cell of row.cells) {
      if (cell.control && cell.label) labels.set(cell.control, cell.label);
    }
  }
  const byNote = new Map<number, string>();
  for (const entry of device.controls.notes) byNote.set(entry.note, entry.control);
  for (const bank of device.controls.banks) {
    for (const [note, control] of Object.entries(bank.notes)) {
      if (!byNote.has(Number(note))) byNote.set(Number(note), control);
    }
  }
  const allowed = led.notes ? new Set(led.notes) : null;
  return [...byNote.entries()]
    .filter(([note]) => allowed === null || allowed.has(note))
    .sort(([a], [b]) => a - b)
    .map(([note, control]) => ({
      note,
      control,
      label: labels.get(control) ?? null,
    }));
}
