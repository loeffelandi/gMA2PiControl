/**
 * Fine UI state that should survive a reload of the page: view, filters and
 * the last selection.  The current tab lives in the address instead.
 *
 * Stored in sessionStorage under a versioned key.  Broken JSON, a foreign
 * version, unknown shapes and a missing storage are all ignored.
 */

export const UI_STATE_KEY = 'ma2pi.ui.v1';
const VERSION = 1;

export type WiringMode = 'canvas' | 'list';

export interface WiringUiState {
  mode?: WiringMode;
  deviceFilters?: string[];
  functionFilters?: string[];
  showPalette?: boolean;
  showInspector?: boolean;
  node?: string | null;
}

export interface DevicesUiState {
  device?: string | null;
  bank?: number;
  control?: string | null;
}

export interface SettingsUiState {
  group?: string | null;
}

export interface UiState {
  wiring?: WiringUiState;
  devices?: DevicesUiState;
  settings?: SettingsUiState;
}

function storage(): Storage | null {
  try {
    if (typeof sessionStorage === 'undefined') return null;
    sessionStorage.getItem(UI_STATE_KEY);
    return sessionStorage;
  } catch {
    return null;
  }
}

function asMode(value: unknown): WiringMode | undefined {
  return value === 'canvas' || value === 'list' ? value : undefined;
}

function asBool(value: unknown): boolean | undefined {
  return typeof value === 'boolean' ? value : undefined;
}

function asStringList(value: unknown): string[] | undefined {
  if (!Array.isArray(value)) return undefined;
  return value.filter((item): item is string => typeof item === 'string');
}

function asBank(value: unknown): number | undefined {
  return typeof value === 'number' && Number.isInteger(value) && value > 0 ? value : undefined;
}

function asNullableString(value: unknown): string | null | undefined {
  if (value === null) return null;
  if (typeof value === 'string') return value;
  return undefined;
}

function pickWiring(raw: unknown): WiringUiState | undefined {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return undefined;
  const source = raw as Record<string, unknown>;
  const next: WiringUiState = {};
  const mode = asMode(source.mode);
  if (mode) next.mode = mode;
  const devices = asStringList(source.deviceFilters);
  if (devices) next.deviceFilters = devices;
  const functions = asStringList(source.functionFilters);
  if (functions) next.functionFilters = functions;
  const palette = asBool(source.showPalette);
  if (palette !== undefined) next.showPalette = palette;
  const inspector = asBool(source.showInspector);
  if (inspector !== undefined) next.showInspector = inspector;
  if ('node' in source) {
    const node = asNullableString(source.node);
    if (node !== undefined) next.node = node;
  }
  return Object.keys(next).length > 0 ? next : undefined;
}

function pickDevices(raw: unknown): DevicesUiState | undefined {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return undefined;
  const source = raw as Record<string, unknown>;
  const next: DevicesUiState = {};
  if ('device' in source) {
    const device = asNullableString(source.device);
    if (device !== undefined) next.device = device;
  }
  const bank = asBank(source.bank);
  if (bank !== undefined) next.bank = bank;
  if ('control' in source) {
    const control = asNullableString(source.control);
    if (control !== undefined) next.control = control;
  }
  return Object.keys(next).length > 0 ? next : undefined;
}

function pickSettings(raw: unknown): SettingsUiState | undefined {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return undefined;
  const source = raw as Record<string, unknown>;
  if (!('group' in source)) return undefined;
  const group = asNullableString(source.group);
  if (group === undefined) return undefined;
  return { group };
}

function parse(raw: string): UiState {
  const parsed: unknown = JSON.parse(raw);
  if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return {};
  const source = parsed as Record<string, unknown>;
  if ('v' in source && source.v !== VERSION) return {};
  const next: UiState = {};
  const wiring = pickWiring(source.wiring);
  if (wiring) next.wiring = wiring;
  const devices = pickDevices(source.devices);
  if (devices) next.devices = devices;
  const settings = pickSettings(source.settings);
  if (settings) next.settings = settings;
  return next;
}

export function loadUiState(): UiState {
  const store = storage();
  if (!store) return {};
  const raw = store.getItem(UI_STATE_KEY);
  if (!raw) return {};
  try {
    return parse(raw);
  } catch {
    return {};
  }
}

export function saveUiState(state: UiState): void {
  const store = storage();
  if (!store) return;
  try {
    store.setItem(UI_STATE_KEY, JSON.stringify({ v: VERSION, ...state }));
  } catch {
    // Quota, private mode, a frozen storage: keep going without it.
  }
}

export function patchUiState(patch: Partial<UiState>): UiState {
  const current = loadUiState();
  const next: UiState = {
    wiring: patch.wiring ? { ...current.wiring, ...patch.wiring } : current.wiring,
    devices: patch.devices ? { ...current.devices, ...patch.devices } : current.devices,
    settings: patch.settings ? { ...current.settings, ...patch.settings } : current.settings,
  };
  saveUiState(next);
  return next;
}

/** View of the wiring editor: stored preference, else list on a narrow screen. */
export function wiringModeFallback(): WiringMode {
  const saved = loadUiState().wiring?.mode;
  if (saved) return saved;
  if (typeof window !== 'undefined' && window.matchMedia?.('(max-width: 820px)').matches) {
    return 'list';
  }
  return 'canvas';
}
