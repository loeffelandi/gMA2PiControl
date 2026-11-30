/**
 * Checks the editor makes while the user wires, so the answer is immediate.
 *
 * The daemon's validation stays authoritative; these rules are the ones the
 * catalog allows the client to derive: signal types, one wire per input, and
 * loops (a loop needs a node of kind `state`, like `ma2pi/graph/plan.py`).
 */

import { signalLabel, indexTypes, portLabel, portText, resolvePorts } from './catalog';
import type { GraphCatalog, GraphNodeType, GraphPort } from './catalog';
import { language } from '../locale.svelte';
import { parseRef, refOf } from './model';
import type { GraphModel, PortRef } from './model';

export type Verdict =
  | { ok: true; /** The wire this one would replace (`node.output`), if the input is taken. */ replaces: string | null }
  | { ok: false; reason: string };

interface Resolved {
  type: GraphNodeType;
  ports: GraphPort[];
}

function resolveNodes(model: GraphModel, catalog: GraphCatalog): Map<string, Resolved> {
  const types = indexTypes(catalog);
  const result = new Map<string, Resolved>();
  for (const [id, node] of Object.entries(model.nodes)) {
    const type = types.get(node.type);
    if (type) result.set(id, { type, ports: resolvePorts(type, node.params) });
  }
  return result;
}

export function findPort(
  nodes: ReadonlyMap<string, Resolved>,
  ref: PortRef,
  direction: 'in' | 'out',
): GraphPort | undefined {
  return nodes.get(ref.node)?.ports.find((p) => p.name === ref.port && p.direction === direction);
}

/** Members of every loop (strongly connected group of two or more nodes) that has no state node. */
export function stateLessLoops(model: GraphModel, catalog: GraphCatalog): string[][] {
  const nodes = resolveNodes(model, catalog);
  const ids = Object.keys(model.nodes);
  const successors = new Map<string, string[]>(ids.map((id) => [id, []]));
  for (const [target, source] of Object.entries(model.wires)) {
    const to = parseRef(target);
    const from = parseRef(source);
    if (to && from && successors.has(from.node) && successors.has(to.node)) {
      successors.get(from.node)!.push(to.node);
    }
  }
  // Tarjan, iterative.
  const index = new Map<string, number>();
  const low = new Map<string, number>();
  const onStack = new Set<string>();
  const stack: string[] = [];
  const groups: string[][] = [];
  let counter = 0;
  for (const root of ids) {
    if (index.has(root)) continue;
    const work: { node: string; next: number }[] = [{ node: root, next: 0 }];
    index.set(root, counter);
    low.set(root, counter);
    counter += 1;
    stack.push(root);
    onStack.add(root);
    while (work.length) {
      const frame = work[work.length - 1];
      const children = successors.get(frame.node)!;
      if (frame.next < children.length) {
        const child = children[frame.next];
        frame.next += 1;
        if (!index.has(child)) {
          index.set(child, counter);
          low.set(child, counter);
          counter += 1;
          stack.push(child);
          onStack.add(child);
          work.push({ node: child, next: 0 });
        } else if (onStack.has(child)) {
          low.set(frame.node, Math.min(low.get(frame.node)!, index.get(child)!));
        }
        continue;
      }
      work.pop();
      if (work.length) {
        const parent = work[work.length - 1].node;
        low.set(parent, Math.min(low.get(parent)!, low.get(frame.node)!));
      }
      if (low.get(frame.node) === index.get(frame.node)) {
        const members: string[] = [];
        for (;;) {
          const member = stack.pop()!;
          onStack.delete(member);
          members.push(member);
          if (member === frame.node) break;
        }
        if (members.length >= 2) groups.push(members);
      }
    }
  }
  return groups
    .filter((members) => !members.some((id) => nodes.get(id)?.type.kind === 'state'))
    .map((members) => ids.filter((id) => members.includes(id)));
}

function withWire(model: GraphModel, source: PortRef, target: PortRef): GraphModel {
  return {
    ...model,
    wires: { ...model.wires, [refOf(target.node, target.port)]: refOf(source.node, source.port) },
  };
}

/** May `source` (an output) be wired to `target` (an input)? */
export function checkConnection(
  model: GraphModel,
  catalog: GraphCatalog,
  source: PortRef,
  target: PortRef,
): Verdict {
  const nodes = resolveNodes(model, catalog);
  const from = findPort(nodes, source, 'out');
  const to = findPort(nodes, target, 'in');
  if (!from) return { ok: false, reason: `${source.node} hat keinen Ausgang ${source.port}` };
  if (!to) return { ok: false, reason: `${target.node} hat keinen Eingang ${target.port}` };
  if (source.node === target.node) {
    return { ok: false, reason: 'Ein Knoten darf nicht mit sich selbst verbunden werden' };
  }
  if (from.type !== to.type) {
    return {
      ok: false,
      reason:
        `Signaltypen passen nicht: ${refOf(source.node, source.port)} ist ` +
        `${signalLabel(from.type)}, ${refOf(target.node, target.port)} erwartet ` +
        signalLabel(to.type),
    };
  }
  const key = refOf(target.node, target.port);
  const replaces = model.wires[key] ?? null;
  if (replaces === refOf(source.node, source.port)) {
    return { ok: false, reason: 'Diese Leitung gibt es schon' };
  }
  const loops = stateLessLoops(withWire(model, source, target), catalog);
  const own = loops.find((members) => members.includes(source.node) && members.includes(target.node));
  if (own) {
    return {
      ok: false,
      reason: `Schleife ohne Zustandsknoten: ${own.join(', ')} (ein Umschalter, Wechsler oder eine Verzögerung in der Schleife erlaubt sie)`,
    };
  }
  return { ok: true, replaces };
}

/** Wording of a stored German wire-check reason in the active language. */
export function wireReason(reason: string): string {
  if (language() !== 'en') return reason;
  const noOut = /^(.+) hat keinen Ausgang (.+)$/.exec(reason);
  if (noOut) return `${noOut[1]} has no output ${noOut[2]}`;
  const noIn = /^(.+) hat keinen Eingang (.+)$/.exec(reason);
  if (noIn) return `${noIn[1]} has no input ${noIn[2]}`;
  const types =
    /^Signaltypen passen nicht: (.+) ist (.+), (.+) erwartet (.+)$/.exec(reason);
  if (types) {
    return `Signal types do not match: ${types[1]} is ${types[2]}, ${types[3]} expects ${types[4]}`;
  }
  const loop =
    /^Schleife ohne Zustandsknoten: (.+) \(ein Umschalter, Wechsler oder eine Verzögerung in der Schleife erlaubt sie\)$/.exec(
      reason,
    );
  if (loop) {
    return `Loop without a state node: ${loop[1]} (a toggle, changer or delay in the loop allows it)`;
  }
  if (reason === 'Ein Knoten darf nicht mit sich selbst verbunden werden') {
    return 'A node cannot be connected to itself';
  }
  if (reason === 'Diese Leitung gibt es schon') return 'This wire already exists';
  return reason;
}

export type TargetState = 'free' | 'taken' | 'blocked';

export interface Candidate {
  target: PortRef;
  state: TargetState;
  /** Why the wire is refused, for `blocked`. */
  reason: string | null;
}

/** Every input of the other nodes with the same signal type as `source`, and what a drop there would do. */
export function candidateTargets(
  model: GraphModel,
  catalog: GraphCatalog,
  source: PortRef,
): Candidate[] {
  const nodes = resolveNodes(model, catalog);
  const from = findPort(nodes, source, 'out');
  if (!from) return [];
  const result: Candidate[] = [];
  for (const [id, item] of nodes) {
    if (id === source.node) continue;
    for (const port of item.ports) {
      if (port.direction !== 'in' || port.type !== from.type) continue;
      const target = { node: id, port: port.name };
      const verdict = checkConnection(model, catalog, source, target);
      result.push(
        verdict.ok
          ? { target, state: verdict.replaces ? 'taken' : 'free', reason: null }
          : { target, state: 'blocked', reason: verdict.reason },
      );
    }
  }
  return result;
}

export interface SourceChoice {
  source: PortRef;
  /** `Weiche · out0` */
  label: string;
  /** Set when the wire is refused (loop); the list shows it disabled. */
  blocked: string | null;
}

/** Outputs that may feed `target`: same signal type, another node. */
export function sourceChoices(
  model: GraphModel,
  catalog: GraphCatalog,
  target: PortRef,
): SourceChoice[] {
  const nodes = resolveNodes(model, catalog);
  const to = findPort(nodes, target, 'in');
  if (!to) return [];
  const choices: SourceChoice[] = [];
  for (const [id, item] of nodes) {
    if (id === target.node) continue;
    for (const port of item.ports) {
      if (port.direction !== 'out' || port.type !== to.type) continue;
      const source = { node: id, port: port.name };
      const verdict = checkConnection(model, catalog, source, target);
      const same = !verdict.ok && verdict.reason === 'Diese Leitung gibt es schon';
      choices.push({
        source,
        label: `${id} · ${portLabel(item.type.label, portText(port))}`,
        blocked: verdict.ok || same ? null : verdict.reason,
      });
    }
  }
  return choices;
}

export interface MissingInput {
  node: string;
  port: string;
}

/** Required inputs without a wire. */
export function missingInputs(model: GraphModel, catalog: GraphCatalog): MissingInput[] {
  const missing: MissingInput[] = [];
  for (const [id, item] of resolveNodes(model, catalog)) {
    for (const port of item.ports) {
      if (port.direction === 'in' && port.required && !model.wires[refOf(id, port.name)]) {
        missing.push({ node: id, port: port.name });
      }
    }
  }
  return missing;
}

/** Wires whose ends do not exist (any more): node or port missing, or types differ. */
export function brokenWires(model: GraphModel, catalog: GraphCatalog): string[] {
  const nodes = resolveNodes(model, catalog);
  const broken: string[] = [];
  for (const [target, source] of Object.entries(model.wires)) {
    const to = parseRef(target);
    const from = parseRef(source);
    const input = to && findPort(nodes, to, 'in');
    const output = from && findPort(nodes, from, 'out');
    if (!input || !output || input.type !== output.type) broken.push(target);
  }
  return broken;
}
