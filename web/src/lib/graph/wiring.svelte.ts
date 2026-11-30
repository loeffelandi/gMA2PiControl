/**
 * Unsaved edits of the signal graphs, kept in the shared `ConfigStore`.
 *
 * A graph that was changed has a draft model here; the stored graph stays
 * untouched until it is saved.  Every change is recorded for undo and redo of
 * that graph.  The patch is computed against the stored configuration at save
 * time, so a draft survives a reload after a conflict and only differences
 * are ever sent.  Drafts never reach the daemon before the user saves.
 */

import type { RawGraph } from '../api';
import { History } from './history';
import {
  diffGraphs,
  emptyGraph,
  fromRaw,
  graphTouches,
  normalise,
  rebase,
  toRaw,
  touchOverlap,
  uniqueId,
  type GraphModel,
  type GraphTouches,
} from './model';

type Drafts = Readonly<Record<string, GraphModel | null>>;

export class WiringDrafts {
  /** Draft per graph id; `null` marks a graph that is going to be deleted. */
  private all = $state.raw<Drafts>({});
  /** Bumps on every change, so `canUndo` and `canRedo` (plain maps) are reactive. */
  private revision = $state(0);
  /** The stored graph each draft started from, to carry the draft over when it changes. */
  private readonly bases = new Map<string, RawGraph | undefined>();
  private readonly histories = new Map<string, History<GraphModel | null>>();
  /** Graph whose title field should take the cursor once, set by `create`. */
  private titleFocusId: string | null = null;

  constructor(private readonly stored: () => Record<string, RawGraph> | undefined) {}

  private get storedGraphs(): Record<string, RawGraph> {
    return this.stored() ?? {};
  }

  /** Ids of the graphs that exist: stored ones without a deletion draft, plus new drafts. */
  get ids(): string[] {
    const ids = new Set(Object.keys(this.storedGraphs));
    for (const [id, draft] of Object.entries(this.all)) {
      if (draft === null) ids.delete(id);
      else ids.add(id);
    }
    return [...ids];
  }

  /** The graph as the editor shows it: the draft, else the stored one. */
  model(id: string): GraphModel | null {
    if (id in this.all) return this.all[id];
    const raw = this.storedGraphs[id];
    return raw === undefined ? null : fromRaw(raw);
  }

  /** The stored graph, without drafts. */
  storedModel(id: string): GraphModel | null {
    const raw = this.storedGraphs[id];
    return raw === undefined ? null : fromRaw(raw);
  }

  isNew(id: string): boolean {
    return !(id in this.storedGraphs);
  }

  isDeleted(id: string): boolean {
    return this.all[id] === null;
  }

  dirty(id?: string): boolean {
    return id === undefined ? this.dirtyIds.length > 0 : this.patch([id]) !== undefined;
  }

  get dirtyIds(): string[] {
    return Object.keys(this.all).filter((id) => this.patch([id]) !== undefined);
  }

  /** Apply a change to the draft of `id` and remember the state before for undo. */
  edit(id: string, change: (model: GraphModel) => GraphModel): void {
    const current = this.model(id);
    if (current === null) return;
    const next = change(current);
    if (next === current) return;
    this.history(id).record(current);
    this.setDraft(id, next);
  }

  /**
   * Place `model` as the draft of `id` when none exists yet (compiled standard
   * graph, so the first structure edit has something to change).
   */
  seed(id: string, model: GraphModel): void {
    if (this.model(id) !== null) return;
    this.history(id).clear();
    this.setDraft(id, model);
  }

  /** Create a new graph under a free id; returns the id. */
  create(title: string, model: GraphModel = emptyGraph(title)): string {
    const id = uniqueId(this.ids.concat('standard'), title || 'graph');
    this.history(id).clear();
    this.setDraft(id, { ...model, title });
    this.titleFocusId = id;
    return id;
  }

  /** True once, for the graph just created with the „Neuer Graph“ button. */
  takeTitleFocus(id: string): boolean {
    if (this.titleFocusId !== id) return false;
    this.titleFocusId = null;
    return true;
  }

  /** Mark a graph for deletion; a graph that was never saved is simply dropped. */
  remove(id: string): void {
    if (this.isNew(id)) {
      this.drop(id);
      return;
    }
    this.history(id).record(this.model(id));
    this.setDraft(id, null);
  }

  canUndo(id: string): boolean {
    void this.revision;
    return this.histories.get(id)?.canUndo ?? false;
  }

  canRedo(id: string): boolean {
    void this.revision;
    return this.histories.get(id)?.canRedo ?? false;
  }

  undo(id: string): void {
    const history = this.histories.get(id);
    const current = id in this.all ? this.all[id] : this.model(id);
    const previous = history?.undo(current);
    if (previous === undefined) return;
    this.setDraft(id, previous);
  }

  redo(id: string): void {
    const history = this.histories.get(id);
    const current = id in this.all ? this.all[id] : this.model(id);
    const next = history?.redo(current);
    if (next === undefined) return;
    this.setDraft(id, next);
  }

  /** Merge patch of the drafts of `ids` (all when omitted); `undefined` when nothing differs. */
  patch(ids?: string[]): { graphs: Record<string, unknown> } | undefined {
    const wanted = ids ?? Object.keys(this.all);
    const drafts: Record<string, GraphModel | null> = {};
    for (const id of wanted) if (id in this.all) drafts[id] = this.all[id];
    return diffGraphs(this.storedGraphs, drafts);
  }

  /** Drop the drafts of `ids` (all when omitted) together with their undo history. */
  discard(ids?: string[]): void {
    for (const id of ids ?? Object.keys(this.all)) this.drop(id);
  }

  /**
   * Nodes and wires this draft and the stored graph both changed since the
   * draft started. `null` when they do not meet, including a clean draft.
   */
  overlap(id: string): GraphTouches | null {
    const draft = this.all[id];
    if (draft === undefined || !this.bases.has(id)) return null;
    const base = this.bases.get(id);
    const current = this.storedGraphs[id];
    const foreign = graphTouches(base, current);
    if (draft === null) return foreign.nodes.length || foreign.wires.length ? foreign : null;
    return touchOverlap(graphTouches(base, toRaw(draft)), foreign);
  }

  overlappingIds(): string[] {
    return Object.keys(this.all).filter((id) => this.overlap(id) !== null);
  }

  /**
   * Called when the stored configuration changed.  A draft of a graph that
   * changed elsewhere is carried over (its own changes on top of the new
   * graph) and loses its undo steps; a draft the stored graph now equals is
   * forgotten. Graphs in `hold` stay exactly as they are until the user answers.
   */
  prune(hold: ReadonlySet<string> = new Set()): void {
    for (const [id, draft] of Object.entries(this.all)) {
      if (hold.has(id) || draft === null || !this.bases.has(id)) continue;
      this.carry(id, draft);
    }
    for (const id of Object.keys(this.all)) {
      if (hold.has(id)) continue;
      if (this.patch([id]) === undefined) this.drop(id);
    }
  }

  /** Put the held drafts on top of the stored graph. Their own edits win where both changed. */
  rebaseHeld(ids: readonly string[]): void {
    for (const id of ids) {
      const draft = this.all[id];
      if (draft === undefined || !this.bases.has(id)) continue;
      if (draft !== null) this.carry(id, draft);
      if (this.patch([id]) === undefined) this.drop(id);
    }
  }

  private carry(id: string, draft: GraphModel): void {
    const base = this.bases.get(id);
    const current = this.storedGraphs[id];
    if (isSame(base, current)) return;
    this.all = { ...this.all, [id]: rebase(base, draft, current) };
    this.bases.set(id, current === undefined ? undefined : normalise(current));
    this.histories.get(id)?.clear();
    this.revision += 1;
  }

  private history(id: string): History<GraphModel | null> {
    let history = this.histories.get(id);
    if (!history) {
      history = new History<GraphModel | null>();
      this.histories.set(id, history);
    }
    return history;
  }

  private setDraft(id: string, model: GraphModel | null): void {
    if (!this.bases.has(id)) {
      const raw = this.storedGraphs[id];
      this.bases.set(id, raw === undefined ? undefined : normalise(raw));
    }
    this.all = { ...this.all, [id]: model };
    this.revision += 1;
  }

  private drop(id: string): void {
    if (id in this.all) {
      const next = { ...this.all };
      delete next[id];
      this.all = next;
    }
    this.histories.delete(id);
    this.bases.delete(id);
    this.revision += 1;
  }
}

function isSame(base: RawGraph | undefined, current: RawGraph | undefined): boolean {
  if (base === undefined || current === undefined) return base === current;
  return JSON.stringify(sortKeys(base)) === JSON.stringify(sortKeys(normalise(current)));
}

function sortKeys(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(sortKeys);
  if (typeof value !== 'object' || value === null) return value;
  return Object.fromEntries(
    Object.entries(value)
      .sort(([a], [b]) => (a < b ? -1 : 1))
      .map(([key, item]) => [key, sortKeys(item)]),
  );
}
