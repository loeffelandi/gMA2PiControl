import { describe, expect, it } from 'vitest';

import {
  brokenWires,
  candidateTargets,
  checkConnection,
  missingInputs,
  sourceChoices,
  stateLessLoops,
} from './check';
import { catalog } from './fixtures';
import { addNode, connect, fromRaw, type GraphModel } from './model';

const graph = (nodes: Record<string, Record<string, unknown>>, wires: Record<string, string> = {}): GraphModel =>
  fromRaw({ nodes, wires });

const base = graph(
  {
    key: { type: 'input.control', control: 'fix' },
    other: { type: 'input.control', control: 'set' },
    not: { type: 'logic.not' },
    and: { type: 'logic.and', inputs: 2 },
    hard: { type: 'ma.hardkey', hardkey: 'FIX' },
    toggle: { type: 'state.toggle' },
    constant: { type: 'input.constant', signal: 'number', value: 1 },
  },
  { 'not.in': 'key.held' },
);

const ref = (node: string, port: string) => ({ node, port });

describe('checkConnection', () => {
  it('accepts matching types and says nothing is replaced', () => {
    expect(checkConnection(base, catalog, ref('key', 'held'), ref('hard', 'in'))).toEqual({
      ok: true,
      replaces: null,
    });
  });

  it('names both ends when the types differ', () => {
    const verdict = checkConnection(base, catalog, ref('key', 'pressed'), ref('hard', 'in'));
    expect(verdict).toEqual({
      ok: false,
      reason:
        'Signaltypen passen nicht: key.pressed ist Impuls (pulse), hard.in erwartet Pegel (bool)',
    });
  });

  it('refuses a node wired to itself', () => {
    expect(checkConnection(base, catalog, ref('not', 'out'), ref('not', 'in'))).toEqual({
      ok: false,
      reason: 'Ein Knoten darf nicht mit sich selbst verbunden werden',
    });
  });

  it('reports the wire an occupied input would lose', () => {
    expect(checkConnection(base, catalog, ref('other', 'held'), ref('not', 'in'))).toEqual({
      ok: true,
      replaces: 'key.held',
    });
    expect(checkConnection(base, catalog, ref('key', 'held'), ref('not', 'in'))).toEqual({
      ok: false,
      reason: 'Diese Leitung gibt es schon',
    });
  });

  it('refuses unknown ports with their name', () => {
    expect(checkConnection(base, catalog, ref('key', 'nope'), ref('hard', 'in'))).toEqual({
      ok: false,
      reason: 'key hat keinen Ausgang nope',
    });
    expect(checkConnection(base, catalog, ref('key', 'held'), ref('hard', 'nope'))).toEqual({
      ok: false,
      reason: 'hard hat keinen Eingang nope',
    });
  });

  it('refuses a loop without state node and lists its members', () => {
    const chain = connect(base, ref('not', 'out'), ref('and', 'in1'));
    const verdict = checkConnection(chain, catalog, ref('and', 'out'), ref('not', 'in'));
    expect(verdict.ok).toBe(false);
    expect(!verdict.ok && verdict.reason).toMatch(/^Schleife ohne Zustandsknoten: not, and/);
  });

  it('allows a loop through a state node', () => {
    const model = graph(
      {
        edge: { type: 'logic.edge' },
        toggle: { type: 'state.toggle' },
        not: { type: 'logic.not' },
      },
      { 'toggle.toggle': 'edge.rising', 'not.in': 'toggle.out' },
    );
    const closing = checkConnection(model, catalog, ref('not', 'out'), ref('edge', 'in'));
    expect(closing).toEqual({ ok: true, replaces: null });
    const closed = connect(model, ref('not', 'out'), ref('edge', 'in'));
    expect(stateLessLoops(closed, catalog)).toEqual([]);
  });
});

describe('candidates and sources', () => {
  it('marks free, taken and blocked inputs of the same type', () => {
    const found = candidateTargets(base, catalog, ref('other', 'held'));
    const state = (node: string, port: string) =>
      found.find((c) => c.target.node === node && c.target.port === port)?.state;
    expect(state('hard', 'in')).toBe('free');
    expect(state('not', 'in')).toBe('taken');
    expect(state('and', 'in1')).toBe('free');
    expect(state('constant', 'value')).toBeUndefined(); // other type, not offered
    expect(found.every((c) => c.target.node !== 'other')).toBe(true);
  });

  it('lists the outputs of the right type for an input, loop causing ones disabled', () => {
    const chain = connect(connect(base, ref('not', 'out'), ref('and', 'in1')), ref('and', 'out'), ref('hard', 'in'));
    const choices = sourceChoices(chain, catalog, ref('not', 'in'));
    const labels = choices.map((c) => c.label);
    expect(labels).toContain('key · Control · held');
    expect(labels).toContain('other · Control · held');
    expect(labels).not.toContain('not · Nicht · out'); // never itself
    const loop = choices.find((c) => c.source.node === 'and');
    expect(loop?.blocked).toMatch(/Schleife ohne Zustandsknoten/);
    const current = choices.find((c) => c.source.node === 'key' && c.source.port === 'held');
    expect(current?.blocked).toBeNull();
    expect(choices.every((c) => c.source.port !== 'pressed')).toBe(true);
  });
});

describe('graph checks', () => {
  it('lists required inputs without a wire', () => {
    expect(missingInputs(base, catalog)).toEqual(
      expect.arrayContaining([
        { node: 'hard', port: 'in' },
        { node: 'and', port: 'in1' },
        { node: 'and', port: 'in2' },
      ]),
    );
    expect(missingInputs(base, catalog)).not.toContainEqual({ node: 'not', port: 'in' });
  });

  it('finds wires whose ends are gone or no longer fit', () => {
    const model = addNode(
      graph({ key: { type: 'input.control', control: 'fix' }, hard: { type: 'ma.hardkey', hardkey: 'X' } }, {
        'hard.in': 'key.pressed',
        'ghost.in': 'key.held',
      }),
      'x',
      'meta.note',
    );
    expect(brokenWires(model, catalog).sort()).toEqual(['ghost.in', 'hard.in']);
  });
});
