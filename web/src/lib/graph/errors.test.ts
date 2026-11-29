import { describe, expect, it } from 'vitest';

import { mapFieldError, nodeError } from './errors';

describe('mapFieldError', () => {
  it('maps a parameter, a node, a wire and the graph', () => {
    expect(mapFieldError('graphs.g.nodes.key.control')).toEqual({
      kind: 'param', graph: 'g', node: 'key', param: 'control',
    });
    expect(mapFieldError('graphs.g.nodes.key')).toEqual({ kind: 'node', graph: 'g', node: 'key' });
    expect(mapFieldError('graphs.g.wires.switch.in')).toEqual({
      kind: 'wire', graph: 'g', node: 'switch', port: 'in',
    });
  });

  it('reads the members of a loop from the message', () => {
    expect(
      mapFieldError('graphs.g', 'Schleife ohne Zustandsknoten: not, and'),
    ).toEqual({ kind: 'graph', graph: 'g', nodes: ['not', 'and'] });
  });

  it('ignores other fields', () => {
    expect(mapFieldError('web.port')).toBeNull();
    expect(mapFieldError(null)).toBeNull();
  });
});

describe('nodeError', () => {
  it('tells a node which of its parts is concerned', () => {
    const wire = mapFieldError('graphs.g.wires.switch.in');
    expect(nodeError(wire, 'g', 'switch')).toMatchObject({ port: 'in' });
    expect(nodeError(wire, 'g', 'other')).toMatchObject({ port: null, param: null, text: null });
    expect(nodeError(wire, 'h', 'switch').port).toBeNull();
    const loop = mapFieldError('graphs.g', 'Schleife ohne Zustandsknoten: not, and');
    expect(nodeError(loop, 'g', 'and').text).toMatch(/Schleife/);
  });
});
