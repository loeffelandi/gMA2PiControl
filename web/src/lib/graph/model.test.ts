import { describe, expect, it } from 'vitest';

import { paramDefaults, resolvePorts } from './catalog';
import { catalog } from './fixtures';
import {
  addNode,
  connect,
  copyNodes,
  diffGraphs,
  disconnect,
  emptyGraph,
  fromRaw,
  idStem,
  moveNodes,
  parseRef,
  pasteClip,
  removeNodes,
  setParam,
  toRaw,
  uniqueId,
  wireSource,
  type GraphModel,
} from './model';

const layers: GraphModel = fromRaw({
  title: 'Ebenen',
  nodes: {
    key: { type: 'input.control', control: 'asl_click_1', consume: true, x: 0, y: 0 },
    layer: { type: 'input.control', control: 'asl_click_2' },
    switch: { type: 'route.switch', signal: 'bool', outputs: 2 },
    first: { type: 'ma.hardkey', hardkey: 'FIX' },
    second: { type: 'ma.hardkey', hardkey: 'SET' },
  },
  wires: {
    'switch.in': 'key.held',
    'switch.select': 'layer.held',
    'first.in': 'switch.out0',
    'second.in': 'switch.out1',
  },
});

const types = (id: string) => catalog.types.find((type) => type.id === id)!;

describe('catalog ports', () => {
  it('resolves counts and signal types from the parameters', () => {
    const names = (id: string, params = {}) =>
      resolvePorts(types(id), params).map((p) => `${p.direction}:${p.name}:${p.type}`);
    expect(names('route.switch')).toEqual(['in:in:bool', 'in:select:bool', 'out:out0:bool', 'out:out1:bool']);
    expect(names('route.switch', { signal: 'pulse', outputs: 3, selector: 'number' })).toEqual([
      'in:in:pulse',
      'in:select:number',
      'out:out0:pulse',
      'out:out1:pulse',
      'out:out2:pulse',
    ]);
    expect(names('logic.or', { inputs: 3 }).filter((p) => p.startsWith('in:'))).toEqual([
      'in:in1:bool',
      'in:in2:bool',
      'in:in3:bool',
    ]);
  });

  it('matches the ports the daemon publishes for default parameters', () => {
    for (const type of catalog.types) {
      expect(resolvePorts(type), type.id).toEqual(type.ports);
    }
  });

  it('leaves required parameters (default null) unset', () => {
    expect(paramDefaults(types('input.control'))).not.toHaveProperty('control');
    expect(paramDefaults(types('route.switch'))).toMatchObject({ signal: 'bool', outputs: 2 });
  });
});

describe('conversion', () => {
  it('splits a node into type, parameters and position and back', () => {
    expect(layers.nodes.key).toEqual({
      type: 'input.control',
      params: { control: 'asl_click_1', consume: true },
      x: 0,
      y: 0,
    });
    expect(toRaw(layers).nodes.key).toEqual({
      type: 'input.control',
      control: 'asl_click_1',
      consume: true,
      x: 0,
      y: 0,
    });
    expect(fromRaw(toRaw(layers))).toEqual(layers);
  });

  it('splits "node.port" at the first dot', () => {
    expect(parseRef('switch.out0')).toEqual({ node: 'switch', port: 'out0' });
    expect(parseRef('nodot')).toBeNull();
    expect(parseRef('.x')).toBeNull();
  });
});

describe('patch', () => {
  const stored = { layers: toRaw(layers) };
  const patch = (model: GraphModel | null) => diffGraphs(stored, { layers: model });

  it('is empty for an unchanged graph', () => {
    expect(patch(layers)).toBeUndefined();
    expect(patch(fromRaw({ nodes: {}, wires: {} }))).toBeDefined();
  });

  it('sends only the changed parameter', () => {
    const next = setParam(layers, catalog, 'first', 'hardkey', 'GO').model;
    expect(patch(next)).toEqual({ graphs: { layers: { nodes: { first: { hardkey: 'GO' } } } } });
  });

  it('sends a new node whole and a removed wire as null', () => {
    let next = addNode(layers, 'note', 'meta.note', { x: 5, y: 6 }, { text: 'hi' });
    next = disconnect(next, { node: 'first', port: 'in' });
    expect(patch(next)).toEqual({
      graphs: {
        layers: {
          nodes: { note: { type: 'meta.note', text: 'hi', x: 5, y: 6 } },
          wires: { 'first.in': null },
        },
      },
    });
  });

  it('nulls everything that disappears when a node goes', () => {
    const next = removeNodes(layers, ['switch']);
    expect(patch(next)).toEqual({
      graphs: {
        layers: {
          nodes: { switch: null },
          wires: { 'switch.in': null, 'switch.select': null, 'first.in': null, 'second.in': null },
        },
      },
    });
  });

  it('nulls parameters the new type no longer has', () => {
    const next: GraphModel = {
      ...layers,
      nodes: { ...layers.nodes, second: { type: 'meta.note', params: { text: 'x' } } },
    };
    expect(patch(next)).toEqual({
      graphs: { layers: { nodes: { second: { type: 'meta.note', hardkey: null, text: 'x' } } } },
    });
  });

  it('writes a new graph whole and deletes a stored one with null', () => {
    expect(diffGraphs(stored, { fresh: emptyGraph('Neu') })).toEqual({
      graphs: { fresh: { title: 'Neu', enabled: true, nodes: {}, wires: {} } },
    });
    expect(patch(null)).toEqual({ graphs: { layers: null } });
    expect(diffGraphs(stored, { never: null })).toBeUndefined();
  });

  it('treats a stored graph without title and enabled like the defaults', () => {
    const bare = { g: { nodes: {}, wires: {} } };
    expect(diffGraphs(bare, { g: emptyGraph() })).toBeUndefined();
  });

  it('writes the switch of a graph off as one boolean', () => {
    expect(patch({ ...layers, enabled: false })).toEqual({ graphs: { layers: { enabled: false } } });
  });
});

describe('editing', () => {
  it('drops the wires that no longer fit when a parameter changes the ports', () => {
    const { model, dropped } = setParam(layers, catalog, 'switch', 'signal', 'pulse');
    expect(dropped.sort()).toEqual(['first.in', 'second.in', 'switch.in']);
    expect(model.wires).toEqual({ 'switch.select': 'layer.held' });
  });

  it('drops the wire of a port that is gone', () => {
    let model = addNode(layers, 'any', 'logic.or', undefined, { inputs: 3 });
    model = connect(model, { node: 'key', port: 'held' }, { node: 'any', port: 'in3' });
    expect(setParam(model, catalog, 'any', 'inputs', 4).dropped).toEqual([]);
    const fewer = setParam(model, catalog, 'any', 'inputs', 2);
    expect(fewer.dropped).toEqual(['any.in3']);
    expect(fewer.model.wires['any.in3']).toBeUndefined();
    expect(fewer.model.wires['switch.in']).toBe('key.held');
  });

  it('drops the wires of a removed node', () => {
    expect(removeNodes(layers, ['key']).wires['switch.in']).toBeUndefined();
  });

  it('removes a parameter with undefined so the default applies again', () => {
    const { model } = setParam(layers, catalog, 'key', 'consume', undefined);
    expect(model.nodes.key.params).toEqual({ control: 'asl_click_1' });
  });

  it('keeps one wire per input', () => {
    const next = connect(layers, { node: 'layer', port: 'held' }, { node: 'switch', port: 'in' });
    expect(wireSource(next, { node: 'switch', port: 'in' })).toEqual({ node: 'layer', port: 'held' });
    expect(Object.keys(next.wires)).toHaveLength(4);
  });

  it('moves nodes', () => {
    expect(moveNodes(layers, { first: { x: 1, y: 2 } }).nodes.first).toMatchObject({ x: 1, y: 2 });
  });

  it('makes unique ids from a stem', () => {
    expect(uniqueId(['switch', 'switch2'], 'switch')).toBe('switch3');
    expect(uniqueId([], 'Ä Taste!')).toBe('taste');
    expect(uniqueId([], '')).toBe('knoten');
    expect(idStem('route.switch')).toBe('switch');
    expect(uniqueId([], 'a'.repeat(60), 48)).toHaveLength(44);
  });
});

describe('copy and paste', () => {
  it('copies nodes with their internal wires only', () => {
    const clip = copyNodes(layers, ['key', 'switch', 'first']);
    expect(Object.keys(clip.nodes)).toEqual(['key', 'switch', 'first']);
    expect(clip.wires).toEqual({ 'switch.in': 'key.held', 'first.in': 'switch.out0' });
  });

  it('pastes with new ids, rewired inside the copy and shifted', () => {
    const clip = copyNodes(layers, ['key', 'switch', 'first']);
    const { model, ids } = pasteClip(layers, clip, { x: 100, y: 50 });
    expect(ids).toEqual({ key: 'key2', switch: 'switch2', first: 'first2' });
    expect(model.wires['switch2.in']).toBe('key2.held');
    expect(model.wires['first2.in']).toBe('switch2.out0');
    expect(model.nodes.key2).toMatchObject({ x: 100, y: 50, params: { control: 'asl_click_1' } });
    expect(model.nodes.switch2.x).toBeUndefined();
    expect(Object.keys(layers.nodes)).toHaveLength(5); // the original is untouched
  });
});
