/**
 * The graph the editor works on, and the merge patch it saves as.
 *
 * Pure and framework free.  A graph is `title`, nodes (`type`,
 * parameters, position) and wires (`"node.input" -> "node.output"`).  Every
 * change returns a new model; `diffGraphs` turns the models that differ from
 * the stored configuration into an RFC 7386 patch for `PUT /api/config`:
 * only changed nodes, parameters and wires, `null` where something is gone.
 * Which graph runs is `graph.active` on the configuration, not a flag here.
 */

import type { RawGraph } from '../api';
import { resolvePorts } from './catalog';
import type { GraphCatalog, GraphNodeType } from './catalog';

export type Params = Readonly<Record<string, unknown>>;

export interface GraphNode {
  type: string;
  params: Params;
  x?: number;
  y?: number;
}

export interface GraphModel {
  title: string;
  nodes: Readonly<Record<string, GraphNode>>;
  wires: Readonly<Record<string, string>>;
}

/** `"node.port"`; node ids never contain a dot, so the first dot splits it. */
export interface PortRef {
  node: string;
  port: string;
}

export function parseRef(ref: string): PortRef | null {
  const dot = ref.indexOf('.');
  if (dot <= 0 || dot === ref.length - 1) return null;
  return { node: ref.slice(0, dot), port: ref.slice(dot + 1) };
}

export function refOf(node: string, port: string): string {
  return `${node}.${port}`;
}

export const emptyGraph = (title = ''): GraphModel => ({
  title,
  nodes: {},
  wires: {},
});

// ---------------------------------------------------------------------------
// Conversion

export function fromRaw(raw: RawGraph | undefined): GraphModel {
  const nodes: Record<string, GraphNode> = {};
  for (const [id, item] of Object.entries(raw?.nodes ?? {})) {
    const { type, x, y, ...params } = item;
    nodes[id] = {
      type: String(type ?? ''),
      params,
      ...(typeof x === 'number' ? { x } : {}),
      ...(typeof y === 'number' ? { y } : {}),
    };
  }
  return {
    title: raw?.title ?? '',
    nodes,
    wires: { ...(raw?.wires ?? {}) },
  };
}

export function toRaw(model: GraphModel): Required<RawGraph> {
  const nodes: Record<string, Record<string, unknown>> = {};
  for (const [id, node] of Object.entries(model.nodes)) {
    nodes[id] = {
      type: node.type,
      ...node.params,
      ...(node.x !== undefined ? { x: node.x } : {}),
      ...(node.y !== undefined ? { y: node.y } : {}),
    };
  }
  return { title: model.title, nodes, wires: { ...model.wires } };
}

// ---------------------------------------------------------------------------
// Patch

type Tree = Record<string, unknown>;

const isTree = (value: unknown): value is Tree =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

function equal(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) {
    return a.length === b.length && a.every((item, index) => equal(item, b[index]));
  }
  if (isTree(a) && isTree(b)) {
    const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
    return [...keys].every((key) => equal(a[key], b[key]));
  }
  return false;
}

/** Merge patch that turns `before` into `after`; `undefined` when they are equal. */
export function diffTree(before: unknown, after: unknown): unknown {
  if (equal(before, after)) return undefined;
  if (!isTree(before) || !isTree(after)) return after;
  const patch: Tree = {};
  for (const key of Object.keys(before)) {
    if (!(key in after)) patch[key] = null;
  }
  for (const [key, value] of Object.entries(after)) {
    const part = diffTree(before[key], value);
    if (part !== undefined) patch[key] = part;
  }
  return patch;
}

/**
 * `{ graphs: { id: patch } }` for the models that differ from `stored`
 * (`config.graphs`); `null` entries in `drafts` delete a graph.  `undefined`
 * when nothing differs.
 */
export function diffGraphs(
  stored: Readonly<Record<string, RawGraph>> | undefined,
  drafts: Readonly<Record<string, GraphModel | null>>,
): { graphs: Record<string, unknown> } | undefined {
  const graphs: Record<string, unknown> = {};
  for (const [id, model] of Object.entries(drafts)) {
    const before = stored?.[id];
    if (model === null) {
      if (before !== undefined) graphs[id] = null;
      continue;
    }
    const patch = diffTree(before === undefined ? undefined : normalise(before), toRaw(model));
    if (patch !== undefined) graphs[id] = patch;
  }
  return Object.keys(graphs).length ? { graphs } : undefined;
}

/** RFC 7386 merge of `patch` into `target`. */
function mergeTree(target: unknown, patch: unknown): unknown {
  if (!isTree(patch)) return patch;
  const base: Tree = isTree(target) ? { ...target } : {};
  for (const [key, value] of Object.entries(patch)) {
    if (value === null) delete base[key];
    else base[key] = mergeTree(base[key], value);
  }
  return base;
}

/**
 * Carry a draft over to a graph that changed in the meantime (another client
 * saved): the draft's own changes, relative to the `base` it was started from,
 * are applied to the `current` stored graph.  Without this, saving the draft
 * would write the old values of everything the other client changed back.
 */
export function rebase(
  base: RawGraph | undefined,
  draft: GraphModel,
  current: RawGraph | undefined,
): GraphModel {
  if (current === undefined) return draft; // deleted elsewhere: the draft recreates it whole
  if (base === undefined) return draft; // created in both places: ours wins
  const own = diffTree(normalise(base), toRaw(draft));
  if (own === undefined) return fromRaw(current);
  return fromRaw(mergeTree(normalise(current), own) as RawGraph);
}

/** Nodes and wires a graph change touches. A position change touches its node. */
export interface GraphTouches {
  nodes: string[];
  wires: string[];
}

export function graphTouches(before: RawGraph | undefined, after: RawGraph | undefined): GraphTouches {
  const patch = diffTree(
    before === undefined ? undefined : normalise(before),
    after === undefined ? undefined : normalise(after),
  );
  if (!isTree(patch)) return { nodes: [], wires: [] };
  return {
    nodes: isTree(patch.nodes) ? Object.keys(patch.nodes) : [],
    wires: isTree(patch.wires) ? Object.keys(patch.wires) : [],
  };
}

/** The nodes and wires both changes touch, or `null` when they do not meet. */
export function touchOverlap(own: GraphTouches, foreign: GraphTouches): GraphTouches | null {
  const nodes = own.nodes.filter((id) => foreign.nodes.includes(id));
  const wires = own.wires.filter((id) => foreign.wires.includes(id));
  return nodes.length || wires.length ? { nodes, wires } : null;
}

/** A stored graph with the keys the daemon may omit filled in, so equal graphs compare equal. */
export function normalise(raw: RawGraph): Required<RawGraph> {
  return toRaw(fromRaw(raw));
}

// ---------------------------------------------------------------------------
// Editing operations

export function uniqueId(
  taken: Iterable<string>,
  base: string,
  maxLength = 48,
): string {
  const used = new Set(taken);
  const stem =
    base
      .toLowerCase()
      .replace(/[^a-z0-9_-]+/g, '_')
      .replace(/^_+|_+$/g, '') || 'knoten';
  const clipped = stem.slice(0, Math.max(1, maxLength - 4));
  if (!used.has(clipped)) return clipped;
  for (let index = 2; ; index += 1) {
    const candidate = `${clipped}${index}`;
    if (!used.has(candidate)) return candidate;
  }
}

/** Short id stem of a node type: `route.switch` becomes `switch`. */
export function idStem(typeId: string): string {
  return typeId.split('.').pop() ?? typeId;
}

export function setTitle(model: GraphModel, title: string): GraphModel {
  return { ...model, title };
}

export function addNode(
  model: GraphModel,
  id: string,
  type: string,
  at?: { x: number; y: number },
  params: Params = {},
): GraphModel {
  return {
    ...model,
    nodes: { ...model.nodes, [id]: { type, params, ...(at ? { x: at.x, y: at.y } : {}) } },
  };
}

function withoutWires(
  wires: Readonly<Record<string, string>>,
  drop: (target: PortRef, source: PortRef | null) => boolean,
): Record<string, string> {
  const kept: Record<string, string> = {};
  for (const [target, source] of Object.entries(wires)) {
    const to = parseRef(target);
    if (to && drop(to, parseRef(source))) continue;
    kept[target] = source;
  }
  return kept;
}

/** Remove nodes and every wire that touches them. */
export function removeNodes(model: GraphModel, ids: Iterable<string>): GraphModel {
  const gone = new Set(ids);
  const nodes = Object.fromEntries(Object.entries(model.nodes).filter(([id]) => !gone.has(id)));
  const wires = withoutWires(
    model.wires,
    (target, source) => gone.has(target.node) || (source !== null && gone.has(source.node)),
  );
  return { ...model, nodes, wires };
}

export function moveNodes(
  model: GraphModel,
  positions: Readonly<Record<string, { x: number; y: number }>>,
): GraphModel {
  const nodes = { ...model.nodes };
  for (const [id, at] of Object.entries(positions)) {
    if (nodes[id]) nodes[id] = { ...nodes[id], x: at.x, y: at.y };
  }
  return { ...model, nodes };
}

/**
 * Change one parameter.  `undefined` removes it (the default applies again).
 * Wires that no longer fit a port of the changed node (the port is gone or has
 * another signal type) are dropped, and the ids of the nodes concerned reported.
 */
export function setParam(
  model: GraphModel,
  catalog: GraphCatalog,
  id: string,
  path: string,
  value: unknown,
): { model: GraphModel; dropped: string[] } {
  const node = model.nodes[id];
  if (!node) return { model, dropped: [] };
  const params: Record<string, unknown> = { ...node.params };
  if (value === undefined) delete params[path];
  else params[path] = value;
  const next: GraphModel = { ...model, nodes: { ...model.nodes, [id]: { ...node, params } } };
  return pruneWires(next, catalog, id);
}

/** Drop wires of `id` whose port is gone or whose signal type no longer matches. */
export function pruneWires(
  model: GraphModel,
  catalog: GraphCatalog,
  id: string,
): { model: GraphModel; dropped: string[] } {
  const types = new Map(catalog.types.map((type) => [type.id, type]));
  const portsOf = (nodeId: string) => {
    const node = model.nodes[nodeId];
    const type = node && types.get(node.type);
    return type ? resolvePorts(type, node.params) : [];
  };
  const dropped: string[] = [];
  const wires = withoutWires(model.wires, (target, source) => {
    if (target.node !== id && source?.node !== id) return false;
    if (source === null) return false;
    const input = portsOf(target.node).find((p) => p.direction === 'in' && p.name === target.port);
    const output = portsOf(source.node).find((p) => p.direction === 'out' && p.name === source.port);
    const fits = input !== undefined && output !== undefined && input.type === output.type;
    if (!fits) dropped.push(refOf(target.node, target.port));
    return !fits;
  });
  return { model: { ...model, wires }, dropped };
}

/** Wire `source` (an output) to `target` (an input); an input has at most one wire. */
export function connect(model: GraphModel, source: PortRef, target: PortRef): GraphModel {
  return {
    ...model,
    wires: { ...model.wires, [refOf(target.node, target.port)]: refOf(source.node, source.port) },
  };
}

export function disconnect(model: GraphModel, target: PortRef): GraphModel {
  const wires = { ...model.wires };
  delete wires[refOf(target.node, target.port)];
  return { ...model, wires };
}

/** The source wired to an input, if any. */
export function wireSource(model: GraphModel, target: PortRef): PortRef | null {
  const ref = model.wires[refOf(target.node, target.port)];
  return ref === undefined ? null : parseRef(ref);
}

// ---------------------------------------------------------------------------
// Copy and paste

export interface Clip {
  nodes: Readonly<Record<string, GraphNode>>;
  /** Only wires between copied nodes. */
  wires: Readonly<Record<string, string>>;
}

export function copyNodes(model: GraphModel, ids: Iterable<string>): Clip {
  const chosen = new Set(ids);
  const nodes = Object.fromEntries(
    Object.entries(model.nodes).filter(([id]) => chosen.has(id)),
  );
  const wires: Record<string, string> = {};
  for (const [target, source] of Object.entries(model.wires)) {
    const to = parseRef(target);
    const from = parseRef(source);
    if (to && from && chosen.has(to.node) && chosen.has(from.node)) wires[target] = source;
  }
  return { nodes, wires };
}

/**
 * Insert a clip with fresh ids; wires between the clipped nodes are kept.  The
 * nodes keep their relative positions, moved by `offset`.  Returns the new ids
 * (clip id to model id).
 */
export function pasteClip(
  model: GraphModel,
  clip: Clip,
  offset: { x: number; y: number } = { x: 40, y: 40 },
  maxLength = 48,
): { model: GraphModel; ids: Record<string, string> } {
  const taken = new Set(Object.keys(model.nodes));
  const ids: Record<string, string> = {};
  for (const id of Object.keys(clip.nodes)) {
    ids[id] = uniqueId(taken, id.replace(/\d+$/, '') || id, maxLength);
    taken.add(ids[id]);
  }
  const nodes = { ...model.nodes };
  for (const [id, node] of Object.entries(clip.nodes)) {
    nodes[ids[id]] = {
      ...node,
      params: { ...node.params },
      ...(node.x !== undefined ? { x: node.x + offset.x } : {}),
      ...(node.y !== undefined ? { y: node.y + offset.y } : {}),
    };
  }
  const wires = { ...model.wires };
  for (const [target, source] of Object.entries(clip.wires)) {
    const to = parseRef(target);
    const from = parseRef(source);
    if (to && from) wires[refOf(ids[to.node], to.port)] = refOf(ids[from.node], from.port);
  }
  return { model: { ...model, nodes, wires }, ids };
}

/** A copy of a graph under a new title, for "duplicate". */
export function duplicateGraph(model: GraphModel, title: string): GraphModel {
  return { ...model, title, nodes: { ...model.nodes }, wires: { ...model.wires } };
}

/** Ids of the nodes of a model in declaration order. */
export function nodeIds(model: GraphModel): string[] {
  return Object.keys(model.nodes);
}

export function typeOf(
  catalog: ReadonlyMap<string, GraphNodeType>,
  model: GraphModel,
  id: string,
): GraphNodeType | undefined {
  const node = model.nodes[id];
  return node ? catalog.get(node.type) : undefined;
}
