/**
 * Where a rejected save belongs in the editor.
 *
 * The daemon names the field as `graphs.<id>…`: a parameter
 * (`graphs.g.nodes.key.control`), a node (`graphs.g.nodes.key`), a wire
 * (`graphs.g.wires.switch.in`, the input is the key) or the graph itself
 * (`graphs.g`, for example a loop).  The editor shows the message at the node,
 * port or field it concerns.
 */

import { t } from '../locale.svelte';

export type ErrorTarget =
  | { kind: 'param'; graph: string; node: string; param: string }
  | { kind: 'node'; graph: string; node: string }
  | { kind: 'wire'; graph: string; node: string; port: string }
  | { kind: 'graph'; graph: string; nodes: string[] };

export function mapFieldError(field: string | null | undefined, message = ''): ErrorTarget | null {
  if (!field) return null;
  const parts = field.split('.');
  if (parts[0] !== 'graphs' || parts.length < 2) return null;
  const graph = parts[1];
  if (parts.length === 2) {
    // "Schleife ohne Zustandsknoten: a, b" names the members after the colon.
    const names = message.includes(':') ? message.split(':').slice(1).join(':') : '';
    const nodes = names
      .split(',')
      .map((name) => name.trim().replace(/\s*\(.*$/, ''))
      .filter((name) => /^[a-z0-9_-]+$/.test(name));
    return { kind: 'graph', graph, nodes };
  }
  if (parts[2] === 'nodes' && parts.length >= 4) {
    if (parts.length === 4) return { kind: 'node', graph, node: parts[3] };
    return { kind: 'param', graph, node: parts[3], param: parts.slice(4).join('.') };
  }
  if (parts[2] === 'wires' && parts.length >= 5) {
    return { kind: 'wire', graph, node: parts[3], port: parts.slice(4).join('.') };
  }
  return { kind: 'graph', graph, nodes: [] };
}

/** The error text for one node of one graph, collecting every level that concerns it. */
export function nodeError(
  target: ErrorTarget | null,
  graph: string,
  node: string,
): { text: string | null; param: string | null; port: string | null } {
  const none = { text: null, param: null, port: null };
  if (!target || target.graph !== graph) return none;
  if (target.kind === 'graph') {
    return target.nodes.includes(node)
      ? { ...none, text: t('Teil einer Schleife ohne Zustandsknoten') }
      : none;
  }
  if (target.node !== node) return none;
  if (target.kind === 'param') return { text: null, param: target.param, port: null };
  if (target.kind === 'wire') return { text: null, param: null, port: target.port };
  return { ...none, text: t('Knoten ungültig') };
}
