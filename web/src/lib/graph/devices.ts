/**
 * Which device a node belongs to, and the colour that marks it on the canvas.
 *
 * A node names its device directly (`device`, e.g. `led.set`) or through a
 * control (`control`, e.g. `input.control`), which the devices' control lists
 * resolve.  Colours follow the order of the configured devices, so a device
 * keeps its colour across graphs and reloads.
 */

import { controlsOf } from '../deviceControls';
import type { DeviceEntry } from '../api';

export interface DeviceTag {
  name: string;
  color: string;
}

export interface DeviceContext {
  tags: ReadonlyMap<string, DeviceTag>;
  /** Control id to the first device that has it. */
  controls: ReadonlyMap<string, string>;
}

const DEVICE_COLORS = ['#7aa7e8', '#e8a36c', '#c38ee0', '#6cc7c1', '#e07a9b', '#c9cf6e'];

export function deviceContext(devices: readonly DeviceEntry[]): DeviceContext {
  const tags = new Map<string, DeviceTag>();
  const controls = new Map<string, string>();
  devices.forEach((device, index) => {
    tags.set(device.name, { name: device.name, color: DEVICE_COLORS[index % DEVICE_COLORS.length] });
    for (const control of controlsOf(device, 1)) {
      if (!controls.has(control.id)) controls.set(control.id, device.name);
    }
  });
  return { tags, controls };
}

export function deviceOf(
  params: Readonly<Record<string, unknown>>,
  context: DeviceContext | null,
): DeviceTag | null {
  if (!context) return null;
  const named = typeof params.device === 'string' && params.device ? params.device : null;
  const name =
    named ?? (typeof params.control === 'string' ? (context.controls.get(params.control) ?? null) : null);
  if (!name) return null;
  return context.tags.get(name) ?? { name, color: 'var(--text-muted)' };
}
