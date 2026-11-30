/**
 * Geometry of the drawing surface.
 *
 * Node size follows from the number of ports, so positions and wire ends are
 * plain arithmetic: deterministic, testable without a browser, and cheap
 * enough to cull what is off screen.
 */

import { indexTypes, resolvePorts } from './catalog';
import type { GraphCatalog, GraphPort } from './catalog';
import { parseRef } from './model';
import type { GraphModel, PortRef } from './model';

export const NODE_WIDTH = 246;
/** Two text lines: the type name may wrap, the id sits beside it and must not collide. */
export const HEADER_HEIGHT = 42;
/** Line under the header: device and the key parameters. */
export const DETAIL_HEIGHT = 22;
/** First port row starts here. */
export const PORTS_TOP = HEADER_HEIGHT + DETAIL_HEIGHT;
export const ROW_HEIGHT = 24;
const BOTTOM_PAD = 6;
/** Space between the columns and the nodes of `arrange`. */
export const COLUMN_GAP = 110;
export const ROW_GAP = 24;
export const PORT_RADIUS = 6;
export const GRID = 20;

export interface Point {
  x: number;
  y: number;
}

export interface Box extends Point {
  width: number;
  height: number;
}

export interface PlacedPort extends GraphPort {
  /** Centre of the port marker in graph coordinates. */
  x: number;
  y: number;
  /** Row inside its column, for keyboard order. */
  index: number;
}

export interface PlacedNode {
  id: string;
  type: string;
  box: Box;
  inputs: PlacedPort[];
  outputs: PlacedPort[];
  /** True when the node has no stored position and was placed automatically. */
  auto: boolean;
}

function rowsOf(ports: readonly GraphPort[]): { inputs: GraphPort[]; outputs: GraphPort[] } {
  return {
    inputs: ports.filter((port) => port.direction === 'in'),
    outputs: ports.filter((port) => port.direction === 'out'),
  };
}

export function nodeHeight(inputs: number, outputs: number): number {
  return PORTS_TOP + Math.max(1, inputs, outputs) * ROW_HEIGHT + BOTTOM_PAD;
}

/** Depth of every node: the longest chain of wires leading to it (loops are cut where they close). */
export function depths(model: GraphModel): Record<string, number> {
  const incoming = new Map<string, string[]>(Object.keys(model.nodes).map((id) => [id, []]));
  for (const [target, source] of Object.entries(model.wires)) {
    const to = parseRef(target);
    const from = parseRef(source);
    if (to && from && incoming.has(to.node) && incoming.has(from.node) && to.node !== from.node) {
      incoming.get(to.node)!.push(from.node);
    }
  }
  const result: Record<string, number> = {};
  const visiting = new Set<string>();
  const depth = (id: string): number => {
    if (id in result) return result[id];
    if (visiting.has(id)) return 0;
    visiting.add(id);
    const value = Math.max(-1, ...incoming.get(id)!.map(depth)) + 1;
    visiting.delete(id);
    result[id] = value;
    return value;
  };
  for (const id of incoming.keys()) depth(id);
  return result;
}

/** Positions for nodes without one: columns by depth, rows below the placed nodes. */
export function autoPositions(model: GraphModel): Record<string, Point> {
  const columns = depths(model);
  const rows = new Map<number, number>();
  const result: Record<string, Point> = {};
  for (const [id, node] of Object.entries(model.nodes)) {
    if (node.x !== undefined && node.y !== undefined) continue;
    const column = columns[id] ?? 0;
    const row = rows.get(column) ?? 0;
    rows.set(column, row + 1);
    result[id] = { x: 40 + column * (NODE_WIDTH + 80), y: 40 + row * 140 };
  }
  return result;
}

/**
 * A tidy layout for the whole graph: columns by depth (inputs left, outputs
 * right), each node as level as possible with the nodes that feed it, and no
 * two nodes on top of each other.  Within the first column the current order
 * is kept, so nodes that belong together stay together.
 */
export function arrange(model: GraphModel, catalog: GraphCatalog): Record<string, Point> {
  const types = indexTypes(catalog);
  const height = (id: string): number => {
    const node = model.nodes[id];
    const type = types.get(node.type);
    const { inputs, outputs } = rowsOf(type ? resolvePorts(type, node.params) : []);
    return nodeHeight(inputs.length, outputs.length);
  };
  const sources = new Map<string, string[]>(Object.keys(model.nodes).map((id) => [id, []]));
  for (const [target, source] of Object.entries(model.wires)) {
    const to = parseRef(target);
    const from = parseRef(source);
    if (to && from && sources.has(to.node) && sources.has(from.node) && to.node !== from.node) {
      sources.get(to.node)!.push(from.node);
    }
  }
  const depth = depths(model);
  const order = Object.keys(model.nodes);
  const columns = new Map<number, string[]>();
  for (const id of order) {
    const column = depth[id] ?? 0;
    columns.set(column, [...(columns.get(column) ?? []), id]);
  }
  const top = 40;
  const centre: Record<string, number> = {};
  const result: Record<string, Point> = {};
  for (const column of [...columns.keys()].sort((a, b) => a - b)) {
    const ids = columns.get(column)!;
    const wanted = new Map<string, number>();
    for (const id of ids) {
      const fed = sources.get(id)!.filter((source) => source in centre);
      if (fed.length) wanted.set(id, fed.reduce((sum, source) => sum + centre[source], 0) / fed.length);
    }
    // The first column keeps its order; later ones follow their sources, unfed nodes last.
    const sorted =
      column === 0
        ? [...ids].sort(
            (a, b) =>
              (model.nodes[a].y ?? 0) - (model.nodes[b].y ?? 0) || order.indexOf(a) - order.indexOf(b),
          )
        : [...ids].sort((a, b) => {
            const wa = wanted.get(a);
            const wb = wanted.get(b);
            if (wa === undefined || wb === undefined) {
              return wa === wb ? order.indexOf(a) - order.indexOf(b) : wa === undefined ? 1 : -1;
            }
            return wa - wb;
          });
    let bottom = top;
    for (const id of sorted) {
      const h = height(id);
      const target = wanted.get(id);
      const y = Math.max(bottom, target === undefined ? bottom : target - h / 2);
      const snapped = Math.ceil(y / GRID) * GRID;
      result[id] = { x: top + column * (NODE_WIDTH + COLUMN_GAP), y: snapped };
      centre[id] = snapped + h / 2;
      bottom = snapped + h + ROW_GAP;
    }
  }
  return result;
}

export function placeNodes(model: GraphModel, catalog: GraphCatalog): PlacedNode[] {
  const types = indexTypes(catalog);
  const auto = autoPositions(model);
  return Object.entries(model.nodes).map(([id, node]) => {
    const type = types.get(node.type);
    const { inputs, outputs } = rowsOf(type ? resolvePorts(type, node.params) : []);
    const height = nodeHeight(inputs.length, outputs.length);
    const stored = node.x !== undefined && node.y !== undefined;
    const origin = stored ? { x: node.x!, y: node.y! } : (auto[id] ?? { x: 0, y: 0 });
    const place = (ports: GraphPort[], side: 'in' | 'out'): PlacedPort[] =>
      ports.map((port, index) => ({
        ...port,
        index,
        x: origin.x + (side === 'in' ? 0 : NODE_WIDTH),
        y: origin.y + PORTS_TOP + index * ROW_HEIGHT + ROW_HEIGHT / 2,
      }));
    return {
      id,
      type: node.type,
      box: { ...origin, width: NODE_WIDTH, height },
      inputs: place(inputs, 'in'),
      outputs: place(outputs, 'out'),
      auto: !stored,
    };
  });
}

export function portPoint(
  nodes: readonly PlacedNode[],
  ref: PortRef,
  direction: 'in' | 'out',
): Point | null {
  const node = nodes.find((item) => item.id === ref.node);
  const port = (direction === 'in' ? node?.inputs : node?.outputs)?.find((p) => p.name === ref.port);
  return port ? { x: port.x, y: port.y } : null;
}

/** Cubic wire from an output to an input; it bulges sideways, more for far ends. */
export function wirePath(from: Point, to: Point): string {
  const reach = Math.max(40, Math.abs(to.x - from.x) / 2);
  return `M ${from.x} ${from.y} C ${from.x + reach} ${from.y}, ${to.x - reach} ${to.y}, ${to.x} ${to.y}`;
}

export function boundsOf(nodes: readonly PlacedNode[]): Box {
  if (!nodes.length) return { x: 0, y: 0, width: 600, height: 400 };
  const left = Math.min(...nodes.map((n) => n.box.x));
  const top = Math.min(...nodes.map((n) => n.box.y));
  const right = Math.max(...nodes.map((n) => n.box.x + n.box.width));
  const bottom = Math.max(...nodes.map((n) => n.box.y + n.box.height));
  return { x: left, y: top, width: right - left, height: bottom - top };
}

export interface View {
  /** Graph point at the top left of the surface. */
  x: number;
  y: number;
  zoom: number;
}

export const MIN_ZOOM = 0.2;
export const MAX_ZOOM = 2.5;

export const clampZoom = (zoom: number): number => Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, zoom));

/** Keep the graph point under `anchor` (screen pixels) fixed while zooming. */
export function zoomAt(view: View, anchor: Point, factor: number): View {
  const zoom = clampZoom(view.zoom * factor);
  if (zoom === view.zoom) return view;
  return {
    zoom,
    x: view.x + anchor.x / view.zoom - anchor.x / zoom,
    y: view.y + anchor.y / view.zoom - anchor.y / zoom,
  };
}

/** View that shows `box` completely in a surface of `size` pixels, with a margin. */
export function fitView(box: Box, size: { width: number; height: number }, margin = 40): View {
  const zoom = clampZoom(
    Math.min(
      (size.width - 2 * margin) / Math.max(1, box.width),
      (size.height - 2 * margin) / Math.max(1, box.height),
      1,
    ),
  );
  return {
    zoom,
    x: box.x + box.width / 2 - size.width / 2 / zoom,
    y: box.y + box.height / 2 - size.height / 2 / zoom,
  };
}

export function toGraph(view: View, screen: Point): Point {
  return { x: view.x + screen.x / view.zoom, y: view.y + screen.y / view.zoom };
}

export function overlaps(box: Box, view: View, size: { width: number; height: number }, pad = 80): boolean {
  const left = view.x - pad;
  const top = view.y - pad;
  const right = view.x + size.width / view.zoom + pad;
  const bottom = view.y + size.height / view.zoom + pad;
  return box.x < right && box.x + box.width > left && box.y < bottom && box.y + box.height > top;
}

export const snap = (value: number): number => Math.round(value / GRID) * GRID;

/** Free spot for a new node: right of everything, or at `near` when given. */
export function freeSpot(nodes: readonly PlacedNode[], near?: Point): Point {
  if (near) return { x: snap(near.x), y: snap(near.y) };
  if (!nodes.length) return { x: 40, y: 40 };
  const box = boundsOf(nodes);
  return { x: snap(box.x + box.width + 60), y: snap(box.y) };
}
