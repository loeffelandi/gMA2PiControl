/**
 * Layout of a filtered view: every visible function as its own block, the
 * blocks one below the other, hubs once in a column to the left.
 *
 * Pure.  The result is a map of positions that only the view uses; the draft
 * of the graph keeps its own coordinates.
 */

import type { GraphCatalog } from './catalog';
import type { GraphFunction } from './functions';
import {
  COLUMN_GAP,
  GRID,
  NODE_WIDTH,
  ROW_GAP,
  arrange,
  boundsOf,
  placeNodes,
  type Point,
} from './layout';
import { moveNodes, parseRef, type GraphModel } from './model';

const MARGIN = 40;
/** Space between two blocks. */
const BLOCK_GAP = 3 * GRID;

/** The part of `model` made of `ids`: those nodes and the wires between them. */
function subModel(model: GraphModel, ids: readonly string[]): GraphModel {
  const chosen = new Set(ids);
  const nodes = Object.fromEntries(ids.filter((id) => model.nodes[id]).map((id) => [id, model.nodes[id]]));
  const wires: Record<string, string> = {};
  for (const [target, source] of Object.entries(model.wires)) {
    const to = parseRef(target);
    const from = parseRef(source);
    if (to && from && chosen.has(to.node) && chosen.has(from.node)) wires[target] = source;
  }
  return { ...model, nodes, wires };
}

/** Positions for the nodes of `functions`; nodes of other functions get none. */
export function blockLayout(
  model: GraphModel,
  catalog: GraphCatalog,
  functions: readonly GraphFunction[],
): Record<string, Point> {
  const result: Record<string, Point> = {};
  const hubs = [...new Set(functions.flatMap((fn) => fn.hubs))].filter((id) => model.nodes[id]);
  const hubSet = new Set(hubs);
  const left = hubs.length > 0 ? MARGIN + NODE_WIDTH + COLUMN_GAP : MARGIN;

  let top = MARGIN;
  for (const fn of functions) {
    const members = fn.nodes.filter((id) => model.nodes[id] && !hubSet.has(id));
    if (members.length === 0) continue;
    const part = subModel(model, members);
    const local = arrange(part, catalog);
    const box = boundsOf(placeNodes(moveNodes(part, local), catalog));
    for (const id of members) {
      const at = local[id];
      if (at) result[id] = { x: left + at.x - box.x, y: top + at.y - box.y };
    }
    top += box.height + BLOCK_GAP;
  }

  // Hubs once, in the middle of the blocks' height.
  const heights = hubs.map(
    (id) => boundsOf(placeNodes(subModel(model, [id]), catalog)).height,
  );
  const stack = heights.reduce((sum, height) => sum + height, 0) + ROW_GAP * Math.max(0, hubs.length - 1);
  let y = Math.max(MARGIN, MARGIN + (top - BLOCK_GAP - MARGIN - stack) / 2);
  hubs.forEach((id, index) => {
    result[id] = { x: MARGIN, y: Math.round(y / GRID) * GRID };
    y += heights[index] + ROW_GAP;
  });
  return result;
}
