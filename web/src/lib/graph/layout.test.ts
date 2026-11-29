import { describe, expect, it } from 'vitest';

import { catalog } from './fixtures';
import { History } from './history';
import {
  GRID,
  NODE_WIDTH,
  PORTS_TOP,
  ROW_HEIGHT,
  arrange,
  autoPositions,
  boundsOf,
  depths,
  fitView,
  freeSpot,
  overlaps,
  placeNodes,
  portPoint,
  snap,
  toGraph,
  wirePath,
  zoomAt,
} from './layout';
import { fromRaw, moveNodes } from './model';

const model = fromRaw({
  nodes: {
    key: { type: 'input.control', control: 'fix', x: 100, y: 60 },
    switch: { type: 'route.switch', outputs: 3 },
    hard: { type: 'ma.hardkey', hardkey: 'FIX' },
  },
  wires: { 'switch.in': 'key.held', 'hard.in': 'switch.out0' },
});

describe('placement', () => {
  const placed = placeNodes(model, catalog);
  const key = placed.find((n) => n.id === 'key')!;
  const sw = placed.find((n) => n.id === 'switch')!;

  it('sizes a node by its rows and puts ports on the edges', () => {
    expect(key.box.x).toBe(100);
    expect(key.box.width).toBe(NODE_WIDTH);
    expect(key.outputs.map((p) => p.name)).toEqual(['held', 'pressed', 'released', 'delta', 'value']);
    expect(key.outputs[1]).toMatchObject({ x: 100 + NODE_WIDTH, y: 60 + PORTS_TOP + 1.5 * ROW_HEIGHT });
    expect(sw.inputs.map((p) => p.name)).toEqual(['in', 'select']);
    expect(sw.outputs).toHaveLength(3);
    expect(sw.box.height).toBeGreaterThan(key.box.height - 3 * ROW_HEIGHT);
  });

  it('places nodes without a position by depth', () => {
    expect(depths(model)).toEqual({ key: 0, switch: 1, hard: 2 });
    const auto = autoPositions(model);
    expect(Object.keys(auto)).toEqual(['switch', 'hard']);
    expect(auto.switch.x).toBeLessThan(auto.hard.x);
    expect(sw.auto).toBe(true);
    expect(key.auto).toBe(false);
  });

  it('finds wire ends and draws a curve between them', () => {
    const from = portPoint(placed, { node: 'key', port: 'held' }, 'out')!;
    const to = portPoint(placed, { node: 'switch', port: 'in' }, 'in')!;
    expect(from.x).toBe(100 + NODE_WIDTH);
    expect(portPoint(placed, { node: 'key', port: 'nope' }, 'out')).toBeNull();
    expect(wirePath(from, to)).toMatch(/^M [\d.]+ [\d.]+ C /);
  });

  it('keeps depth finite in a loop', () => {
    const loop = fromRaw({
      nodes: { a: { type: 'logic.not' }, b: { type: 'logic.not' } },
      wires: { 'a.in': 'b.out', 'b.in': 'a.out' },
    });
    expect(Object.keys(depths(loop)).sort()).toEqual(['a', 'b']);
  });
});

describe('arrange', () => {
  // Shaped like the standard graph: several keys into or-nodes, a state, LEDs and signals.
  const crowded = fromRaw({
    nodes: {
      toggle_key1: { type: 'input.control', control: 'a', x: 0, y: 0 },
      toggle_key2: { type: 'input.control', control: 'b', x: 0, y: 90 },
      modifier_key1: { type: 'input.control', control: 'c', x: 0, y: 180 },
      fine_key1: { type: 'input.control', control: 'd', x: 0, y: 270 },
      toggle_or1: { type: 'logic.or', inputs: 2, signal: 'pulse', x: 220, y: 0 },
      mode: { type: 'state.toggle', x: 440, y: 0 },
      active: { type: 'logic.or', inputs: 2, signal: 'bool', x: 660, y: 0 },
      led_fine: { type: 'led.set', device: 'asl', note: 10, x: 660, y: 90 },
      status: { type: 'status.signal', name: 's', signal: 'bool', x: 880, y: 0 },
    },
    wires: {
      'toggle_or1.in1': 'toggle_key1.pressed',
      'toggle_or1.in2': 'toggle_key2.pressed',
      'mode.toggle': 'toggle_or1.out',
      'active.in1': 'mode.out',
      'active.in2': 'modifier_key1.held',
      'led_fine.on': 'fine_key1.held',
      'status.in': 'active.out',
    },
  });

  it('puts nodes in columns by depth without any two overlapping', () => {
    const positions = arrange(crowded, catalog);
    const placed = placeNodes(moveNodes(crowded, positions), catalog);
    for (const a of placed) {
      for (const b of placed) {
        if (a.id >= b.id) continue;
        const apart =
          a.box.x + a.box.width <= b.box.x ||
          b.box.x + b.box.width <= a.box.x ||
          a.box.y + a.box.height <= b.box.y ||
          b.box.y + b.box.height <= a.box.y;
        expect(apart, `${a.id} / ${b.id}`).toBe(true);
      }
    }
    expect(positions.toggle_key1.x).toBeLessThan(positions.toggle_or1.x);
    expect(positions.mode.x).toBeLessThan(positions.active.x);
    expect(positions.active.x).toBeLessThan(positions.status.x);
  });

  it('keeps the order of the inputs and lines nodes up with what feeds them', () => {
    const positions = arrange(crowded, catalog);
    const inputs = ['toggle_key1', 'toggle_key2', 'modifier_key1', 'fine_key1'];
    const ys = inputs.map((id) => positions[id].y);
    expect([...ys].sort((a, b) => a - b)).toEqual(ys);
    // The Fine LED sits level with its key, not at the top of its column.
    expect(positions.led_fine.y).toBeGreaterThan(positions.toggle_key2.y);
  });
});

describe('view', () => {
  it('keeps the point under the pointer fixed while zooming', () => {
    const view = { x: 10, y: 20, zoom: 1 };
    const zoomed = zoomAt(view, { x: 100, y: 50 }, 2);
    expect(toGraph(zoomed, { x: 100, y: 50 })).toEqual(toGraph(view, { x: 100, y: 50 }));
    expect(zoomAt(view, { x: 0, y: 0 }, 1000).zoom).toBe(2.5);
  });

  it('fits a box into the surface and never zooms in past 1', () => {
    const box = { x: 0, y: 0, width: 2000, height: 1000 };
    const view = fitView(box, { width: 1000, height: 600 });
    expect(view.zoom).toBeLessThan(1);
    expect(fitView({ x: 0, y: 0, width: 10, height: 10 }, { width: 1000, height: 600 }).zoom).toBe(1);
    expect(boundsOf([]).width).toBeGreaterThan(0);
  });

  it('culls boxes outside the surface', () => {
    const view = { x: 0, y: 0, zoom: 1 };
    const size = { width: 500, height: 400 };
    expect(overlaps({ x: 10, y: 10, width: 50, height: 50 }, view, size)).toBe(true);
    expect(overlaps({ x: 2000, y: 10, width: 50, height: 50 }, view, size)).toBe(false);
  });

  it('snaps to the grid and finds a free spot right of the nodes', () => {
    expect(snap(GRID * 2 + 3)).toBe(GRID * 2);
    const placed = placeNodes(model, catalog);
    const spot = freeSpot(placed);
    expect(spot.x).toBeGreaterThan(boundsOf(placed).x + boundsOf(placed).width);
    expect(freeSpot([], { x: 33, y: 47 })).toEqual({ x: 40, y: 40 });
  });
});

describe('history', () => {
  it('undoes and redoes snapshots and forgets the future on a new change', () => {
    const history = new History<string>();
    history.record('a');
    history.record('b');
    expect(history.undo('c')).toBe('b');
    expect(history.undo('b')).toBe('a');
    expect(history.undo('a')).toBeUndefined();
    expect(history.redo('a')).toBe('b');
    history.record('x');
    expect(history.canRedo).toBe(false);
    history.clear();
    expect(history.canUndo).toBe(false);
  });

  it('keeps at most `limit` steps', () => {
    const history = new History<number>(2);
    [1, 2, 3].forEach((n) => history.record(n));
    expect(history.undo(4)).toBe(3);
    expect(history.undo(3)).toBe(2);
    expect(history.undo(2)).toBeUndefined();
  });
});
