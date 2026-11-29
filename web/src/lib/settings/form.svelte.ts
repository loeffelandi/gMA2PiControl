/**
 * State of one settings form: the draft, the effective values, the errors and
 * the save.  Sections and fields only render what this class derives; every
 * write goes through `ConfigStore.save`, the one path the assignment dialog
 * uses as well, so the same change always produces the same patch.
 */

import type { BindingKind, ConfigSchema, FieldSpec } from '../api';
import type { ConfigStore } from '../configStore.svelte';
import {
  buildPatch,
  dropChange,
  equalValues,
  getPath,
  resetField,
  setChange,
  type Changes,
} from './draft';
import { conditionPath, GATES, SAVE_WARNINGS, specForPath, type Gate } from './layout';
import { claimNotes, noteConflicts, type NoteClaim } from './notes';
import type { ControlOption } from './types';
import { validateValue } from './validate';

export interface FormOptions {
  store: ConfigStore;
  schema: ConfigSchema;
  /** Draft id; sections that share an id share their pending changes. */
  id: string;
  /** Profile `profiles.*` fields refer to (reactive getter). */
  profile?: () => string | null;
  /** Aufgelöste Bindungen of the live status (reactive getter). */
  bindings?: () => Partial<Record<BindingKind, string | null>> | undefined;
}

export class SettingsForm {
  /** Fields that need a daemon restart and were just saved. */
  restartPending = $state<string[]>([]);
  /** Shown when a save was refused before it left the browser. */
  blocked = $state(false);
  /** The last save of this form was refused by the daemon. */
  failed = $state(false);

  private readonly options: FormOptions;

  constructor(options: FormOptions) {
    this.options = options;
  }

  get store(): ConfigStore {
    return this.options.store;
  }

  get schema(): ConfigSchema {
    return this.options.schema;
  }

  get changes(): Changes {
    return this.store.drafts.changes(this.options.id);
  }

  get dirty(): boolean {
    return this.store.drafts.dirty(this.options.id);
  }

  get profile(): string | null {
    return this.options.profile?.() ?? null;
  }

  stored(path: string): unknown {
    return getPath(this.store.config, path);
  }

  /** Draft value, else the stored one, else the catalog default. */
  value(path: string): unknown {
    const spec = specForPath(this.schema, path);
    if (this.removedAbove(path)) return spec?.default;
    if (path in this.changes) {
      const draft = this.changes[path];
      return draft === null ? spec?.default : draft;
    }
    const stored = this.stored(path);
    return stored !== undefined ? stored : spec?.default;
  }

  set(path: string, value: unknown): void {
    this.restartPending = [];
    this.blocked = false;
    this.failed = false;
    // Editing a field of a table marked for removal takes the removal back.
    let changes = this.changes;
    for (const key of Object.keys(changes)) {
      if (changes[key] === null && path.startsWith(`${key}.`)) changes = dropChange(changes, key);
    }
    this.write(setChange(changes, path, value, this.stored(path)));
  }

  /** A table above `path` is marked for removal in the draft. */
  private removedAbove(path: string): boolean {
    return Object.entries(this.changes).some(
      ([key, value]) => value === null && path.startsWith(`${key}.`),
    );
  }

  // -- Optional tables (a profile without `led_feedback`) -----------------

  /** Whether the table exists as it will be saved: stored or being created. */
  declared(table: string): boolean {
    if (this.changes[table] === null) return false;
    if (Object.keys(this.changes).some((key) => key.startsWith(`${table}.`))) return true;
    return this.stored(table) !== undefined;
  }

  /**
   * Declare the table: take a pending removal back, else write its first key
   * explicitly so the table exists.
   */
  declare(table: string, key: string): void {
    if (this.changes[table] === null) {
      this.write(dropChange(this.changes, table));
      return;
    }
    const spec = specForPath(this.schema, `${table}.${key}`);
    if (spec) this.set(`${table}.${key}`, spec.default);
  }

  /** Mark the table for removal; its draft leaves are dropped with it. */
  removeTable(table: string): void {
    this.restartPending = [];
    this.blocked = false;
    let changes = this.changes;
    for (const key of Object.keys(changes)) {
      if (key.startsWith(`${table}.`)) changes = dropChange(changes, key);
    }
    this.write(setChange(changes, table, null, this.stored(table)));
  }

  reset(path: string): void {
    this.restartPending = [];
    this.blocked = false;
    this.write(resetField(this.changes, path, this.stored(path)));
  }

  private write(changes: Changes): void {
    this.store.drafts.set(this.options.id, changes);
  }

  discard(): void {
    this.restartPending = [];
    this.blocked = false;
    this.failed = false;
    this.store.drafts.discard(this.options.id);
    this.store.clearError();
  }

  // -- Visibility, gates, bindings ---------------------------------------

  visible(spec: FieldSpec, path: string): boolean {
    const condition = spec.visible_when;
    if (!condition) return true;
    const target = conditionPath(this.schema, spec, path);
    return target === null || this.value(target) === condition.equals;
  }

  /** The gate that makes this field without effect right now, if any. */
  inactiveGate(spec: FieldSpec): Gate | null {
    for (const gate of GATES) {
      if (!gate.covers(spec)) continue;
      const value = this.value(gate.field);
      if (gate.off ? gate.off(value) : value === false) return gate;
    }
    return null;
  }

  /** Control `auto`/a named binding resolves to; `undefined` when unknown. */
  resolved(spec: FieldSpec): string | null | undefined {
    if (!spec.binding) return undefined;
    const bindings = this.options.bindings?.();
    if (!bindings || !(spec.binding in bindings)) return undefined;
    return bindings[spec.binding] ?? null;
  }

  /** Controls a `control-ref` field may name. */
  controlOptions(spec: FieldSpec): ControlOption[] {
    const config = this.store.config;
    const ids = new Set<string>();
    if (spec.ref_kind === 'modifier') {
      const modifiers = getPath(config, 'mapping.modifiers');
      for (const key of Object.keys((modifiers as Record<string, unknown>) ?? {})) ids.add(key);
    } else {
      for (const device of this.store.devices) {
        for (const item of device.controls.inventory) ids.add(item.id);
        for (const id of device.controls.logical) ids.add(id);
      }
    }
    return [...ids].sort().map((id) => ({ id, label: id }));
  }

  // -- Notes -------------------------------------------------------------

  /** Notes the devices of `profile` report, for the note-list hint. */
  profileNotes(profile: string | null): number[] {
    if (!profile) return [];
    const notes = new Set<number>();
    for (const device of this.store.devices) {
      if (device.profile !== profile) continue;
      for (const entry of device.controls.notes) notes.add(entry.note);
      for (const bank of device.controls.banks) {
        for (const key of Object.keys(bank.notes)) notes.add(Number(key));
      }
    }
    return [...notes].sort((a, b) => a - b);
  }

  /** Conflict text per note field path, across every LED function. */
  noteConflicts(profile: string | null): Record<string, string> {
    const claims: NoteClaim[] = [];
    for (const spec of this.schema.fields) {
      if (!spec.owner) continue;
      if (spec.path.startsWith('profiles.')) {
        if (!profile) continue;
        const path = spec.path.replace('*', profile);
        claims.push({ path, owner: spec.owner, notes: claimNotes(this.value(path)) });
      } else {
        claims.push({ path: spec.path, owner: spec.owner, notes: claimNotes(this.value(spec.path)) });
      }
    }
    return noteConflicts(claims);
  }

  // -- Errors ------------------------------------------------------------

  minRef(spec: FieldSpec): number | undefined {
    if (!spec.min_ref) return undefined;
    const value = this.value(spec.min_ref);
    return typeof value === 'number' ? value : undefined;
  }

  /** Client-side check of the value as it will be sent. */
  localError(spec: FieldSpec, path: string): string | null {
    return validateValue(spec, this.value(path), { minRefValue: this.minRef(spec) });
  }

  /** Message of the daemon for exactly this field. */
  backendError(path: string): string | null {
    const error = this.store.fieldError;
    return this.failed && error && error.field === path ? error.message : null;
  }

  /** Texts of changes that may lock the user out; saved only after a confirmation. */
  warnings(): string[] {
    const texts: string[] = [];
    for (const [path, value] of Object.entries(this.changes)) {
      const text = value === null ? null : SAVE_WARNINGS[path]?.(value);
      if (text) texts.push(text);
    }
    return texts;
  }

  /** Changed paths the browser already knows will be refused. */
  invalidPaths(): string[] {
    const bad: string[] = [];
    for (const path of Object.keys(this.changes)) {
      const spec = specForPath(this.schema, path);
      if (!spec) continue;
      if (this.changes[path] === null) continue; // a reset always falls back to a valid default
      if (this.localError(spec, path) !== null) bad.push(path);
    }
    return bad;
  }

  // -- Save --------------------------------------------------------------

  async save(): Promise<boolean> {
    const pending = this.changes;
    if (Object.keys(pending).length === 0) return true;
    if (this.invalidPaths().length > 0) {
      this.blocked = true;
      return false;
    }
    this.blocked = false;
    this.failed = false;
    try {
      await this.store.save(buildPatch(pending));
    } catch {
      this.failed = true;
      return false; // the store keeps the message; the draft stays as typed
    }
    this.restartPending = Object.keys(pending).filter(
      (path) => specForPath(this.schema, path)?.restart_required,
    );
    // Keep edits made while the request was in flight.
    const rest = Object.fromEntries(
      Object.entries(this.changes).filter(([path, value]) => !equalValues(pending[path], value) || !(path in pending)),
    );
    this.write(rest);
    return true;
  }
}
