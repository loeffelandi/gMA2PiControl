/**
 * Unsaved edits of all settings sections.
 *
 * The drafts live in the shared `ConfigStore`, so switching tabs neither loses
 * nor silently saves them: a section that is opened again shows its pending
 * changes, and the navigation can point at tabs that still hold some.
 */

import { dropChange, equalValues, getPath, isDirty, type Changes } from './draft';

export class SettingsDrafts {
  private all = $state.raw<Readonly<Record<string, Changes>>>({});

  changes(id: string): Changes {
    return this.all[id] ?? {};
  }

  set(id: string, changes: Changes): void {
    const next = { ...this.all };
    if (isDirty(changes)) next[id] = changes;
    else delete next[id];
    this.all = next;
  }

  /** Drop one draft, or all of them when `id` is omitted. */
  discard(id?: string): void {
    if (id === undefined) this.all = {};
    else this.set(id, dropChange({}));
  }

  dirty(id?: string): boolean {
    if (id !== undefined) return isDirty(this.changes(id));
    return Object.keys(this.all).length > 0;
  }

  /**
   * Forget changes that the stored configuration already holds, e.g. after the
   * same value was saved from another place; they would only show up as
   * "unsaved" without differing from anything.
   */
  prune(config: unknown): void {
    const next: Record<string, Changes> = {};
    let changed = false;
    for (const [id, changes] of Object.entries(this.all)) {
      const kept = Object.fromEntries(
        Object.entries(changes).filter(([path, value]) => {
          const stored = getPath(config, path);
          return value === null ? stored !== undefined : !equalValues(value, stored);
        }),
      );
      if (Object.keys(kept).length !== Object.keys(changes).length) changed = true;
      if (isDirty(kept)) next[id] = kept;
    }
    if (changed) this.all = next;
  }

  /** Ids of every section with pending changes. */
  get dirtyIds(): string[] {
    return Object.keys(this.all);
  }
}
