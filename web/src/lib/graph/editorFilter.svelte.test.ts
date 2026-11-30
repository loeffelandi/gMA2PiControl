import { describe, expect, it } from 'vitest';

import { midicraft } from '../testing';
import { blockLayout } from './blocks';
import { deviceContext } from './devices';
import { GraphEditor } from './editor.svelte';
import { catalog } from './fixtures';
import { functionsOf } from './functions';
import { placeNodes } from './layout';
import { fromRaw, moveNodes, type GraphModel } from './model';

/** Two functions on two devices (`midicraft`, `faderbox`) and one lonely node. */
function graph(): GraphModel {
  return fromRaw({
    nodes: {
      key: { type: 'input.control', control: 'mc_click_1', x: 0, y: 0 },
      edge: { type: 'logic.edge', x: 300, y: 0 },
      delay: { type: 'state.delay', on_ms: 5, x: 600, y: 0 },
      pad: { type: 'input.control', device: 'faderbox', control: 'fb_1', x: 0, y: 400 },
      not: { type: 'logic.not', x: 300, y: 400 },
      not2: { type: 'logic.not', x: 600, y: 400 },
      lonely: { type: 'logic.not', x: 900, y: 900 },
    },
    wires: {
      'edge.in': 'key.held',
      'delay.in': 'edge.out',
      'not.in': 'pad.held',
      'not2.in': 'not.out',
    },
  });
}

function harness(start: GraphModel = graph()) {
  let model = $state.raw<GraphModel>(start);
  const edits: number[] = [];
  const editor = new GraphEditor({
    graphId: () => 'g',
    model: () => model,
    catalog: () => catalog,
    edit: (change) => {
      edits.push(1);
      model = change(model);
    },
    devices: () => deviceContext([midicraft]),
  });
  return { editor, edits, model: () => model };
}

const ids = (editor: GraphEditor) => editor.filteredPlaced.map((node) => node.id).sort();

describe('filtered view', () => {
  it('shows everything without a filter and offers the devices as chips', () => {
    const { editor } = harness();
    expect(editor.filterActive).toBe(false);
    expect(ids(editor)).toHaveLength(7);
    expect(editor.deviceChips.map((chip) => chip.name)).toEqual(['faderbox', 'midicraft']);
  });

  it('a device filter keeps the functions with a node on that device', () => {
    const { editor } = harness();
    editor.toggleDeviceFilter('faderbox');
    expect(editor.filterActive).toBe(true);
    expect(ids(editor)).toEqual(['not', 'not2', 'pad']);
    expect(editor.passesFilter('key')).toBe(false);

    editor.toggleDeviceFilter('midicraft');
    expect(ids(editor)).toEqual(['delay', 'edge', 'key', 'not', 'not2', 'pad']);

    editor.clearDeviceFilters();
    expect(editor.filterActive).toBe(false);
    expect(ids(editor)).toHaveLength(7);
  });

  it('a function filter shows only that function, in a block of its own', () => {
    const { editor } = harness();
    const mine = editor.functions.find((fn) => fn.nodes.includes('not'))!;
    expect(editor.functionChoices.map((item) => item.id)).toContain(mine.id);
    editor.toggleFunctionFilter(mine.id);
    expect(editor.functionFilters).toEqual([mine.id]);
    expect(ids(editor)).toEqual(['not', 'not2', 'pad']);
  });

  it('keeps device and function selection consistent', () => {
    const { editor } = harness();
    const mine = functionsOf(editor.model!).find((fn) => fn.nodes.includes('key'))!;
    editor.toggleFunctionFilter(mine.id);
    expect(ids(editor)).toEqual(['delay', 'edge', 'key']);
    // The device filter no longer admits it: the function selection is dropped.
    editor.toggleDeviceFilter('faderbox');
    expect(editor.functionFilters).toEqual([]);
    expect(ids(editor)).toEqual(['not', 'not2', 'pad']);
  });

  it('removes hidden nodes and wires from the selection', () => {
    const { editor } = harness();
    editor.select(['key', 'pad']);
    editor.selectedWire = 'edge.in';
    editor.toggleDeviceFilter('faderbox');
    expect(editor.selection).toEqual(['pad']);
    expect(editor.selectedWire).toBeNull();
  });

  it('lays the visible functions out as blocks without overlap, the draft untouched', () => {
    const { editor, edits, model } = harness();
    const before = model();
    editor.toggleDeviceFilter('midicraft');
    editor.toggleDeviceFilter('faderbox');
    const boxes = editor.filteredPlaced.map((node) => node.box);
    for (const [index, a] of boxes.entries()) {
      for (const b of boxes.slice(index + 1)) {
        const apart =
          a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y;
        expect(apart).toBe(true);
      }
    }
    expect(model()).toBe(before);
    expect(edits).toHaveLength(0);
  });

  it('moves under a filter only the view, and restores the stored positions after it', () => {
    const { editor, edits, model } = harness();
    editor.toggleDeviceFilter('faderbox');
    const at = editor.filteredPlaced.find((node) => node.id === 'pad')!.box;
    editor.select(['pad']);
    editor.nudge(1, 0);
    const moved = editor.filteredPlaced.find((node) => node.id === 'pad')!.box;
    expect(moved.x).toBe(at.x + 20);
    expect(edits).toHaveLength(0);
    expect(model().nodes.pad).toMatchObject({ x: 0, y: 400 });

    editor.clearDeviceFilters();
    expect(editor.filteredPlaced.find((node) => node.id === 'pad')!.box).toMatchObject({ x: 0, y: 400 });
  });

  it('a node added under a filter is visible, a node that existed before is not', () => {
    const { editor } = harness();
    editor.toggleDeviceFilter('faderbox');
    const added = editor.addNode('logic.not');
    expect(added).not.toBeNull();
    expect(editor.passesFilter(added!)).toBe(true);
    expect(editor.passesFilter('key')).toBe(false);
    expect(ids(editor)).toContain(added!);
  });

  it('search finds only visible nodes', () => {
    const { editor } = harness();
    expect(editor.find('logic.edge')).toContain('edge');
    editor.toggleDeviceFilter('faderbox');
    expect(editor.find('logic.edge')).toEqual([]);
    expect(editor.find('logic.not')).toContain('not');
  });

  it('frames the first match and zooms a far view in, without pulling a close view back', () => {
    const { editor } = harness();
    const queued: FrameRequestCallback[] = [];
    const real = globalThis.requestAnimationFrame;
    globalThis.requestAnimationFrame = (callback) => {
      queued.push(callback);
      return queued.length;
    };
    const finish = () => queued.at(-1)?.(performance.now() + 1000);
    try {
      editor.view = { x: 0, y: 0, zoom: 0.25 };
      const found = editor.showMatches('logic.not');
      expect(found[0]).toBe('not');
      expect(editor.selection).toEqual(['not']);
      finish();
      expect(editor.view.zoom).toBeCloseTo(1);

      editor.view = { ...editor.view, zoom: 1.5 };
      editor.focusMatch('lonely');
      finish();
      expect(editor.selection).toEqual(['lonely']);
      expect(editor.view.zoom).toBeCloseTo(1.5);
    } finally {
      globalThis.requestAnimationFrame = real;
    }
  });

  it('nothing visible: the view stays, and the filter says so', () => {
    const { editor } = harness();
    editor.toggleDeviceFilter('gone');
    expect(editor.filterActive).toBe(true);
    expect(editor.filteredPlaced).toEqual([]);
  });

  it('restores stored filters and drops unknown devices and functions', () => {
    const { editor } = harness();
    const mine = editor.functions.find((fn) => fn.nodes.includes('pad'))!;
    editor.restoreFilters(['faderbox', 'ghost'], [mine.id, 'gone']);
    expect(editor.deviceFilters).toEqual(['faderbox']);
    expect(editor.functionFilters).toEqual([mine.id]);
    expect(ids(editor)).toEqual(['not', 'not2', 'pad']);

    editor.restoreFilters(['ghost'], ['gone']);
    expect(editor.deviceFilters).toEqual([]);
    expect(editor.functionFilters).toEqual([]);
    expect(editor.filterActive).toBe(false);
  });
});

describe('blockLayout', () => {
  it('puts every function in a block of its own, one below the other', () => {
    const model = moveNodes(graph(), {});
    const fns = functionsOf(model).filter((fn) => fn.nodes.some((id) => id === 'key' || id === 'pad'));
    const positions = blockLayout(model, catalog, fns);
    expect(Object.keys(positions).sort()).toEqual(['delay', 'edge', 'key', 'not', 'not2', 'pad']);
    const placed = placeNodes(moveNodes(model, positions), catalog);
    const top = (id: string) => placed.find((node) => node.id === id)!.box.y;
    expect(Math.abs(top('key') - top('pad'))).toBeGreaterThan(0);
  });
});
