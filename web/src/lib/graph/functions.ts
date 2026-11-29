/**
 * Functions of a wiring graph: groups of nodes connected by wires, so that the
 * editor can show only some of them.
 *
 * Pure and framework free.  Wires are undirected for connectivity.  A hub (a
 * node with at least `HUB_NEIGHBOURS` distinct neighbours) does not join
 * functions with each other; it belongs to every function it is wired to.
 * Nodes without any wire form one collector at the end.
 */

import { parseRef, type GraphModel } from './model';

/** A node with at least this many distinct neighbours is a hub. */
export const HUB_NEIGHBOURS = 8;
/** Id of the collector of nodes without any wire. */
export const UNWIRED_ID = 'unwired';

const NAME_LIMIT = 64;
const UNWIRED_NAME = 'Nicht verdrahtet';

export interface GraphFunction {
  /** Stable id: the first non-hub member in model order; UNWIRED_ID for the collector of unwired nodes. */
  id: string;
  /** Display name, see naming below. Unique among functions (append ' #2', ' #3' ... on clashes). */
  name: string;
  /** Title of the group of structurally identical functions, null if the function is alone. */
  group: string | null;
  /** All member node ids incl. hubs, in model order. */
  nodes: string[];
  /** Member ids that are hubs. */
  hubs: string[];
  /** Non-hub members without any outgoing wire (a node that never appears as wire source). Empty for the collector. */
  ends: string[];
  /** true only for the collector of nodes without any wire. */
  unwired: boolean;
}

export interface FunctionGroup {
  title: string;
  ids: string[];
}

export interface FunctionLabels {
  /** Type label of a node, default: model.nodes[id].type */
  typeLabel?: (id: string) => string;
  /** Short key-parameter text of a node (device, bank, key ...), default: '' */
  detail?: (id: string) => string;
}

/** Symmetric adjacency between distinct nodes. */
function link(map: Map<string, Set<string>>, from: string, to: string): void {
  let set = map.get(from);
  if (!set) {
    set = new Set();
    map.set(from, set);
  }
  set.add(to);
}

/** Text cut to the name limit; the last character becomes '…'. */
function clip(text: string): string {
  const chars = Array.from(text);
  return chars.length > NAME_LIMIT ? `${chars.slice(0, NAME_LIMIT - 1).join('')}…` : text;
}

/** Split the functions of a graph, with names and groups. */
export function functionsOf(model: GraphModel, labels: FunctionLabels = {}): GraphFunction[] {
  const typeOf = (id: string): string => model.nodes[id]?.type ?? id;
  const typeLabel = labels.typeLabel ?? typeOf;
  const detail = labels.detail ?? (() => '');
  const order = Object.keys(model.nodes);
  const position = new Map(order.map((id, index) => [id, index]));
  const byPosition = (a: string, b: string) => (position.get(a) ?? 0) - (position.get(b) ?? 0);

  // Wires whose both ends are existing nodes; a self-loop marks its node as
  // wired and as a source but adds no neighbour.
  const pairs: Array<[string, string]> = [];
  const neighbours = new Map<string, Set<string>>();
  const wired = new Set<string>();
  const sources = new Set<string>();
  const targets = new Set<string>();
  for (const [target, source] of Object.entries(model.wires)) {
    const to = parseRef(target);
    const from = parseRef(source);
    if (!to || !from || !position.has(to.node) || !position.has(from.node)) continue;
    pairs.push([to.node, from.node]);
    wired.add(to.node);
    wired.add(from.node);
    sources.add(from.node);
    if (to.node !== from.node) targets.add(to.node);
    if (to.node !== from.node) {
      link(neighbours, to.node, from.node);
      link(neighbours, from.node, to.node);
    }
  }
  const neighboursOf = (id: string): Iterable<string> => neighbours.get(id) ?? [];
  const isHub = (id: string) => (neighbours.get(id)?.size ?? 0) >= HUB_NEIGHBOURS;

  /** Iterative flood fill from `start` over nodes `admit` accepts; `seen` is shared between calls. */
  const flood = (start: string, admit: (id: string) => boolean, seen: Set<string>): string[] => {
    const part: string[] = [];
    const stack = [start];
    seen.add(start);
    while (stack.length > 0) {
      const current = stack.pop() as string;
      part.push(current);
      for (const other of neighboursOf(current)) {
        if (!seen.has(other) && admit(other)) {
          seen.add(other);
          stack.push(other);
        }
      }
    }
    return part;
  };

  // Components of non-hub nodes: hubs do not join them.
  interface Part {
    plain: string[];
    hubs: Set<string>;
  }
  const parts: Part[] = [];
  const partOfPlain = new Map<string, number>();
  const seenPlain = new Set<string>();
  for (const id of order) {
    if (!wired.has(id) || isHub(id) || seenPlain.has(id)) continue;
    const plain = flood(id, (other) => !isHub(other), seenPlain);
    for (const member of plain) partOfPlain.set(member, parts.length);
    parts.push({ plain, hubs: new Set() });
  }

  // Each hub joins every component it touches.  A hub touching no non-hub
  // node only joins other such hubs; those form functions of their own.
  const lone = new Set<string>();
  for (const id of order) {
    if (!isHub(id)) continue;
    const touched = new Set<number>();
    for (const other of neighboursOf(id)) {
      const part = partOfPlain.get(other);
      if (part !== undefined) touched.add(part);
    }
    if (touched.size === 0) lone.add(id);
    for (const part of touched) parts[part].hubs.add(id);
  }
  const seenLone = new Set<string>();
  for (const id of lone) {
    if (seenLone.has(id)) continue;
    const hubs = flood(id, (other) => lone.has(other), seenLone);
    parts.push({ plain: [], hubs: new Set(hubs) });
  }

  interface Draft {
    plain: string[];
    hubs: string[];
    nodes: string[];
    ends: string[];
  }
  // The first non-hub member, or the first member when there is none.
  const anchorOf = (draft: Pick<Draft, 'plain' | 'nodes'>): string => draft.plain[0] ?? draft.nodes[0];

  const drafts: Draft[] = parts
    .map((part) => {
      const plain = [...part.plain].sort(byPosition);
      const hubs = [...part.hubs].sort(byPosition);
      const nodes = [...plain, ...hubs].sort(byPosition);
      const ends = plain.filter((id) => !sources.has(id));
      return { plain, hubs, nodes, ends };
    })
    .sort((a, b) => byPosition(anchorOf(a), anchorOf(b)));

  // Wire counts per function: a wire counts when both ends are members, or
  // when an end is a hub member of the function.
  const memberships = new Map<string, number[]>();
  drafts.forEach((draft, index) => {
    for (const id of draft.nodes) {
      const list = memberships.get(id) ?? [];
      list.push(index);
      memberships.set(id, list);
    }
  });
  const nodeSets = drafts.map((draft) => new Set(draft.nodes));
  const hubSets = drafts.map((draft) => new Set(draft.hubs));
  const wireCounts = drafts.map(() => 0);
  for (const [a, b] of pairs) {
    const touching = new Set([...(memberships.get(a) ?? []), ...(memberships.get(b) ?? [])]);
    for (const index of touching) {
      const inA = nodeSets[index].has(a);
      const inB = nodeSets[index].has(b);
      if ((inA && inB) || (inA && hubSets[index].has(a)) || (inB && hubSets[index].has(b))) {
        wireCounts[index] += 1;
      }
    }
  }

  // Structurally identical functions share a group, titled after the first one.
  const bySignature = new Map<string, number[]>();
  drafts.forEach((draft, index) => {
    const types = draft.plain.map(typeOf).sort().join(',');
    const key = `${types}|${wireCounts[index]}`;
    const list = bySignature.get(key) ?? [];
    list.push(index);
    bySignature.set(key, list);
  });
  const groupTitles = new Map<number, string>();
  for (const members of bySignature.values()) {
    if (members.length < 2) continue;
    const first = drafts[members[0]];
    const reps = first.ends.length > 0 ? first.ends : [anchorOf(first)];
    const title = [...new Set(reps.map((id) => typeLabel(id)))].join(' · ');
    for (const index of members) groupTitles.set(index, title);
  }

  // Names: [start →] ends joined by ' + ', each end as "type · detail"; made unique by counting.
  const taken = new Set<string>();
  const unique = (name: string): string => {
    let candidate = name;
    for (let count = 2; taken.has(candidate); count += 1) candidate = `${name} #${count}`;
    taken.add(candidate);
    return candidate;
  };
  const labelOf = (id: string): string => {
    const extra = detail(id).trim();
    const type = typeLabel(id);
    return extra ? `${type} · ${extra}` : type;
  };

  const result: GraphFunction[] = drafts.map((draft, index) => {
    const reps = draft.ends.length > 0 ? draft.ends : [anchorOf(draft)];
    // A single start with something to say (its control, say) tells similar functions apart.
    const roots = draft.plain.filter((id) => !targets.has(id) && sources.has(id));
    const start = roots.length === 1 ? detail(roots[0]).trim() : '';
    const body = reps.map(labelOf).join(' + ');
    return {
      id: anchorOf(draft),
      name: unique(clip(start ? `${start} → ${body}` : body)),
      group: groupTitles.get(index) ?? null,
      nodes: draft.nodes,
      hubs: draft.hubs,
      ends: draft.ends,
      unwired: false,
    };
  });

  const unwiredIds = order.filter((id) => !wired.has(id));
  if (unwiredIds.length > 0) {
    result.push({
      id: UNWIRED_ID,
      name: unique(UNWIRED_NAME),
      group: null,
      nodes: unwiredIds,
      hubs: [],
      ends: [],
      unwired: true,
    });
  }
  return result;
}

/** Groups of functions that share a title; only groups with at least two functions. */
export function groupsOf(functions: readonly GraphFunction[]): FunctionGroup[] {
  const byTitle = new Map<string, string[]>();
  for (const fn of functions) {
    if (fn.group === null) continue;
    const ids = byTitle.get(fn.group) ?? [];
    ids.push(fn.id);
    byTitle.set(fn.group, ids);
  }
  return [...byTitle]
    .filter(([, ids]) => ids.length >= 2)
    .map(([title, ids]) => ({ title, ids }));
}

/**
 * Functions with at least one member (hubs included) on a selected device.
 * With no devices selected, all functions are admitted.
 */
export function admittedFunctions(
  functions: readonly GraphFunction[],
  nodeDevice: (id: string) => string | null,
  devices: readonly string[],
): GraphFunction[] {
  if (devices.length === 0) return [...functions];
  const wanted = new Set(devices);
  return functions.filter((fn) =>
    fn.nodes.some((id) => {
      const device = nodeDevice(id);
      return device !== null && wanted.has(device);
    }),
  );
}

/** Selected function ids that are still admitted, in their order. */
export function pruneFunctionSelection(
  functions: readonly GraphFunction[],
  nodeDevice: (id: string) => string | null,
  devices: readonly string[],
  selected: readonly string[],
): string[] {
  const admitted = new Set(admittedFunctions(functions, nodeDevice, devices).map((fn) => fn.id));
  return selected.filter((id) => admitted.has(id));
}

/** Admitted functions that are selected; with no selection left, all admitted functions. */
export function visibleFunctions(
  functions: readonly GraphFunction[],
  nodeDevice: (id: string) => string | null,
  devices: readonly string[],
  selected: readonly string[],
): GraphFunction[] {
  const admitted = admittedFunctions(functions, nodeDevice, devices);
  const chosen = new Set(pruneFunctionSelection(functions, nodeDevice, devices, selected));
  if (chosen.size === 0) return admitted;
  return admitted.filter((fn) => chosen.has(fn.id));
}

/** Union of the node ids of the given functions. */
export function nodesOf(functions: readonly GraphFunction[]): Set<string> {
  return new Set(functions.flatMap((fn) => fn.nodes));
}
