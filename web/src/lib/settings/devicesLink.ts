import { getContext, setContext } from 'svelte';

export const OPEN_DEVICES_KEY = Symbol('open-devices');

/** What the devices tab should show when it is opened from somewhere else. */
export interface DevicesTarget {
  /** Device to select; `null` keeps the current one. */
  device: string | null;
  /** Bank to select; `null` keeps the current one. */
  bank: number | null;
  /** Control the link is about. */
  control: string | null;
}

export type OpenDevices = (target: DevicesTarget) => void;

/** The app provides the way into the devices tab; sections inject it. */
export function provideOpenDevices(open: OpenDevices): void {
  setContext(OPEN_DEVICES_KEY, open);
}

export function useOpenDevices(): OpenDevices | undefined {
  return getContext<OpenDevices | undefined>(OPEN_DEVICES_KEY);
}
