/**
 * Toast and history store for surface messages.
 *
 * Errors and warnings stay until the user closes them. Success and info fade
 * after a few seconds. A keyed message that does not change is not pushed
 * again (poll-safe); the same title and text without a key share a counter.
 */

import { ApiError } from './api';
import { mapFieldError } from './graph/errors';

export type NotifyLevel = 'error' | 'warning' | 'success' | 'info';

export interface NotifyAction {
  label: string;
  run: () => void;
}

export interface NotifyInput {
  title: string;
  text: string;
  level?: NotifyLevel;
  /** Stable source: same key and same text is a no-op, even across polls. */
  key?: string;
  actions?: NotifyAction[];
  field?: string | null;
  testId?: string;
}

export interface Notice {
  id: string;
  title: string;
  text: string;
  level: NotifyLevel;
  key?: string;
  count: number;
  createdAt: number;
  updatedAt: number;
  open: boolean;
  read: boolean;
  actions: NotifyAction[];
  field: string | null;
  testId?: string;
}

export const SUCCESS_MS = 5000;
export const VISIBLE_MAX = 4;
export const HISTORY_MAX = 50;
const STORAGE_KEY = 'ma2pi.notices';

export function errorMessage(cause: unknown, fallback: string): string {
  if (cause instanceof ApiError) {
    const detail = cause.detail || fallback;
    return cause.request ? `${cause.request}: ${detail}` : detail;
  }
  if (cause instanceof Error) return cause.message || fallback;
  return fallback;
}

/** One line for the browser console, so a toast that has already closed can still be found. */
function consoleLine(notice: Pick<Notice, 'title' | 'text' | 'key'>): string {
  const where = notice.key ? ` (${notice.key})` : '';
  return `[ma2pi] ${notice.title}${where}: ${notice.text}`;
}

function writeConsole(level: NotifyLevel, line: string): void {
  if (level === 'error') console.error(line);
  else if (level === 'warning') console.warn(line);
}

export function fingerprintOf(title: string, text: string): string {
  return `${title}\n${text}`;
}

/** Graph and node a config field names, if it points at a wiring node. */
export function nodeJump(field: string | null | undefined): { graph: string; node: string } | null {
  const target = mapFieldError(field);
  if (!target) return null;
  if (target.kind === 'graph') {
    const node = target.nodes[0];
    return node ? { graph: target.graph, node } : { graph: target.graph, node: '' };
  }
  return { graph: target.graph, node: target.node };
}

type StoredNotice = Omit<Notice, 'actions'>;

export class NotifyStore {
  notices = $state.raw<Notice[]>([]);
  historyOpen = $state(false);
  overflowOpen = $state(false);

  /** Keys the user dismissed, with the fingerprint they closed, so polls stay quiet. */
  private dismissed = new Map<string, string>();
  private timers = new Map<string, ReturnType<typeof setTimeout>>();
  private remaining = new Map<string, number>();
  private started = new Map<string, number>();
  private seq = 0;

  constructor() {
    this.restore();
  }

  get open(): Notice[] {
    return this.notices
      .filter((notice) => notice.open)
      .sort((a, b) => b.updatedAt - a.updatedAt || b.createdAt - a.createdAt);
  }

  get visible(): Notice[] {
    return this.open.slice(0, VISIBLE_MAX);
  }

  get overflow(): Notice[] {
    return this.open.slice(VISIBLE_MAX);
  }

  get hiddenCount(): number {
    return Math.max(0, this.open.length - VISIBLE_MAX);
  }

  /** Unread or still-open errors (and warnings), for the header badge. */
  get badge(): number {
    return this.notices.filter(
      (notice) =>
        (notice.level === 'error' || notice.level === 'warning') && (notice.open || !notice.read),
    ).length;
  }

  get history(): Notice[] {
    return [...this.notices]
      .sort((a, b) => b.createdAt - a.createdAt || b.updatedAt - a.updatedAt)
      .slice(0, HISTORY_MAX);
  }

  push(input: NotifyInput): Notice | null {
    const level = input.level ?? 'error';
    const title = input.title.trim() || fallbackTitle(level);
    const text = input.text;
    const mark = fingerprintOf(title, text);
    const now = Date.now();
    const actions = input.actions ?? [];
    const field = input.field ?? null;

    if (input.key) {
      const existing = this.notices.find((notice) => notice.key === input.key && notice.open);
      if (existing) {
        if (existing.title === title && existing.text === text) {
          if (actions.length || field) {
            this.patch(existing.id, { actions, field: field ?? existing.field });
          }
          return this.byId(existing.id);
        }
        this.patch(existing.id, {
          title,
          text,
          level,
          field,
          actions,
          testId: input.testId ?? existing.testId,
          updatedAt: now,
          count: 1,
        });
        writeConsole(level, consoleLine({ title, text, key: input.key }));
        return this.byId(existing.id);
      }
      if (this.dismissed.get(input.key) === mark) return null;
    } else {
      const existing = this.notices.find(
        (notice) => notice.open && notice.title === title && notice.text === text,
      );
      if (existing) {
        this.patch(existing.id, { count: existing.count + 1, updatedAt: now, actions, field });
        this.bumpTimer(existing.id);
        writeConsole(level, consoleLine({ title, text, key: input.key }));
        return this.byId(existing.id);
      }
    }

    const notice: Notice = {
      id: `n${++this.seq}-${now}`,
      title,
      text,
      level,
      key: input.key,
      count: 1,
      createdAt: now,
      updatedAt: now,
      open: true,
      read: false,
      actions,
      field,
      testId: input.testId,
    };
    this.notices = [notice, ...this.notices];
    if (input.key) this.dismissed.delete(input.key);
    this.trim();
    this.scheduleAutoDismiss(notice.id);
    this.persist();
    writeConsole(level, consoleLine(notice));
    return notice;
  }

  error(input: Omit<NotifyInput, 'level'>): Notice | null {
    return this.push({ ...input, level: 'error' });
  }

  warning(input: Omit<NotifyInput, 'level'>): Notice | null {
    return this.push({ ...input, level: 'warning' });
  }

  success(input: Omit<NotifyInput, 'level'>): Notice | null {
    return this.push({ ...input, level: 'success' });
  }

  info(input: Omit<NotifyInput, 'level'>): Notice | null {
    return this.push({ ...input, level: 'info' });
  }

  dismiss(id: string): void {
    const notice = this.byId(id);
    if (!notice?.open) return;
    this.clearTimer(id);
    if (notice.key) this.dismissed.set(notice.key, fingerprintOf(notice.title, notice.text));
    this.patch(id, { open: false, read: true });
    if (this.hiddenCount === 0) this.overflowOpen = false;
  }

  /** Condition recovered: the next occurrence may show again. */
  clearKey(key: string): void {
    this.dismissed.delete(key);
    for (const notice of this.notices) {
      if (notice.key === key && notice.open) this.dismiss(notice.id);
    }
  }

  pause(id: string): void {
    const handle = this.timers.get(id);
    if (!handle) return;
    clearTimeout(handle);
    this.timers.delete(id);
    const started = this.started.get(id);
    const left = this.remaining.get(id) ?? SUCCESS_MS;
    if (started !== undefined) {
      this.remaining.set(id, Math.max(0, left - (Date.now() - started)));
    }
  }

  resume(id: string): void {
    const notice = this.byId(id);
    if (!notice?.open || this.timers.has(id)) return;
    if (notice.level !== 'success' && notice.level !== 'info') return;
    this.scheduleAutoDismiss(id);
  }

  markHistoryRead(): void {
    this.notices = this.notices.map((notice) => (notice.read ? notice : { ...notice, read: true }));
    this.persist();
  }

  clearHistory(): void {
    this.clearAllTimers();
    this.notices = [];
    this.dismissed.clear();
    this.overflowOpen = false;
    this.historyOpen = false;
    this.persist();
  }

  toggleHistory(): void {
    this.historyOpen = !this.historyOpen;
    if (this.historyOpen) this.markHistoryRead();
  }

  /** Drop everything; used by tests between cases. */
  reset(): void {
    this.clearAllTimers();
    this.notices = [];
    this.dismissed.clear();
    this.remaining.clear();
    this.started.clear();
    this.historyOpen = false;
    this.overflowOpen = false;
    this.seq = 0;
    try {
      sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // jsdom or private mode
    }
  }

  private byId(id: string): Notice | null {
    return this.notices.find((notice) => notice.id === id) ?? null;
  }

  private patch(id: string, change: Partial<Notice>): void {
    this.notices = this.notices.map((notice) => (notice.id === id ? { ...notice, ...change } : notice));
    this.persist();
  }

  private bumpTimer(id: string): void {
    this.clearTimer(id);
    this.remaining.set(id, SUCCESS_MS);
    this.scheduleAutoDismiss(id);
  }

  private scheduleAutoDismiss(id: string): void {
    const notice = this.byId(id);
    if (!notice?.open) return;
    if (notice.level !== 'success' && notice.level !== 'info') return;
    const delay = this.remaining.get(id) ?? SUCCESS_MS;
    this.remaining.set(id, delay);
    this.started.set(id, Date.now());
    this.timers.set(
      id,
      setTimeout(() => {
        this.timers.delete(id);
        this.remaining.delete(id);
        this.started.delete(id);
        this.dismiss(id);
      }, delay),
    );
  }

  private clearTimer(id: string): void {
    const handle = this.timers.get(id);
    if (handle) clearTimeout(handle);
    this.timers.delete(id);
    this.started.delete(id);
  }

  private clearAllTimers(): void {
    for (const handle of this.timers.values()) clearTimeout(handle);
    this.timers.clear();
    this.remaining.clear();
    this.started.clear();
  }

  private trim(): void {
    if (this.notices.length <= HISTORY_MAX) return;
    const keep = new Set(this.history.map((notice) => notice.id));
    for (const notice of this.notices) {
      if (notice.open) keep.add(notice.id);
    }
    const next = this.notices.filter((notice) => keep.has(notice.id));
    if (next.length !== this.notices.length) this.notices = next;
  }

  private persist(): void {
    try {
      const payload: StoredNotice[] = this.history.map(({ actions: _actions, ...rest }) => rest);
      sessionStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
    } catch {
      // quota or private mode
    }
  }

  private restore(): void {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const parsed = JSON.parse(raw) as StoredNotice[];
      if (!Array.isArray(parsed)) return;
      this.notices = parsed.slice(0, HISTORY_MAX).map((entry, index) => {
        const level = entry.level === 'warning' || entry.level === 'success' || entry.level === 'info' ? entry.level : 'error';
        const sticky = level === 'error' || level === 'warning';
        return {
          id: typeof entry.id === 'string' ? entry.id : `restored-${index}`,
          title: String(entry.title ?? ''),
          text: String(entry.text ?? ''),
          level,
          key: typeof entry.key === 'string' ? entry.key : undefined,
          count: Number(entry.count) || 1,
          createdAt: Number(entry.createdAt) || Date.now(),
          updatedAt: Number(entry.updatedAt) || Date.now(),
          open: sticky && entry.open === true,
          read: entry.read === true,
          actions: [],
          field: typeof entry.field === 'string' ? entry.field : null,
          testId: typeof entry.testId === 'string' ? entry.testId : undefined,
        };
      });
      this.seq = this.notices.length;
    } catch {
      this.notices = [];
    }
  }
}

function fallbackTitle(level: NotifyLevel): string {
  if (level === 'warning') return 'Warnung';
  if (level === 'success') return 'Gespeichert';
  if (level === 'info') return 'Hinweis';
  return 'Fehler';
}

/** App-wide singleton: pages and tests share it; tests call `notify.reset()`. */
export const notify = new NotifyStore();
