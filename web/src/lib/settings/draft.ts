/**
 * Draft of a settings form: only the leaves the user changed.
 *
 * A change maps a concrete dotted path to its new value.  `null` removes the
 * key (RFC 7386), so the daemon falls back to the default (`auto` for bindings).
 * The patch is nested from the changed leaves only; untouched siblings are never
 * sent, which keeps the merge semantics of `PUT /api/config` intact.
 */

export type Changes = Readonly<Record<string, unknown>>;

type Tree = Record<string, unknown>;

const isTree = (value: unknown): value is Tree =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

export function splitPath(path: string): string[] {
  return path.split('.');
}

/** Value at a dotted path, `undefined` when any segment is missing. */
export function getPath(source: unknown, path: string): unknown {
  let node: unknown = source;
  for (const part of splitPath(path)) {
    if (!isTree(node) || !(part in node)) return undefined;
    node = node[part];
  }
  return node;
}

/** Replace each `*` of a catalog path by the given keys, in order. */
export function concretePath(path: string, keys: readonly (string | number)[]): string {
  let index = 0;
  return path
    .split('.')
    .map((part) => (part === '*' ? String(keys[index++] ?? '*') : part))
    .join('.');
}

export function equalValues(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((item, index) => equalValues(item, b[index]));
  }
  if (isTree(a) && isTree(b)) {
    const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
    return [...keys].every((key) => equalValues(a[key], b[key]));
  }
  return false;
}

/**
 * Record a change.  Setting a field back to its stored value drops the change,
 * so the draft only ever holds real differences.  `undefined` as `stored`
 * means the key is absent in the stored config.
 */
export function setChange(changes: Changes, path: string, value: unknown, stored: unknown): Changes {
  const next = { ...changes };
  const unchanged = value === null ? stored === undefined : equalValues(value, stored);
  if (unchanged) delete next[path];
  else next[path] = value;
  return next;
}

/** Remove one change, or all of them when `path` is omitted. */
export function dropChange(changes: Changes, path?: string): Changes {
  if (path === undefined) return {};
  const next = { ...changes };
  delete next[path];
  return next;
}

/** Ask for the key to be removed; the default applies again. */
export function resetField(changes: Changes, path: string, stored: unknown): Changes {
  return setChange(changes, path, null, stored);
}

export function isDirty(changes: Changes): boolean {
  return Object.keys(changes).length > 0;
}

/** Nested RFC 7386 merge patch from the changed leaves. */
export function buildPatch(changes: Changes): Tree {
  const patch: Tree = {};
  for (const [path, value] of Object.entries(changes)) {
    const parts = splitPath(path);
    let node = patch;
    for (const part of parts.slice(0, -1)) {
      const child = node[part];
      if (isTree(child)) {
        node = child;
      } else {
        const created: Tree = {};
        node[part] = created;
        node = created;
      }
    }
    node[parts[parts.length - 1]] = value;
  }
  return patch;
}

/** The config as it will look after the patch: merge without mutating `config`. */
export function applyChanges<T extends Tree>(config: T, changes: Changes): T {
  return mergePatch(config, buildPatch(changes)) as T;
}

function mergePatch(target: unknown, patch: unknown): unknown {
  if (!isTree(patch)) return patch;
  const result: Tree = isTree(target) ? { ...target } : {};
  for (const [key, value] of Object.entries(patch)) {
    if (value === null) delete result[key];
    else result[key] = mergePatch(result[key], value);
  }
  return result;
}
