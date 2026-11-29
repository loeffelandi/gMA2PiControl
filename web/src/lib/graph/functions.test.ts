import { describe, expect, it } from 'vitest';

import {
  HUB_NEIGHBOURS,
  UNWIRED_ID,
  admittedFunctions,
  functionsOf,
  groupsOf,
  nodesOf,
  pruneFunctionSelection,
  visibleFunctions,
  type FunctionLabels,
  type GraphFunction,
} from './functions';
import type { GraphModel } from './model';

/** A model from `[id, type]` nodes and `[target, source]` wires. */
function graphOf(nodes: Array<[string, string]>, wires: Array<[string, string]> = []): GraphModel {
  return {
    title: '',
    enabled: true,
    nodes: Object.fromEntries(nodes.map(([id, type]) => [id, { type, params: {} }])),
    wires: Object.fromEntries(wires),
  };
}

const BANKS = Array.from({ length: 19 }, (_, index) => index + 1);

/** One bank chain: key -> switch -> default -> edge -> select. */
function bankNodes(n: number): Array<[string, string]> {
  return [
    [`bank_key${n}`, 'input.control'],
    [`bank_switch${n}`, 'route.switch'],
    [`bank_default${n}`, 'mapping.default'],
    [`bank_edge${n}`, 'logic.edge'],
    [`bank_select${n}_1`, 'bank.select'],
  ];
}

function bankWires(n: number): Array<[string, string]> {
  return [
    [`bank_switch${n}.in`, `bank_key${n}.out`],
    [`bank_default${n}.in`, `bank_switch${n}.out`],
    [`bank_edge${n}.in`, `bank_default${n}.out`],
    [`bank_select${n}_1.in`, `bank_edge${n}.out`],
    [`bank_switch${n}.modifier`, 'bank_modifier.out'],
  ];
}

const SCREEN_NODES: Array<[string, string]> = [
  ['toggle_key', 'input.control'],
  ['mode', 'state.toggle'],
  ['modifier_key', 'input.control'],
  ['active', 'logic.and'],
  ['led_mode', 'led.set'],
  ['status_screen_mode', 'status.screen'],
  ['status_screen_modifier_held', 'status.screen'],
  ['status_screen_encoder_active', 'status.screen'],
];

const SCREEN_WIRES: Array<[string, string]> = [
  ['mode.in', 'toggle_key.pressed'],
  ['active.in', 'modifier_key.pressed'],
  ['active.mode', 'mode.out'],
  ['led_mode.in', 'mode.out'],
  ['status_screen_mode.in', 'mode.out'],
  ['status_screen_modifier_held.in', 'active.out'],
  ['status_screen_encoder_active.in', 'active.out'],
];

const NIPPLE_NODES: Array<[string, string]> = [
  ['nipple_key1', 'input.control'],
  ['nipple_key2', 'input.control'],
  ['nipple_or', 'logic.or'],
  ['led_nipple', 'led.set'],
];

const NIPPLE_WIRES: Array<[string, string]> = [
  ['nipple_or.in1', 'nipple_key1.out'],
  ['nipple_or.in2', 'nipple_key2.out'],
  ['led_nipple.in', 'nipple_or.out'],
];

const FINE_NODES: Array<[string, string]> = [
  ['fine_key', 'input.control'],
  ['led_fine', 'led.set'],
];

const FINE_WIRES: Array<[string, string]> = [['led_fine.in', 'fine_key.out']];

/** The standard-like graph: 110 nodes, the bank hub, 22 functions without the hub. */
function standardGraph(): GraphModel {
  const nodes: Array<[string, string]> = [['bank_modifier', 'input.control']];
  const wires: Array<[string, string]> = [];
  for (const n of BANKS) {
    nodes.push(...bankNodes(n));
    wires.push(...bankWires(n));
  }
  nodes.push(...SCREEN_NODES, ...NIPPLE_NODES, ...FINE_NODES);
  wires.push(...SCREEN_WIRES, ...NIPPLE_WIRES, ...FINE_WIRES);
  return graphOf(nodes, wires);
}

const bankLabels: FunctionLabels = {
  typeLabel: (id) => (id.startsWith('bank_select') ? 'Bank wählen' : id),
  detail: (id) => {
    const match = /^bank_select(\d+)_1$/.exec(id);
    return match ? `Bank ${match[1]}` : '';
  },
};

/** Device of each node of the standard graph: banks and hub on cherry, nipple on mx, fine on cherry. */
const standardDevices: Record<string, string> = {
  bank_modifier: 'cherry',
  toggle_key: 'cherry',
  mode: 'mx',
  modifier_key: 'mx',
  active: 'mx',
  led_mode: 'mx',
  status_screen_mode: 'mx',
  status_screen_modifier_held: 'mx',
  status_screen_encoder_active: 'mx',
  nipple_key1: 'mx',
  nipple_key2: 'mx',
  nipple_or: 'mx',
  led_nipple: 'mx',
  fine_key: 'cherry',
  led_fine: 'cherry',
  ...Object.fromEntries(
    BANKS.flatMap((n) => bankNodes(n).map(([id]) => [id, 'cherry'] as const)),
  ),
};
const deviceOf = (id: string): string | null => standardDevices[id] ?? null;

describe('functionsOf', () => {
  it('splits the standard-like graph into 22 functions', () => {
    const functions = functionsOf(standardGraph());
    expect(functions).toHaveLength(22);
    expect(functions.map((fn) => fn.id)).toEqual([
      ...BANKS.map((n) => `bank_key${n}`),
      'toggle_key',
      'nipple_key1',
      'fine_key',
    ]);
    expect(functions.some((fn) => fn.unwired)).toBe(false);
  });

  it('puts the hub into every bank function and nowhere else', () => {
    const functions = functionsOf(standardGraph());
    const bankFunctions = functions.filter((fn) => fn.hubs.includes('bank_modifier'));
    expect(bankFunctions).toHaveLength(19);
    for (const fn of bankFunctions) {
      expect(fn.nodes).toHaveLength(6);
      expect(fn.nodes).toContain('bank_modifier');
      expect(fn.hubs).toEqual(['bank_modifier']);
    }
    for (const fn of functions.filter((other) => !bankFunctions.includes(other))) {
      expect(fn.hubs).toEqual([]);
      expect(fn.nodes).not.toContain('bank_modifier');
    }
  });

  it('gives the screen function its eight nodes', () => {
    const screen = functionsOf(standardGraph()).find((fn) => fn.id === 'toggle_key');
    expect(screen?.nodes).toHaveLength(8);
    expect(screen?.nodes).toEqual(SCREEN_NODES.map(([id]) => id));
    expect(screen?.ends).toEqual(['led_mode', 'status_screen_mode', 'status_screen_modifier_held', 'status_screen_encoder_active']);
  });

  it('puts the single start of a function in front of its name', () => {
    const functions = functionsOf(standardGraph(), {
      ...bankLabels,
      detail: (id) => (id.startsWith('bank_key') ? `Taste ${id.slice(8)}` : bankLabels.detail!(id)),
    });
    expect(functions[2].name).toBe('Taste 3 → Bank wählen · Bank 3');
    // Two starts (the screen function): no start in the name.
    expect(functions.find((fn) => fn.id === 'toggle_key')?.name).not.toContain('→');
  });

  it('names the bank functions by their end and bank number', () => {
    const functions = functionsOf(standardGraph(), bankLabels);
    const names = functions.slice(0, 19).map((fn) => fn.name);
    expect(names).toEqual(BANKS.map((n) => `Bank wählen · Bank ${n}`));
    expect(new Set(names).size).toBe(19);
  });

  it('groups the 19 bank functions under one title and leaves the others alone', () => {
    const functions = functionsOf(standardGraph(), bankLabels);
    const groups = groupsOf(functions);
    expect(groups).toHaveLength(1);
    expect(groups[0].title).toBe('Bank wählen');
    expect(groups[0].ids).toEqual(BANKS.map((n) => `bank_key${n}`));
    expect(functions.slice(19).map((fn) => fn.group)).toEqual([null, null, null]);
  });

  it('appends a counter to clashing names', () => {
    const names = functionsOf(standardGraph(), { typeLabel: () => 'Bank' }).slice(0, 3).map((fn) => fn.name);
    expect(names).toEqual(['Bank', 'Bank #2', 'Bank #3']);
  });

  it('clips long names to 64 characters with a trailing ellipsis', () => {
    const functions = functionsOf(standardGraph(), { detail: () => 'x'.repeat(80) });
    const name = functions[19].name;
    expect(Array.from(name)).toHaveLength(64);
    expect(name.endsWith('…')).toBe(true);
  });

  it('puts a node without any wire into the collector, last', () => {
    const model = standardGraph();
    const withLonely = { ...model, nodes: { ...model.nodes, lonely: { type: 'input.constant', params: {} } } };
    const functions = functionsOf(withLonely);
    expect(functions).toHaveLength(23);
    const collector = functions[functions.length - 1];
    expect(collector).toEqual({
      id: UNWIRED_ID,
      name: 'Nicht verdrahtet',
      group: null,
      nodes: ['lonely'],
      hubs: [],
      ends: [],
      unwired: true,
    });
    expect(functions.filter((fn) => fn.unwired)).toHaveLength(1);
  });

  it('treats a node with 7 neighbours as a normal node that joins them', () => {
    const leaves = Array.from({ length: 7 }, (_, index) => `leaf${index + 1}`);
    const model = graphOf(
      [['hub', 'input.control'], ...leaves.map((id): [string, string] => [id, 'logic.not'])],
      leaves.map((id): [string, string] => [`${id}.in`, 'hub.out']),
    );
    const functions = functionsOf(model);
    expect(functions).toHaveLength(1);
    expect(functions[0].nodes).toEqual(['hub', ...leaves]);
    expect(functions[0].hubs).toEqual([]);
  });

  it('treats a node with 8 neighbours as a hub that joins each of them', () => {
    expect(HUB_NEIGHBOURS).toBe(8);
    const leaves = Array.from({ length: 8 }, (_, index) => `leaf${index + 1}`);
    const model = graphOf(
      [['hub', 'input.control'], ...leaves.map((id): [string, string] => [id, 'logic.not'])],
      leaves.map((id): [string, string] => [`${id}.in`, 'hub.out']),
    );
    const functions = functionsOf(model);
    expect(functions.map((fn) => fn.id)).toEqual(leaves);
    for (const fn of functions) {
      expect(fn.hubs).toEqual(['hub']);
      expect(fn.nodes).toHaveLength(2);
    }
  });

  it('keeps a node wired only to a hub as a function with that hub', () => {
    const leaves = Array.from({ length: 8 }, (_, index) => `leaf${index + 1}`);
    const model = graphOf(
      [['hub', 'input.control'], ...leaves.map((id): [string, string] => [id, 'logic.not'])],
      leaves.map((id): [string, string] => [`${id}.in`, 'hub.out']),
    );
    const leaf = functionsOf(model).find((fn) => fn.id === 'leaf1');
    expect(leaf?.nodes).toEqual(['hub', 'leaf1']);
    expect(leaf?.ends).toEqual(['leaf1']);
  });

  it('uses the first member as the name of a cycle without ends', () => {
    const model = graphOf(
      [['a', 'logic.not'], ['b', 'logic.not'], ['c', 'logic.not']],
      [['a.in', 'c.out'], ['b.in', 'a.out'], ['c.in', 'b.out']],
    );
    const functions = functionsOf(model);
    expect(functions).toHaveLength(1);
    expect(functions[0]).toMatchObject({ id: 'a', name: 'logic.not', ends: [], unwired: false });
  });
});

describe('device filtering', () => {
  const functions = functionsOf(standardGraph());
  const idsOf = (list: readonly { id: string }[]) => list.map((fn) => fn.id);

  it('admits only functions with a member on the selected device', () => {
    const admitted = idsOf(admittedFunctions(functions, deviceOf, ['cherry']));
    expect(admitted).toEqual([...BANKS.map((n) => `bank_key${n}`), 'toggle_key', 'fine_key']);
    expect(admitted).not.toContain('nipple_key1');
  });

  it('keeps a function with members of two devices when only one is selected', () => {
    expect(idsOf(admittedFunctions(functions, deviceOf, ['mx']))).toEqual(['toggle_key', 'nipple_key1']);
    expect(idsOf(admittedFunctions(functions, deviceOf, ['cherry']))).toContain('toggle_key');
  });

  it('admits all functions when no device is selected', () => {
    expect(admittedFunctions(functions, deviceOf, [])).toHaveLength(22);
  });

  it('intersects the selection with the admitted functions in visibleFunctions', () => {
    const visible = visibleFunctions(functions, deviceOf, ['cherry'], ['toggle_key', 'fine_key', 'nipple_key1']);
    expect(idsOf(visible)).toEqual(['toggle_key', 'fine_key']);
  });

  it('shows all admitted functions when the selection is empty', () => {
    expect(visibleFunctions(functions, deviceOf, ['cherry'], [])).toHaveLength(21);
  });

  it('drops a selected function that is no longer admitted after switching devices', () => {
    expect(pruneFunctionSelection(functions, deviceOf, ['mx'], ['nipple_key1', 'toggle_key'])).toEqual([
      'nipple_key1',
      'toggle_key',
    ]);
    expect(pruneFunctionSelection(functions, deviceOf, ['cherry'], ['nipple_key1', 'toggle_key'])).toEqual([
      'toggle_key',
    ]);
    // Nothing selected is left after pruning, so every admitted function shows.
    expect(visibleFunctions(functions, deviceOf, ['cherry'], ['nipple_key1'])).toHaveLength(21);
  });
});

describe('groupsOf', () => {
  const fn = (id: string, group: string | null): GraphFunction => ({
    id, name: id, group, nodes: [id], hubs: [], ends: [id], unwired: false,
  });

  it('returns only the titles shared by at least two functions', () => {
    const groups = groupsOf([fn('a', 'X'), fn('b', null), fn('c', 'Y'), fn('d', 'Y'), fn('e', 'Z')]);
    expect(groups).toEqual([{ title: 'Y', ids: ['c', 'd'] }]);
  });

  it('returns no groups when no function has a title', () => {
    expect(groupsOf(functionsOf(standardGraph()).slice(19))).toEqual([]);
  });
});

describe('nodesOf', () => {
  it('returns the union of the node ids of the given functions', () => {
    const functions = functionsOf(standardGraph());
    const nodes = nodesOf([functions[0], functions[1]]);
    expect(nodes).toBeInstanceOf(Set);
    expect(nodes.size).toBe(11);
    expect(nodes.has('bank_modifier')).toBe(true);
    expect(nodes.has('bank_key1')).toBe(true);
    expect(nodes.has('bank_key2')).toBe(true);
    expect(nodesOf([])).toEqual(new Set());
  });
});
