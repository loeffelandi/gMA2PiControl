/**
 * Shared configuration state of the mapping and device tabs.
 *
 * One store holds the configuration, the device list, the generation the
 * configuration was read at, the selected device and bank and the save state.
 * Both tabs read and write exclusively through it, so a change saved in one tab
 * is visible in the other without reloading, and a stale draft is detected
 * before it overwrites a newer configuration.
 */

import {
  ApiError,
  type ApiClient,
  type ConfigSchema,
  type GraphCatalog,
  type DeviceEntry,
  type DeviceLearnStatus,
  type DevicePresence,
  type LearnResult,
} from './api';
import { tFill } from './locale.svelte';
import {
  AssignmentError,
  buildAssignPatch,
  buildBankSettingsPatch,
  buildDeletePatch,
  defaultScope,
  describeAssignment,
  describeConflict,
  encoderSlotsInUse,
  hasEntryIn,
  keyFromRaw,
  mergePatches,
  resolveAssignment,
  SOURCE_LABELS,
  type AnyConfig,
  type Assignment,
  type AssignOptions,
  type BankSettingsInput,
  type Patch,
  type ResolvedAssignment,
  type Scope,
} from './assignment';
import { buildBankSelectPatch, type BankSelectInput } from './bankSelect';
import { controlRef, controlsOf, type ControlInfo } from './deviceControls';
import { mapFieldError, type ErrorTarget } from './graph/errors';
import type { GraphTouches } from './graph/model';
import { readPresenceId, sessionPieces } from './graph/presence';
import { errorMessage, notify } from './notify.svelte';
import { WiringDrafts } from './graph/wiring.svelte';
import { SettingsDrafts } from './settings/drafts.svelte';
import type { StatusStore } from './status';

/** A rejected write.  `field` is the config path the daemon reported, if any. */
export class SaveError extends Error {
  readonly field: string | null;
  readonly stale: boolean;

  constructor(message: string, options: { field?: string | null; stale?: boolean } = {}) {
    super(message);
    this.name = 'SaveError';
    this.field = options.field ?? null;
    this.stale = options.stale ?? false;
  }
}

export interface FieldError {
  field: string;
  message: string;
}

/** An entry that no visible device accounts for; see `ConfigStore.orphans`. */
export interface OrphanEntry {
  /** Unique key of the entry. */
  id: string;
  /** What the entry is about: a control, or an encoder slot. */
  control: string;
  text: string;
  /** Set for a screen-encoder slot without encoder. */
  slot?: number;
}

type ConflictChoice = 'reload' | 'discard';

/** Origin label with the bank offset, e.g. "geerbt mit Bank-Offset (Offset +5)". */
export function sourceText(resolved: ResolvedAssignment): string {
  return `${SOURCE_LABELS[resolved.source]}${
    resolved.offset ? tFill(' (Offset +{n})', { n: resolved.offset }) : ''
  }`;
}

function errorText(cause: unknown, fallback: string): string {
  return errorMessage(cause, fallback);
}

/** One reload tries this many times when the browser could not reach the daemon. */
const RELOAD_ATTEMPTS = 3;
/** Pause between those attempts, long enough for a short burst to settle. */
const RELOAD_RETRY_MS = 200;

/**
 * Browser messages that are nothing but a failed `fetch`.
 * Chrome, Safari and Firefox each use their own sentence.
 */
const FETCH_FAILURE_MESSAGES = new Set([
  'Failed to fetch',
  'Load failed',
  'Network request failed',
  'NetworkError when attempting to fetch resource.',
]);

function wait(ms: number): Promise<void> {
  return new Promise((resolve) => {
    setTimeout(resolve, ms);
  });
}

/** A transport failure, not a daemon response. `ApiError` carries the browser text in `detail`. */
function isFetchFailure(cause: unknown): boolean {
  if (cause instanceof TypeError) return true;
  const message = fetchFailureText(cause);
  return message !== null && FETCH_FAILURE_MESSAGES.has(message);
}

function fetchFailureText(cause: unknown): string | null {
  if (cause instanceof ApiError) {
    if (cause.code !== 'network_error') return null;
    return cause.detail.trim();
  }
  if (cause instanceof Error) return cause.message.trim();
  if (typeof cause === 'string') return cause.trim();
  return null;
}

export class ConfigStore {
  config = $state.raw<AnyConfig | null>(null);
  devices = $state.raw<DeviceEntry[]>([]);
  presence = $state.raw<Record<string, DevicePresence>>({});
  generation = $state<number | null>(null);
  loading = $state(false);
  loaded = $state(false);
  saving = $state(false);
  error = $state<string | null>(null);
  fieldError = $state<FieldError | null>(null);
  /** True after a write was rejected because the configuration moved on. */
  conflict = $state(false);
  /** Bumps when the user discards a draft after a conflict; tabs close dialogs. */
  discardEpoch = $state(0);
  selectedDevice = $state<string | null>(null);
  bank = $state(1);
  /** Field catalog of `GET /api/config/schema`; `null` until loaded. */
  schema = $state.raw<ConfigSchema | null>(null);
  schemaError = $state<string | null>(null);
  /** Unsaved edits of the settings sections, kept across tab switches. */
  readonly drafts = new SettingsDrafts();
  /** Unsaved edits of the signal graphs, with undo and redo per graph. */
  readonly wiring = new WiringDrafts(() => this.config?.graphs);
  /** Node types of the signal graphs (`GET /api/graph/nodes`); `null` until loaded. */
  graphCatalog = $state.raw<GraphCatalog | null>(null);
  graphCatalogError = $state<string | null>(null);
  /** Control detection session (`/api/learn`), fed by `learn` events. */
  learn = $state.raw<LearnResult | null>(null);
  /** Note learning session (`/api/device-learn`), fed by `device_learn` events. */
  deviceLearn = $state.raw<DeviceLearnStatus | null>(null);
  learnError = $state<string | null>(null);
  /** Control the last detection captured, until a tab takes it over. */
  detectedControl = $state<{ control: string; device: string | null } | null>(null);

  private readonly api: ApiClient;
  private unsubscribe: (() => void) | null = null;
  /** External generation reloads share one flight; a newer generation waits for it. */
  private externalReload: Promise<void> | null = null;
  private followed: StatusStore | null = null;
  /** Graphs whose draft stays put until the user answers the canvas question. */
  private canvasHold = new Set<string>();
  private frameToken = 0;
  /** Open when a dirty draft meets a stored change on the same node or wire. */
  canvasQuestion = $state.raw<Record<string, GraphTouches> | null>(null);
  /** Asks the open canvas to frame itself after a clean reload or taking the stored graph. */
  canvasFrame = $state.raw<{ token: number; graphs: string[] } | null>(null);
  private seenLearn: LearnResult | null = null;
  private seenDeviceLearn: DeviceLearnStatus | null = null;
  private deviceLearnRevision = 0;

  constructor(api: ApiClient, status?: StatusStore) {
    this.api = api;
    if (status) this.attach(status);
  }

  /** Follow device presence and external configuration changes of the daemon. */
  attach(status: StatusStore): void {
    this.detach();
    this.followed = status;
    const apply = (): void => {
      this.presence = status.state.status?.presence ?? {};
      this.adoptLearn(status.state.learn, status.state.deviceLearn);
      this.ensureSelection();
      this.reloadIfGenerationMoved(status);
    };
    apply();
    this.unsubscribe = status.subscribe(apply);
  }

  /** Take over learn states that arrived as events (identity change only). */
  private adoptLearn(learn: LearnResult | null, deviceLearn: DeviceLearnStatus | null): void {
    if (learn !== this.seenLearn) {
      this.seenLearn = learn;
      this.setLearn(learn);
    }
    if (deviceLearn !== this.seenDeviceLearn) {
      this.seenDeviceLearn = deviceLearn;
      if (deviceLearn) this.setDeviceLearn(deviceLearn);
    }
  }

  private setDeviceLearn(next: DeviceLearnStatus): void {
    this.deviceLearnRevision += 1;
    this.deviceLearn = next;
  }

  private setLearn(learn: LearnResult | null): void {
    this.learn = learn;
    if (learn?.status === 'captured' && learn.control) {
      this.detectedControl = { control: learn.control, device: learn.device ?? null };
    }
  }

  detach(): void {
    this.unsubscribe?.();
    this.unsubscribe = null;
  }

  /** Devices the devices tab offers: the ones the daemon currently sees. */
  get visibleDevices(): DeviceEntry[] {
    return this.devices.filter((device) => {
      const state = this.presence[device.name];
      return state ? state.seen : device.detected !== null;
    });
  }

  get device(): DeviceEntry | null {
    return this.visibleDevices.find((entry) => entry.name === this.selectedDevice) ?? null;
  }

  /** Banks of the selected device, never empty. */
  get banks(): { number: number; channel: number }[] {
    const banks = this.device?.controls.banks ?? [];
    return banks.length ? banks : [{ number: 1, channel: 1 }];
  }

  async load(): Promise<void> {
    if (this.loading) return;
    this.loading = true;
    this.error = null;
    try {
      await this.fetchAll();
      this.loaded = true;
    } catch (cause) {
      this.error = errorText(cause, 'Laden fehlgeschlagen');
      notify.error({ key: 'config-load', title: 'Laden fehlgeschlagen', text: this.error });
    } finally {
      this.loading = false;
    }
  }

  /** Re-read configuration and devices without a loading state. */
  async reload(): Promise<void> {
    try {
      await this.fetchAllRetrying();
      this.error = null;
      notify.clearKey('config-load');
    } catch (cause) {
      this.error = errorText(cause, 'Laden fehlgeschlagen');
      notify.error({ key: 'config-load', title: 'Laden fehlgeschlagen', text: this.error });
    }
  }

  /**
   * One reload for a burst of external generations. A flight already running
   * is left alone; when it ends, a generation that moved again starts one more.
   */
  private reloadIfGenerationMoved(status: StatusStore): void {
    if (!this.externalGenerationMoved(status) || this.externalReload) return;
    this.externalReload = this.pumpExternalReload(status).finally(() => {
      this.externalReload = null;
    });
  }

  private externalGenerationMoved(status: StatusStore): boolean {
    const external = status.state.configGeneration;
    return (
      external !== null &&
      this.generation !== null &&
      external !== this.generation &&
      !this.saving &&
      !this.loading &&
      this.loaded
    );
  }

  private async pumpExternalReload(status: StatusStore): Promise<void> {
    while (this.externalGenerationMoved(status)) {
      const seen = status.state.configGeneration;
      const before = this.generation;
      await this.reload();
      if (this.error !== null) {
        // Retries already ran. Stop once this attempt's generation is still current.
        if (status.state.configGeneration === seen) return;
        continue;
      }
      if (this.generation === before) return;
    }
  }

  /** Re-read the configuration for the open canvas. A dirty draft is asked first. */
  async reloadCanvas(graphId: string): Promise<void> {
    if (this.wiring.dirty(graphId)) this.canvasHold.add(graphId);
    await this.reload();
    if (this.error !== null) {
      this.canvasHold.delete(graphId);
      return;
    }
    if (this.wiring.dirty(graphId)) return;
    this.canvasHold.delete(graphId);
    this.requestFrame([graphId]);
  }

  /** Keep this graph's draft. Its own edits win on the pieces both sides changed. */
  keepCanvasDraft(graphId: string): void {
    this.wiring.rebaseHeld([graphId]);
    this.releaseCanvasQuestion(graphId);
  }

  /** Drop this graph's draft and show the stored graph on the canvas. */
  takeStoredCanvas(graphId: string): void {
    this.wiring.discard([graphId]);
    this.releaseCanvasQuestion(graphId);
    this.requestFrame([graphId]);
  }

  /** Drop the draft and close the question for this graph. Other graphs stay. */
  discardCanvas(graphId: string): void {
    this.wiring.discard([graphId]);
    this.releaseCanvasQuestion(graphId);
  }

  private heldIds(): Set<string> {
    const hold = new Set(this.wiring.overlappingIds());
    for (const id of this.canvasHold) if (this.wiring.dirty(id)) hold.add(id);
    return hold;
  }

  private requestFrame(graphs: string[]): void {
    this.frameToken += 1;
    this.canvasFrame = { token: this.frameToken, graphs };
  }

  private questionKey(graphId: string): string {
    return `wiring-overlap:${graphId}`;
  }

  private releaseCanvasQuestion(graphId: string): void {
    this.canvasHold.delete(graphId);
    notify.clearKey(this.questionKey(graphId));
    if (!this.canvasQuestion || !(graphId in this.canvasQuestion)) return;
    const next = { ...this.canvasQuestion };
    delete next[graphId];
    this.canvasQuestion = Object.keys(next).length > 0 ? next : null;
  }

  private syncCanvasQuestion(hold: ReadonlySet<string>): void {
    const graphs: Record<string, GraphTouches> = {};
    for (const id of hold) {
      if (!this.wiring.dirty(id)) {
        this.canvasHold.delete(id);
        continue;
      }
      graphs[id] = this.wiring.overlap(id) ?? { nodes: [], wires: [] };
    }
    for (const id of Object.keys(this.canvasQuestion ?? {})) {
      if (!(id in graphs)) notify.clearKey(this.questionKey(id));
    }
    if (Object.keys(graphs).length === 0) {
      this.canvasQuestion = null;
      return;
    }
    this.canvasQuestion = graphs;
    for (const [id, touch] of Object.entries(graphs)) {
      notify.warning({
        key: this.questionKey(id),
        title: 'Entwurf und gespeicherter Stand',
        text: this.questionText(id, touch),
        actions: [
          { label: 'Entwurf behalten', run: () => this.keepCanvasDraft(id) },
          { label: 'Fläche übernehmen', run: () => this.takeStoredCanvas(id) },
        ],
      });
    }
  }

  private questionText(graphId: string, touch: GraphTouches): string {
    const names = this.namesFor(graphId, touch);
    const node = touch.nodes[0];
    const wire = touch.wires[0];
    const piece = node ? `den Knoten ${node}` : wire ? `die Leitung ${wire}` : '';
    const actor =
      names.length === 0
        ? node
          ? `Der Knoten ${node} wurde gespeichert.`
          : wire
            ? `Die Leitung ${wire} wurde gespeichert.`
            : 'Der Graph wurde gespeichert.'
        : names.length === 1
          ? `${names[0]} hat ${piece || 'denselben Graphen'} geändert.`
          : `${names.join(' und ')} haben ${piece || 'denselben Graphen'} geändert.`;
    return `${actor} Entwurf behalten oder die Fläche auf den gespeicherten Stand setzen?`;
  }

  /** Sessions whose touch or last write meets this overlap. A bystander stays unnamed. */
  private namesFor(graphId: string, touch: GraphTouches): string[] {
    const pieces = new Set([
      ...touch.nodes.map((id) => `node:${id}`),
      ...touch.wires.map((id) => `wire:${id}`),
    ]);
    if (pieces.size === 0) return [];
    const self = readPresenceId();
    const sessions = this.followed?.state.wiringSessions ?? [];
    const names: string[] = [];
    for (const session of sessions) {
      if (session.graph !== graphId || session.id === self) continue;
      const hit = sessionPieces(session).some((item) => pieces.has(`${item.kind}:${item.id}`));
      if (hit && !names.includes(session.name)) names.push(session.name);
    }
    return names;
  }

  /** A failed fetch is retried; a daemon error is shown at once. */
  private async fetchAllRetrying(): Promise<void> {
    let cause: unknown;
    for (let attempt = 1; attempt <= RELOAD_ATTEMPTS; attempt += 1) {
      try {
        await this.fetchAll();
        return;
      } catch (error) {
        cause = error;
        if (attempt >= RELOAD_ATTEMPTS || !isFetchFailure(error)) break;
        await wait(RELOAD_RETRY_MS);
      }
    }
    throw cause;
  }

  private async fetchAll(): Promise<void> {
    const [snapshot, devices] = await Promise.all([
      this.api.configSnapshot(),
      this.api.devices(),
    ]);
    this.config = snapshot.config as AnyConfig;
    this.drafts.prune(this.config);
    const hold = new Set(this.wiring.overlappingIds());
    for (const id of this.canvasHold) if (this.wiring.dirty(id)) hold.add(id);
    this.wiring.prune(hold);
    this.syncCanvasQuestion(hold);
    this.generation = snapshot.generation;
    this.devices = devices;
    this.ensureSelection();
  }

  async refreshDevices(): Promise<void> {
    try {
      this.devices = await this.api.devices();
      this.ensureSelection();
    } catch (cause) {
      this.error = errorText(cause, 'Laden fehlgeschlagen');
      notify.error({ key: 'config-load', title: 'Geräte laden fehlgeschlagen', text: this.error });
    }
  }

  /** Keep device and bank valid for the devices currently visible. */
  ensureSelection(): void {
    const visible = this.visibleDevices;
    if (!visible.some((entry) => entry.name === this.selectedDevice)) {
      this.selectedDevice = visible[0]?.name ?? null;
    }
    const banks = this.device?.controls.banks ?? [];
    if (banks.length && !banks.some((entry) => entry.number === this.bank)) {
      this.bank = banks[0].number;
    }
  }

  selectDevice(name: string): void {
    if (this.selectedDevice === name) return;
    this.selectedDevice = name;
    this.ensureSelection();
  }

  selectBank(bank: number): void {
    this.bank = bank;
  }

  /**
   * Write a merge patch.  Sends the generation the configuration was read at;
   * on success the new configuration replaces the shared state.  Throws
   * `SaveError`; a stale write additionally sets `conflict`.
   */
  async save(patch: Patch): Promise<void> {
    this.saving = true;
    this.error = null;
    this.fieldError = null;
    this.conflict = false;
    try {
      const result = await this.api.updateConfig(patch, { generation: this.generation });
      const next = (result as { config?: AnyConfig } | undefined)?.config;
      const generation = (result as { generation?: unknown } | undefined)?.generation;
      if (next && typeof next === 'object') {
        this.config = next;
        this.drafts.prune(next);
        const written = writtenGraphs(patch);
        const hold = this.heldIds();
        for (const id of written) hold.delete(id);
        this.wiring.prune(hold);
        this.syncCanvasQuestion(hold);
        if (typeof generation === 'number') this.generation = generation;
        await this.refreshDevices();
      } else {
        await this.fetchAll();
      }
      notify.clearKey('stale-config');
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 412) {
        this.conflict = true;
        this.error = cause.detail || 'Die Konfiguration wurde inzwischen geändert.';
        notify.warning({
          key: 'stale-config',
          title: 'Konfiguration veraltet',
          text: 'Die Konfiguration wurde inzwischen an anderer Stelle geändert. Nichts wurde überschrieben.',
          testId: 'config-conflict',
          actions: [
            { label: 'Neu laden', run: () => void this.resolveConflict('reload') },
            { label: 'Verwerfen', run: () => void this.resolveConflict('discard') },
          ],
        });
        throw new SaveError(this.error, { stale: true });
      }
      if (isFetchFailure(cause)) {
        try {
          await this.fetchAllRetrying();
        } catch {
          // The follow-up read failed too. Report the original save error.
        }
        if (this.config !== null && patchContained(this.config, patch)) {
          this.error = null;
          this.fieldError = null;
          return;
        }
      }
      const message = errorText(cause, 'Speichern fehlgeschlagen');
      const field = cause instanceof ApiError ? (cause.field ?? null) : null;
      this.error = message;
      if (field) this.fieldError = { field, message };
      notify.error({
        title: 'Speichern fehlgeschlagen',
        text: message,
        field,
      });
      throw new SaveError(message, { field });
    } finally {
      this.saving = false;
    }
  }

  /** `reload` keeps open edits and retries on the fresh generation, `discard` drops them. */
  async resolveConflict(choice: ConflictChoice): Promise<void> {
    await this.reload();
    this.conflict = false;
    this.error = null;
    this.fieldError = null;
    notify.clearKey('stale-config');
    if (choice === 'discard') {
      this.discardEpoch += 1;
      this.drafts.discard();
      this.wiring.discard();
    }
  }

/** Load the field catalog once; a failure is reported, never thrown. */
  async loadSchema(): Promise<void> {
    if (this.schema) return;
    await this.fetchSchema(this.nextSchemaEpoch());
  }

  /** Load the node catalog once; a failure is reported, never thrown. */
  async loadGraphCatalog(): Promise<void> {
    if (this.graphCatalog) return;
    await this.fetchGraphCatalog(this.nextGraphEpoch());
  }

  /**
   * Re-read catalogs that are already on screen. A language change before the
   * first load does not ask the daemon (the PIN gate is not logged in yet).
   * Draft values stay; only the wording of labels and help is replaced.
   * The two catalogs have their own generation, so loading one does not drop
   * the other when both requests are in flight.
   */
  async reloadCatalogs(): Promise<void> {
    if (!this.schema && !this.graphCatalog) return;
    const schemaEpoch = this.schema ? this.nextSchemaEpoch() : 0;
    const graphEpoch = this.graphCatalog ? this.nextGraphEpoch() : 0;
    await Promise.all([
      this.schema ? this.fetchSchema(schemaEpoch) : Promise.resolve(),
      this.graphCatalog ? this.fetchGraphCatalog(graphEpoch) : Promise.resolve(),
    ]);
  }

  private schemaEpoch = 0;
  private graphEpoch = 0;

  private nextSchemaEpoch(): number {
    this.schemaEpoch += 1;
    return this.schemaEpoch;
  }

  private nextGraphEpoch(): number {
    this.graphEpoch += 1;
    return this.graphEpoch;
  }

  private async fetchSchema(epoch: number): Promise<void> {
    try {
      const schema = await this.api.configSchema();
      if (epoch !== this.schemaEpoch) return;
      this.schema = schema;
      this.schemaError = null;
    } catch (cause) {
      if (epoch !== this.schemaEpoch) return;
      if (cause instanceof ApiError && cause.status === 401) {
        this.schema = null;
        this.schemaError = null;
        return;
      }
      this.schemaError = errorText(cause, 'Feldkatalog nicht verfügbar');
      notify.error({
        key: 'schema',
        title: 'Feldkatalog nicht verfügbar',
        text: this.schemaError,
      });
    }
  }

  private async fetchGraphCatalog(epoch: number): Promise<void> {
    try {
      const catalog = await this.api.graphNodes();
      if (epoch !== this.graphEpoch) return;
      this.graphCatalog = catalog;
      this.graphCatalogError = null;
    } catch (cause) {
      if (epoch !== this.graphEpoch) return;
      if (cause instanceof ApiError && cause.status === 401) {
        this.graphCatalog = null;
        this.graphCatalogError = null;
        return;
      }
      this.graphCatalogError = errorText(cause, 'Knotenkatalog nicht verfügbar');
      notify.error({
        key: 'graph-catalog',
        title: 'Knotenkatalog nicht verfügbar',
        text: this.graphCatalogError,
      });
    }
  }

  /**
   * Save the drafts of the given graphs (all when omitted) in one write.  After
   * success the drafts and their undo history are gone; on a rejected write
   * they stay, and `wiringError` tells where the daemon found the problem.
   */
  async saveWiring(ids?: string[]): Promise<void> {
    const wanted = ids ?? this.wiring.dirtyIds;
    const patch = this.wiring.patch(wanted);
    if (!patch) {
      this.wiring.discard(wanted);
      return;
    }
    await this.save(patch);
    this.wiring.discard(wanted);
  }

  /**
   * Remove a stored `graphs.standard`.  Reloads the configuration afterwards.
   * Throws `SaveError`; the toast is already shown.
   */
  async resetStandard(): Promise<void> {
    this.saving = true;
    this.error = null;
    this.fieldError = null;
    try {
      const result = await this.api.resetStandardGraph();
      const next = (result as { config?: AnyConfig } | undefined)?.config;
      const generation = (result as { generation?: unknown } | undefined)?.generation;
      if (next && typeof next === 'object') {
        this.config = next;
        this.drafts.prune(next);
        this.wiring.discard(['standard']);
        const hold = this.heldIds();
        hold.delete('standard');
        this.wiring.prune(hold);
        this.syncCanvasQuestion(hold);
        if (typeof generation === 'number') this.generation = generation;
        await this.refreshDevices();
      } else {
        await this.fetchAll();
        this.wiring.discard(['standard']);
      }
      notify.clearKey('standard-reset');
    } catch (cause) {
      const message = errorText(cause, 'Zurücksetzen fehlgeschlagen');
      this.error = message;
      notify.error({
        key: 'standard-reset',
        title: 'Zurücksetzen fehlgeschlagen',
        text: message,
      });
      throw new SaveError(message);
    } finally {
      this.saving = false;
    }
  }

  /** Where the last rejected write belongs in a graph, if it concerns one. */
  get wiringError(): (ErrorTarget & { message: string }) | null {
    const field = this.fieldError;
    const target = field ? mapFieldError(field.field, field.message) : null;
    return target && field ? { ...target, message: field.message } : null;
  }

  clearError(): void {
    this.error = null;
    this.fieldError = null;
  }

  /** Drop everything, e.g. after logging out. */
  reset(): void {
    this.config = null;
    this.devices = [];
    this.schema = null;
    this.schemaError = null;
    this.drafts.discard();
    this.wiring.discard();
    this.graphCatalog = null;
    this.generation = null;
    this.loaded = false;
    this.selectedDevice = null;
    this.bank = 1;
    this.conflict = false;
    this.error = null;
    this.fieldError = null;
    this.learn = null;
    this.deviceLearn = null;
    this.detectedControl = null;
    this.seenLearn = null;
    this.seenDeviceLearn = null;
  }

  // -------------------------------------------------------------------------
  // Assignment model

  /** Controls of the selected device in the selected bank, one list for the devices tab. */
  get controls(): ControlInfo[] {
    return controlsOf(this.device, this.bank);
  }

  get midiRemoteEnabled(): boolean {
    return this.config?.midi_remote?.enabled === true;
  }

  get profile(): AnyConfig | null {
    const device = this.device;
    return device && this.config ? (this.config.profiles?.[device.profile] ?? null) : null;
  }

  /** Scope in which the viewed bank is read: the bank with inheritance from global. */
  get viewScope(): Scope {
    return this.device
      ? { kind: 'bank', device: this.device.name, bank: this.bank }
      : { kind: 'global' };
  }

  /** Effective assignment of a control in the viewed bank with source and conflicts. */
  resolve(control: ControlInfo, scope: Scope = this.viewScope): ResolvedAssignment {
    const device = this.device;
    if (!device) return resolveAssignment(this.config, scope, { device: '', control: control.id, bankSize: 1 });
    return resolveAssignment(this.config, scope, controlRef(device, control));
  }

  /** Scope a new edit starts in: where the effective entry lives, or the model default. */
  editScope(control: ControlInfo): Scope {
    const device = this.device;
    if (!device) return { kind: 'global' };
    const resolved = this.resolve(control);
    const sources = Object.values(resolved.layers)
      .filter((layer) => layer !== null)
      .map((layer) => layer!.source);
    if (resolved.assignment.kind === 'none') {
      return defaultScope(this.config, device.name, this.bank, controlRef(device, control));
    }
    if (resolved.assignment.kind === 'modifier') return { kind: 'global' };
    if (sources.includes('explicit-layer') && resolved.source === 'explicit-layer') {
      return { kind: 'bank', device: device.name, bank: this.bank };
    }
    return { kind: 'global' };
  }

  /** Text shown for the effective assignment of a control, `undefined` when free. */
  labelFor(control: ControlInfo): string | undefined {
    const resolved = this.resolve(control);
    const text = describeAssignment(resolved.assignment);
    if (text) return text;
    const note = (this.device?.controls.notes ?? []).find((entry) => entry.control === control.id)?.note;
    const led = this.config?.led;
    if (note !== undefined && led && (note === led.nipple_note || note === led.note)) return 'LED';
    return undefined;
  }

  /**
   * Entries no visible device accounts for: global entries whose control no visible
   * device offers (e.g. a device that is not connected), and screen-encoder slots
   * without an encoder.  They stay reachable so they can still be removed.
   */
  get orphans(): OrphanEntry[] {
    const known = new Set(
      this.visibleDevices.flatMap((entry) => controlsOf(entry, 1).map((item) => item.id)),
    );
    const mapping = this.config?.mapping ?? {};
    const out = new Map<string, string>();
    const note = (control: string, text: string): void => {
      if (known.has(control)) return;
      out.set(control, out.has(control) ? `${out.get(control)} · ${text}` : text);
    };
    for (const [control, raw] of Object.entries<AnyConfig>(mapping.keys ?? {})) {
      note(control, describeAssignment(keyFromRaw(raw)) ?? 'Taste');
    }
    for (const [control, raw] of Object.entries<AnyConfig>(mapping.playbacks ?? {})) {
      note(control, `Playback ${raw.page ?? '?'}/${raw.executor ?? '?'}`);
    }
    for (const control of Object.keys(mapping.modifiers ?? {})) note(control, 'Modifier');
    const entries: OrphanEntry[] = [...out.entries()].map(([control, text]) => ({
      id: control,
      control,
      text,
    }));
    const used = encoderSlotsInUse(this.config);
    for (const [key, value] of Object.entries<unknown>(mapping.screen_encoders ?? {})) {
      const slot = Number(key);
      if (value === null || value === undefined || used.has(slot)) continue;
      entries.push({
        id: `screen_encoders.${key}`,
        control: `Encoder-Slot ${key}`,
        text: `Screen-Encoder ${String(value)} ohne Encoder`,
        slot,
      });
    }
    return entries;
  }

  async removeOrphan(control: string): Promise<void> {
    await this.write(() =>
      buildDeletePatch(this.config, { kind: 'global' }, { device: '', control, bankSize: 1 }),
    );
  }

  /** Remove an orphaned entry, whatever it is: an assignment or a screen-encoder slot. */
  async removeOrphanEntry(entry: OrphanEntry): Promise<void> {
    if (entry.slot === undefined) {
      await this.removeOrphan(entry.control);
      return;
    }
    const slot = entry.slot;
    await this.write(() => ({ mapping: { screen_encoders: { [String(slot)]: null } } }));
  }

  /** Source and conflict text the devices tab shows next to an assignment. */
  markerFor(control: ControlInfo): { source: string | null; conflict: string | null } {
    const resolved = this.resolve(control);
    return {
      source: resolved.assignment.kind === 'none' ? null : sourceText(resolved),
      conflict: resolved.conflict ? describeConflict(resolved.conflict) : null,
    };
  }

  /** Does ``scope`` hold an entry the user can remove for ``control``? */
  removable(control: ControlInfo, scope: Scope): boolean {
    const device = this.device;
    if (!device) return false;
    const ref = controlRef(device, control);
    return hasEntryIn(this.config, scope, ref);
  }

  private async write(build: () => Patch): Promise<void> {
    let patch: Patch;
    try {
      patch = build();
    } catch (cause) {
      if (cause instanceof AssignmentError) {
        this.fieldError = { field: cause.field, message: cause.message };
        this.error = cause.message;
        throw new SaveError(cause.message, { field: cause.field });
      }
      throw cause;
    }
    await this.save(patch);
  }

  /**
   * Assign to one or more controls with the shared serializer.  `build` yields the
   * assignment per control and its index, so a multi assignment can step executors.
   */
  async assign(
    controls: ControlInfo[],
    scope: Scope,
    build: (control: ControlInfo, index: number) => Assignment,
    options: AssignOptions = {},
  ): Promise<void> {
    const device = this.device;
    if (!device) return;
    await this.write(() => {
      const replaceOverrideIn =
        options.replaceOverrideIn ?? { device: device.name, bank: this.bank };
      const patches = controls.map((control, index) =>
        buildAssignPatch(this.config, scope, controlRef(device, control), build(control, index), {
          replaceOverrideIn,
        }),
      );
      return mergePatches(...patches);
    });
  }

  /** Remove the explicit entry of the controls in ``scope``. */
  async remove(controls: ControlInfo[], scope: Scope): Promise<void> {
    const device = this.device;
    if (!device) return;
    await this.write(() =>
      mergePatches(
        ...controls.map((control) =>
          buildDeletePatch(this.config, scope, controlRef(device, control)),
        ),
      ),
    );
  }

  async saveBankSettings(input: Omit<BankSettingsInput, 'device' | 'profile'>): Promise<void> {
    const device = this.device;
    if (!device) return;
    await this.write(() =>
      buildBankSettingsPatch(this.config, { ...input, device: device.name, profile: device.profile }),
    );
  }

  async saveBankSelect(input: BankSelectInput): Promise<void> {
    await this.write(() => buildBankSelectPatch(input));
  }

  // -------------------------------------------------------------------------
  // Learn sessions

  get anyLearnActive(): boolean {
    return this.learn?.status === 'active' || this.deviceLearn?.active === true;
  }

  private async learnCall<T>(action: () => Promise<T>): Promise<T | null> {
    this.learnError = null;
    try {
      return await action();
    } catch (cause) {
      this.learnError = errorText(cause, 'Lernen fehlgeschlagen');
      return null;
    }
  }

  /**
   * Start a detection of either kind (the first event decides) for the learn
   * mode.  `busy` says another session holds the slot - also the short
   * key-up lock after a captured key - and is worth retrying; `failed` is
   * reported in `learnError`.
   */
  async startAnyLearn(device: string): Promise<'started' | 'busy' | 'failed'> {
    if (this.anyLearnActive) return 'busy';
    this.detectedControl = null;
    this.learnError = null;
    try {
      this.setLearn(await this.api.startLearn('any', device));
      return 'started';
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 409) return 'busy';
      this.learnError = errorText(cause, 'Lernen fehlgeschlagen');
      return 'failed';
    }
  }

  /**
   * Bind a captured note to a control of the viewed bank and save it at once.
   * Returns the daemon's message when it refuses (wrong channel, note taken),
   * `null` after the note was saved and the configuration was read again.
   */
  async bindDeviceNote(input: {
    device: string;
    bank: number;
    control: string;
    channel: number;
    note: number;
  }): Promise<string | null> {
    try {
      await this.api.bindDeviceLearn(input);
    } catch (cause) {
      return errorText(cause, 'Binden fehlgeschlagen');
    }
    await this.reload();
    return null;
  }

  /** Start control detection; only one session runs at a time. */
  async startLearn(kind: 'key' | 'encoder', device?: string): Promise<void> {
    if (this.anyLearnActive) {
      this.learnError = 'Es läuft bereits eine Lern-Sitzung.';
      return;
    }
    this.detectedControl = null;
    const started = await this.learnCall(() => this.api.startLearn(kind, device));
    if (started) this.setLearn(started);
  }

  async cancelLearn(): Promise<void> {
    const result = await this.learnCall(() => this.api.cancelLearn());
    if (!result) return;
    if (result.learn) this.setLearn(result.learn);
    else if (this.learn) this.setLearn({ ...this.learn, status: 'cancelled' });
  }

  clearDetectedControl(): void {
    this.detectedControl = null;
  }

  async startDeviceLearn(device: string, bank: number, control?: string): Promise<void> {
    if (this.anyLearnActive) {
      this.learnError = 'Es läuft bereits eine Lern-Sitzung.';
      return;
    }
    const next = await this.learnCall(() =>
      control ? this.api.startDeviceLearn(device, bank, control) : this.api.startDeviceLearn(device, bank),
    );
    if (next && typeof next.active === 'boolean') this.setDeviceLearn(next);
  }

  async skipDeviceLearn(): Promise<void> {
    const next = await this.learnCall(() => this.api.skipDeviceLearn());
    if (next && typeof next.active === 'boolean') this.setDeviceLearn(next);
  }

  async cancelDeviceLearn(): Promise<void> {
    const done = await this.learnCall(() => this.api.cancelDeviceLearn());
    if (done) this.setDeviceLearn({ active: false, cancelled: true });
  }

  async finishDeviceLearn(): Promise<void> {
    const done = await this.learnCall(() => this.api.finishDeviceLearn());
    if (done) {
      this.setDeviceLearn({ active: false, saved: true });
      await this.reload();
    }
  }

  /** One-off read after (re)connecting; events keep the state current afterwards. */
  async syncLearn(): Promise<void> {
    if (typeof this.api.deviceLearnStatus !== 'function') return;
    const revision = this.deviceLearnRevision;
    try {
      const status = await this.api.deviceLearnStatus();
      // An event that arrived while the read was in flight is newer than the snapshot.
      if (revision === this.deviceLearnRevision && status && typeof status.active === 'boolean') {
        this.setDeviceLearn(status);
      }
    } catch {
      // Events deliver the state; a missing snapshot is not an error.
    }
  }
}

/** True when applying the merge patch leaves the reread configuration unchanged. */
function patchContained(config: unknown, patch: Patch): boolean {
  return JSON.stringify(mergeValue(config, patch)) === JSON.stringify(config);
}

function mergeValue(target: unknown, patch: unknown): unknown {
  if (!isPlain(patch)) return patch;
  const result: Record<string, unknown> = isPlain(target) ? { ...target } : {};
  for (const [key, value] of Object.entries(patch)) {
    if (value === null) delete result[key];
    else result[key] = mergeValue(result[key], value);
  }
  return result;
}

function isPlain(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function writtenGraphs(patch: Patch): string[] {
  const graphs = (patch as { graphs?: unknown }).graphs;
  return graphs && typeof graphs === 'object' ? Object.keys(graphs) : [];
}
