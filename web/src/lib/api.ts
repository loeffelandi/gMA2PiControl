/** Typed client for the ma2pi JSON API. */

import { language } from './locale.svelte';

export const EXPECTED_API_VERSION = '1';
export const REQUEST_HEADER = 'X-Ma2pi-Request';

export interface ApiErrorPayload {
  error: string;
  detail?: string;
  field?: string;
  retry_after?: number;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly detail: string;
  readonly field?: string;
  readonly retryAfter?: number;
  /** `GET /api/config` when the failure happened on a request this client sent. */
  readonly request: string | null;

  constructor(
    status: number,
    code: string,
    detail = '',
    field?: string,
    retryAfter?: number,
    request?: string,
  ) {
    super(detail ? `${code}: ${detail}` : code);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.detail = detail;
    this.field = field;
    this.retryAfter = retryAfter;
    this.request = request ?? null;
  }
}

export class VersionMismatchError extends Error {
  readonly expected: string;
  readonly actual: string;

  constructor(expected: string, actual: string) {
    super(`API-Version ${actual} passt nicht zur Oberfläche (${expected})`);
    this.name = 'VersionMismatchError';
    this.expected = expected;
    this.actual = actual;
  }
}

export interface VersionInfo {
  api: string;
  package: string;
  ui: string;
}

export interface ActivityDevice {
  rx: number;
  tx: number;
  last_rx: number | null;
  last_tx: number | null;
}

export interface ActivityEntry {
  seq: number;
  ts: number;
  direction: 'rx' | 'tx';
  device: string;
  kind: string;
  summary: string;
}

export interface ActivityInfo {
  devices: Record<string, ActivityDevice>;
  log: ActivityEntry[];
}

export interface DevicePresence {
  connected: boolean;
  path: string | null;
  seen: boolean;
}

export type PowerState = 'idle' | 'holding' | 'shutting_down';

export interface PowerStatus {
  enabled: boolean;
  available: boolean;
  /** Cherry chord active (`[power].combo` and a host that can power off). */
  combo?: boolean;
  state: PowerState;
  /** Confirm presses still missing while `state` is `holding`. */
  confirm_remaining?: number | null;
  error?: string | null;
}

export type BindingKind = 'momentary' | 'fine' | 'nipple';

/** Banks of a device with software banks: the mapping's and the one the device shows. */
export interface BankInfo {
  active: number;
  shown: number;
}

export interface StatusInfo {
  connected: boolean;
  authenticated: boolean;
  session: number | null;
  queue_depth: number;
  rate: number;
  /** Fixed screen mode (toggle key). */
  screen_mode: boolean;
  /** The momentary screen modifier (`mapping.screen_mode.momentary`) is held. */
  screen_modifier_held?: boolean;
  /** Effective mode: `screen_mode` or `screen_modifier_held`. */
  screen_encoder_active?: boolean;
  /** Control each binding resolves to (`auto` → control, `none` → `null`). */
  bindings?: Partial<Record<BindingKind, string | null>>;
  /** Named values the signal graphs publish (`status.signal`), plus the standard mode signals. */
  signals?: Record<string, boolean | number>;
  /** Per graph: running, or the fault that stopped it. */
  graphs?: Record<string, { active: boolean; fault: string | null }>;
  /** Per device with software banks (empty without). */
  banks?: Record<string, BankInfo>;
  frames_sent: number;
  last_frame_types: string[];
  reconnects: number;
  last_error: string | null;
  generation: number;
  busy: boolean;
  activity?: ActivityInfo;
  presence?: Record<string, DevicePresence>;
  midi_remote?: MidiRemoteStatus;
  power?: PowerStatus;
}

export type MidiRemoteSessionState =
  | 'connected'
  | 'connecting'
  | 'disconnected'
  | 'dry-run';

export interface MidiRemoteSessionStatus {
  state: MidiRemoteSessionState;
  detail: string;
  host: string | null;
  port: number;
  latency_ms: number | null;
}

export type MidiRemoteSyncMode = 'auto' | 'check' | 'off';

export interface MidiRemoteSyncStatus {
  mode: MidiRemoteSyncMode;
  running: boolean;
  targets: number;
  synced: number;
  created: number;
  changed: number;
  removed: number;
  failed: number;
  deviations: number;
  error: string | null;
  /** Unix seconds of the last finished sync. */
  at: number | null;
}

export type MidiRemoteStatus =
  | { enabled: false }
  | {
      enabled: true;
      session: MidiRemoteSessionStatus;
      sync: MidiRemoteSyncStatus;
    };

export type NetworkMode = 'dhcp' | 'static';

export interface NetworkCandidate {
  mode: NetworkMode;
  address?: string;
  subnet_mask?: string;
  gateway?: string;
  dns?: string[];
}

export interface NetworkCurrent {
  address: string | null;
  subnet_mask: string | null;
  gateway: string | null;
  dns: string[];
}

export interface NetworkInterfaceInfo {
  name: string;
  type: string;
  state: string;
  connection: string | null;
}

export interface NetworkPending extends NetworkCandidate {
  phase: string;
  started_at: string | null;
  deadline: string | null;
  target_url: string | null;
  error: string | null;
}

export interface NetworkLastResult {
  status: 'confirmed' | 'rolled_back' | 'failed' | 'fallback';
  at: string | null;
  detail: string | null;
}

export interface NetworkStatus {
  backend: string;
  available: boolean;
  can_manage: boolean;
  interface: NetworkInterfaceInfo | null;
  mode: string;
  current: NetworkCurrent;
  pending: NetworkPending | null;
  last_result: NetworkLastResult | null;
  self_connection: boolean;
  error: string | null;
  warnings: string[];
}

export interface NetworkValidation {
  valid: boolean;
  target_url: string | null;
  warnings: string[];
}

export interface NetworkApplyResult {
  pending: NetworkPending;
  target_url: string | null;
}

export interface RecoveryStatus {
  available: boolean;
  enabled: boolean;
  active: boolean;
  ssid: string;
  password: string;
  auto: boolean;
  auto_triggered: boolean;
  address: string | null;
  url: string;
  error: string | null;
}

export interface RecoverySettings {
  enabled: boolean;
  ssid: string;
  password: string;
  auto: boolean;
}

export interface Ma2Config {
  host: string;
  port: number;
  path: string;
  username: string;
  password_set?: boolean;
}

export interface DeviceValueControl {
  control: string;
  note: number;
  kind: 'fader' | 'encoder';
}

export interface DeviceControlInventory {
  id: string;
  kind: 'button' | 'fader' | 'poti' | 'encoder' | 'relative-encoder';
  label: string | null;
  encoder_id?: number;
}

export interface DeviceBank {
  number: number;
  channel: number;
  notes: Record<string, string>;
}

export interface LayoutCell {
  label: string;
  control: string | null;
  col_span: number;
  row_span: number;
  color: string | null;
  row: number | null;
  col: number | null;
}

export interface DeviceLayout {
  profile: string;
  columns: number;
  rows: { cells: LayoutCell[] }[];
}

export interface DeviceControls {
  keys: { code: string; control: string }[];
  notes: { note: number; control: string }[];
  encoders: Record<string, unknown>[];
  midi_encoders: Record<string, unknown>[];
  values: DeviceValueControl[];
  inventory: DeviceControlInventory[];
  banks: DeviceBank[];
  logical: string[];
}

export interface DeviceEntry {
  name: string;
  backend: string;
  profile: string;
  vendor_id: number;
  product_id: number;
  vendor_product: string;
  name_contains: string | null;
  detected: Record<string, unknown> | null;
  controls: DeviceControls;
  layout: DeviceLayout | null;
  bank_size: number;
  /** LED capabilities; `null` for devices without LEDs. */
  led?: DeviceLed | null;
}

export interface DeviceLedColor {
  /** Palette name (`green`, `cto`, …). */
  name: string;
  /** Index the device is sent for this colour. */
  index: number;
  /** Display colour of the swatch. */
  css: string;
}

export interface DeviceLed {
  protocol: 'asl-mk2' | 'midicraft-v2' | (string & {});
  palette: DeviceLedColor[];
  /** Notes with an LED; `null`: every key note of the profile. */
  notes: number[] | null;
  /** `percent`: brightness 0–127 is continuous; `steps`: off, dimmed (< 64), bright. */
  levels: 'percent' | 'steps';
  /** The device the fixed `[led]` functions drive. */
  output: boolean;
}

export interface DeviceLearnStatus {
  active: boolean;
  device?: string;
  bank?: number;
  channel?: number;
  current?: string | null;
  total?: number;
  index?: number;
  captured?: { note: number; control: string }[];
  paused?: boolean;
  error?: string | null;
  elapsed?: number;
  cancelled?: boolean;
  saved?: boolean;
  abandoned?: boolean;
}

export interface BackupEntry {
  id: string;
  size: number;
  modified: string;
  last_good: boolean;
}

export interface AuthStatus {
  pin_enabled: boolean;
  pin_set: boolean;
  authenticated: boolean;
}

export interface LearnResult {
  /** Resolved after the first event; stays ``any`` only on timeout/cancel with nothing captured. */
  kind: 'any' | 'key' | 'encoder';
  status: 'active' | 'captured' | 'timeout' | 'cancelled';
  control: string | null;
  device: string | null;
  raw: string | null;
  direction: number;
  detents: number;
  elapsed: number;
  timed_out: boolean;
  /**
   * A MIDI note no bank binds to a control yet: `control` is `null` and the
   * note and the channel it arrived on are named here, so the surface can bind
   * it to a clicked field (`bindDeviceLearn`).
   */
  note?: number | null;
  channel?: number | null;
}

export interface DeviceLearnBindResult {
  saved: true;
  device: string;
  bank: number;
  control: string;
  channel: number;
  note: number;
  generation: number;
}

export type FieldType =
  | 'integer'
  | 'number'
  | 'boolean'
  | 'text'
  | 'enum'
  | 'color-index'
  | 'control-ref'
  | 'note'
  | 'note-list'
  | 'path'
  | 'led-level'
  | 'device-ref';

export type FieldScope = 'device' | 'mapping' | 'global';

/** One editable config field as published by `GET /api/config/schema`. */
export interface FieldSpec {
  /** TOML path; `*` stands for a dynamic key (profile, slot, palette colour). */
  path: string;
  group: string;
  scope: FieldScope;
  /** Unknown types are rendered read-only. */
  type: FieldType | (string & {});
  default: unknown;
  label: string;
  help: string;
  min?: number;
  max?: number;
  step?: number;
  /** `min` itself is invalid (`> min`). */
  min_exclusive?: boolean;
  /** Path of the field whose value is the exclusive lower bound. */
  min_ref?: string;
  /** Extra valid value outside the range (`0` = off). */
  off_value?: number;
  enum?: string[];
  unit?: string;
  visible_when?: { key: string; equals: unknown };
  advanced?: boolean;
  restart_required?: boolean;
  nullable?: boolean;
  /** `control-ref`: symbolic values besides a control name. */
  symbols?: string[];
  /** `control-ref`: what it points at; `device-ref`: `led` = devices with LEDs only. */
  ref_kind?: 'control' | 'modifier' | 'led';
  binding?: BindingKind;
  key_min?: number;
  key_max?: number;
  key_enum?: string[];
  /** LED function this note belongs to. */
  owner?: string;
  /**
   * Device whose LEDs a colour, level or LED-note field addresses: a sibling
   * parameter (`device`), `@led` (the `[led]` device) or `@profile` (profile in the path).
   */
  led_device?: string;
  /** Edited through the shared assignment model. */
  assignment?: boolean;
  /** Superseded by the signal graph; still read, but never offered as an input. */
  deprecated?: boolean;
}

// ---------------------------------------------------------------------------
// Signal graphs (`/api/graph/*`)

export type SignalType = 'bool' | 'pulse' | 'delta' | 'number';
export type NodeKind = 'source' | 'logic' | 'state' | 'effect' | 'display';

/** One port of a node type, as the runtime resolves it for a parameter set. */
export interface GraphPort {
  /** Id for wires and TOML (`pressed`). */
  name: string;
  direction: 'in' | 'out';
  type: SignalType;
  required: boolean;
  /** Wording for people (`gedrückt`); `name` where the daemon sent none. */
  label?: string;
  /** What the port does, one sentence. */
  help?: string;
}

/**
 * Ports of a type as a function of its parameters: `{n}` in `name` counts from
 * `start` for `count` (a number or `"$param"`), `type` may be `"$param"`, and a
 * rule with `when` applies only while that parameter has that value.
 */
export interface GraphPortRule {
  name: string;
  direction: 'in' | 'out';
  type: string;
  required: boolean;
  count?: number | string;
  start?: number;
  when?: { key: string; equals: unknown };
  label?: string;
  help?: string;
}

export interface GraphNodeType {
  id: string;
  category: string;
  kind: NodeKind;
  label: string;
  help: string;
  params: FieldSpec[];
  port_rules: GraphPortRule[];
  /** Ports with default parameters. */
  ports: GraphPort[];
}

export interface GraphCatalog {
  signals: SignalType[];
  types: GraphNodeType[];
  limits: { id_max_length: number; standard_id: string; step_factor: number };
}

/** One graph in the shape of `[graphs.<id>]`; a node is `{ type, ...params, x?, y? }`. */
export interface RawGraph {
  title?: string;
  nodes?: Record<string, Record<string, unknown>>;
  wires?: Record<string, string>;
}

export interface GraphStandard {
  /** True while `standard` is the active graph (implicit or stored). */
  active: boolean;
  graph: RawGraph;
  notes: string[];
  /**
   * Catalog paths of the settings behind each node's parameters (node id to
   * `led.fine_note`, ...).  Only nodes that exist and have such fields are
   * listed: toggle and modifier nodes never, the LED nodes only while the LED
   * output is on.
   */
  settings: Record<string, string[]>;
}

export interface GraphNodeState {
  out: Record<string, boolean | number>;
  state: Record<string, unknown>;
}

export interface GraphLive {
  signals: Record<string, boolean | number>;
  graphs: Record<
    string,
    { active: boolean; fault: string | null; nodes: Record<string, GraphNodeState> }
  >;
}

/** One output change from `graph_signals.changes`, in evaluation order. */
export interface GraphSignalChange {
  ts: number;
  node: string;
  port: string;
  value: boolean | number;
}

/** `graph_signals` event: changed outputs, pulses and steps since the last one, named signals. */
export interface GraphSignalsEvent {
  graph: string;
  nodes: Record<string, Record<string, boolean | number>>;
  signals: Record<string, boolean | number>;
  events?: Record<string, Record<string, boolean | number>>;
  /** Unix seconds of this message (newer daemons). */
  ts?: number;
  /** Every output change since the last message, in evaluation order (newer daemons). */
  changes?: GraphSignalChange[];
}

export interface ConfigSchema {
  version: number;
  /** Colour name → colour index, for previews. */
  color_names: Record<string, number>;
  fields: FieldSpec[];
}

export interface ConfigSnapshot {
  config: Record<string, unknown>;
  /** Generation from the ETag header, `null` when the daemon sent none. */
  generation: number | null;
}

function parseGeneration(etag: string | null): number | null {
  if (!etag) return null;
  const text = etag.replace(/^W\//, '').replace(/"/g, '').trim();
  return /^\d+$/.test(text) ? Number(text) : null;
}

export interface ApiClientOptions {
  baseUrl?: string;
  fetchImpl?: typeof fetch;
  onUnauthorized?: (() => void) | null;
}

export class ApiClient {
  private readonly baseUrl: string;
  private readonly fetchImpl: typeof fetch;
  onUnauthorized: (() => void) | null;

  constructor(options: ApiClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? '').replace(/\/$/, '');
    this.onUnauthorized = options.onUnauthorized ?? null;
    const impl = options.fetchImpl ?? fetch;
    // Bind explicitly: calling a stored fetch as a method sets `this` to the
    // client and Chrome rejects it with "Illegal invocation".
    this.fetchImpl = (input, init) => impl(input, init);
  }

  private async request<T>(
    method: string,
    path: string,
    body?: unknown,
  ): Promise<T> {
    return (await this.requestRaw<T>(method, path, body)).payload;
  }

  private async requestRaw<T>(
    method: string,
    path: string,
    body?: unknown,
    extraHeaders: Record<string, string> = {},
  ): Promise<{ payload: T; etag: string | null }> {
    const headers: Record<string, string> = {
      Accept: 'application/json',
      'Accept-Language': language(),
      ...extraHeaders,
    };
    if (method !== 'GET' && method !== 'HEAD') {
      headers['Content-Type'] = 'application/json';
      headers[REQUEST_HEADER] = '1';
    }

    const request = `${method} ${path}`;
    const failNetwork = (error: unknown): never => {
      const detail = error instanceof Error ? error.message : 'Netzwerkfehler';
      console.warn(`[ma2pi] ${request}: ${detail}`);
      throw new ApiError(0, 'network_error', detail, undefined, undefined, request);
    };

    // A rejection here never returns: `never` drops out of the promise type,
    // so `response` and `text` stay definitely assigned. A `never` call inside
    // `catch` does not, and svelte-check then reports use before assignment.
    const response = await this.fetchImpl(`${this.baseUrl}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    }).catch(failNetwork);

    // The server may already have stored the write. A drop while reading the
    // body is the same failure as a drop before the status line.
    const text = await response.text().catch(failNetwork);
    let payload: unknown = null;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = null;
      }
    }

    if (!response.ok) {
      const failure = (payload ?? {}) as Partial<ApiErrorPayload>;
      const headerRetry = response.headers?.get?.('Retry-After');
      const parsedHeader =
        headerRetry !== null && headerRetry !== undefined && headerRetry !== ''
          ? Number(headerRetry)
          : undefined;
      const retryAfter =
        typeof failure.retry_after === 'number' && Number.isFinite(failure.retry_after)
          ? failure.retry_after
          : parsedHeader !== undefined && Number.isFinite(parsedHeader)
            ? parsedHeader
            : undefined;
      const detail =
        failure.detail ??
        (response.status === 429 && failure.error === 'pin_locked' && retryAfter !== undefined
          ? `Zu viele Fehlversuche – bitte ${retryAfter} s warten`
          : response.statusText);
      if (response.status === 401 && path !== '/api/auth/login') {
        this.onUnauthorized?.();
      }
      throw new ApiError(
        response.status,
        failure.error ?? 'http_error',
        detail,
        failure.field,
        retryAfter,
      );
    }
    return { payload: payload as T, etag: response.headers?.get?.('ETag') ?? null };
  }

  version(): Promise<VersionInfo> {
    return this.request<VersionInfo>('GET', '/api/version');
  }

  async checkVersion(): Promise<VersionInfo> {
    const info = await this.version();
    if (info.api !== EXPECTED_API_VERSION) {
      throw new VersionMismatchError(EXPECTED_API_VERSION, info.api);
    }
    return info;
  }

  status(): Promise<StatusInfo> {
    return this.request<StatusInfo>('GET', '/api/status');
  }

  network(): Promise<NetworkStatus> {
    return this.request<NetworkStatus>('GET', '/api/network');
  }

  validateNetwork(candidate: NetworkCandidate): Promise<NetworkValidation> {
    return this.request<NetworkValidation>('POST', '/api/network/validate', candidate);
  }

  applyNetwork(candidate: NetworkCandidate): Promise<NetworkApplyResult> {
    return this.request<NetworkApplyResult>('PUT', '/api/network', candidate);
  }

  confirmNetwork(): Promise<NetworkStatus> {
    return this.request<NetworkStatus>('POST', '/api/network/confirm', {});
  }

  rollbackNetwork(): Promise<NetworkStatus> {
    return this.request<NetworkStatus>('POST', '/api/network/rollback', {});
  }

  recovery(): Promise<RecoveryStatus> {
    return this.request<RecoveryStatus>('GET', '/api/recovery');
  }

  saveRecovery(settings: RecoverySettings): Promise<RecoveryStatus> {
    return this.request<RecoveryStatus>('PUT', '/api/recovery', settings);
  }

  authStatus(): Promise<AuthStatus> {
    return this.request<AuthStatus>('GET', '/api/auth/status');
  }

  login(pin: string): Promise<{ ok: boolean }> {
    return this.request<{ ok: boolean }>('POST', '/api/auth/login', { pin });
  }

  logout(): Promise<{ ok: boolean }> {
    return this.request<{ ok: boolean }>('POST', '/api/auth/logout', {});
  }

  config(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('GET', '/api/config');
  }

  /** The field catalog; independent of values and cacheable. */
  configSchema(): Promise<ConfigSchema> {
    return this.request<ConfigSchema>('GET', '/api/config/schema');
  }

  /** Tell the daemon which graph this tab has open. An empty graph leaves. */
  wiringPresence(body: {
    id: string;
    name: string;
    graph: string;
    touch?: { kind: 'node' | 'wire'; id: string } | null;
    written?: { kind: 'node' | 'wire'; id: string }[];
  }): Promise<{ session: unknown; sessions: unknown[] }> {
    return this.request('POST', '/api/wiring/presence', body);
  }

  /** The configuration together with the generation it was read at (ETag). */
  async configSnapshot(): Promise<ConfigSnapshot> {
    const { payload, etag } = await this.requestRaw<Record<string, unknown>>(
      'GET',
      '/api/config',
    );
    return { config: payload, generation: parseGeneration(etag) };
  }

  /**
   * Merge patch for the configuration.  With `generation` the daemon rejects the
   * write (412 `stale_config`) when the configuration changed since it was read.
   */
  async updateConfig(
    patch: Record<string, unknown>,
    options: { generation?: number | null } = {},
  ): Promise<Record<string, unknown>> {
    const extra: Record<string, string> = {};
    if (options.generation !== undefined && options.generation !== null) {
      extra['If-Match'] = `"${options.generation}"`;
    }
    return (await this.requestRaw<Record<string, unknown>>('PUT', '/api/config', patch, extra))
      .payload;
  }

  validateConfig(patch: Record<string, unknown>): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('POST', '/api/config/validate', patch);
  }

  testConnection(body: Record<string, unknown>): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('POST', '/api/test-connection', body);
  }

  async devices(): Promise<DeviceEntry[]> {
    const body = await this.request<{ devices: DeviceEntry[] }>('GET', '/api/devices');
    return body.devices;
  }

  deviceLearnStatus(): Promise<DeviceLearnStatus> {
    return this.request<DeviceLearnStatus>('GET', '/api/device-learn');
  }

  startDeviceLearn(device: string, bank: number, control?: string): Promise<DeviceLearnStatus> {
    return this.request<DeviceLearnStatus>('POST', '/api/device-learn/start', {
      device,
      bank,
      ...(control ? { control } : {}),
    });
  }

  skipDeviceLearn(): Promise<DeviceLearnStatus> {
    return this.request<DeviceLearnStatus>('POST', '/api/device-learn/skip', {});
  }

  cancelDeviceLearn(): Promise<{ cancelled: boolean }> {
    return this.request<{ cancelled: boolean }>('POST', '/api/device-learn/cancel', {});
  }

  finishDeviceLearn(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('POST', '/api/device-learn/finish', {});
  }

  /** Bind one captured MIDI note to a control and save immediately (no guided session). */
  bindDeviceLearn(body: {
    device: string;
    bank: number;
    control: string;
    channel: number;
    note: number;
  }): Promise<DeviceLearnBindResult> {
    return this.request<DeviceLearnBindResult>('POST', '/api/device-learn/bind', body);
  }

  async backups(): Promise<BackupEntry[]> {
    const body = await this.request<{ backups: BackupEntry[] }>('GET', '/api/backups');
    return body.backups;
  }

  createBackup(): Promise<BackupEntry> {
    return this.request<BackupEntry>('POST', '/api/backups', {});
  }

  restoreBackup(id: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      'POST',
      `/api/backups/${encodeURIComponent(id)}/restore`,
      {},
    );
  }

  power(): Promise<PowerStatus> {
    return this.request<PowerStatus>('GET', '/api/power');
  }

  /** Power the Pi off; the daemon answers 202 shortly before it goes down. */
  shutdown(): Promise<PowerStatus> {
    return this.request<PowerStatus>('POST', '/api/power/shutdown', { confirm: true });
  }

  /** Retrigger the MA MIDI-remote table sync. */
  retriggerMidiSync(): Promise<MidiRemoteStatus> {
    return this.request<MidiRemoteStatus>('POST', '/api/midi-remote/sync', {});
  }

  /** Node types of the signal graphs: ports, parameters and port rules. */
  graphNodes(): Promise<GraphCatalog> {
    return this.request<GraphCatalog>('GET', '/api/graph/nodes');
  }

  /** The implicit standard graph, computed from the current configuration. */
  async graphStandard(): Promise<GraphStandard> {
    const standard = await this.request<Omit<GraphStandard, 'settings'> & Partial<GraphStandard>>(
      'GET',
      '/api/graph/standard',
    );
    // An older daemon sends no `settings`: the view then has no editable fields.
    return { ...standard, settings: standard.settings ?? {} };
  }

  /**
   * Remove a stored `graphs.standard` so the compiled default applies again.
   * Body is `{}`; the daemon answers `{ reset: true, generation, config }` when it changed,
   * or `{ reset: false, generation, detail }` when there was nothing to remove.
   */
  resetStandardGraph(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('POST', '/api/graph/standard/reset', {});
  }

  /** Output values and states of the loaded graphs (all, or just `graph`). */
  graphState(graph?: string): Promise<GraphLive> {
    const query = graph === undefined ? '' : `?graph=${encodeURIComponent(graph)}`;
    return this.request<GraphLive>('GET', `/api/graph/state${query}`);
  }

  /** Take or renew the ten-second lease that makes the daemon publish `graph_signals`. */
  graphWatch(graph: string): Promise<{ graph: string; expires_in: number }> {
    return this.request<{ graph: string; expires_in: number }>('POST', '/api/graph/watch', {
      graph,
    });
  }

  startLearn(kind: 'any' | 'key' | 'encoder', device?: string): Promise<LearnResult> {
    return this.request<LearnResult>('POST', '/api/learn/start', { kind, device });
  }

  cancelLearn(): Promise<{ cancelled: boolean; learn: LearnResult | null }> {
    return this.request<{ cancelled: boolean; learn: LearnResult | null }>(
      'POST',
      '/api/learn/cancel',
      {},
    );
  }
}
