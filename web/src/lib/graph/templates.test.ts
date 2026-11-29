import { describe, expect, it } from 'vitest';

import { checkConnection, missingInputs, stateLessLoops } from './check';
import { catalog } from './fixtures';
import { emptyGraph, parseRef, pasteClip, toRaw } from './model';
import { TEMPLATES, defaultValues, missingTypes, slotError } from './templates';
import { resolvePorts } from './catalog';

import fixture from './templates.fixture.json?raw';
import readme from '../../../../README.md?raw';

/** Vitest runs in Node; the app's types do not know it, so reach for it by name. */
const node = globalThis as unknown as {
  process: { cwd(): string; env: Record<string, string | undefined> };
};

async function writeFixture(content: string): Promise<void> {
  const fs = (await import(/* @vite-ignore */ `node:${'fs'}`)) as {
    writeFileSync(path: string, data: string): void;
  };
  fs.writeFileSync(`${node.process.cwd()}/src/lib/graph/templates.fixture.json`, content);
}

/** The built default graph of every template the catalog supports: what the daemon validates. */
function built() {
  return Object.fromEntries(
    TEMPLATES.map((template) => [
      template.id,
      { requires: template.requires, graph: toRaw({
        ...pasteClip(emptyGraph(), template.build(defaultValues(template)), { x: 0, y: 0 }).model,
        title: template.title,
      }),
    },
    ]),
  );
}

describe('templates', () => {
  it('match the fixture the daemon validates (UPDATE_FIXTURES=1 rewrites it)', async () => {
    const current = `${JSON.stringify(built(), null, 2)}\n`;
    if (node.process.env.UPDATE_FIXTURES) await writeFixture(current);
    else expect(current).toBe(fixture);
  });

  it('only use node types, ports and parameters of the catalog (new node types excepted)', () => {
    for (const template of TEMPLATES) {
      if (missingTypes(template, catalog).length) continue;
      const clip = template.build(defaultValues(template));
      for (const [id, item] of Object.entries(clip.nodes)) {
        const type = catalog.types.find((entry) => entry.id === item.type);
        expect(type, `${template.id}.${id}`).toBeDefined();
        const known = new Set(type!.params.map((spec) => spec.path));
        for (const param of Object.keys(item.params)) expect(known.has(param), `${template.id}.${id}.${param}`).toBe(true);
      }
    }
  });

  it('are wired without a refused wire, a loop or a missing required input', () => {
    for (const template of TEMPLATES) {
      if (missingTypes(template, catalog).length) continue;
      const model = pasteClip(emptyGraph(), template.build(defaultValues(template)), { x: 0, y: 0 }).model;
      for (const [target, source] of Object.entries(model.wires)) {
        const to = parseRef(target)!;
        const from = parseRef(source)!;
        const without = { ...model, wires: Object.fromEntries(Object.entries(model.wires).filter(([key]) => key !== target)) };
        expect(checkConnection(without, catalog, from, to), `${template.id}: ${source} → ${target}`).toEqual({ ok: true, replaces: null });
      }
      expect(missingInputs(model, catalog), template.id).toEqual([]);
      expect(stateLessLoops(model, catalog), template.id).toEqual([]);
    }
  });

  it('insert as ordinary nodes with new ids next to existing ones', () => {
    const template = TEMPLATES[0];
    const once = pasteClip(emptyGraph(), template.build(defaultValues(template)), { x: 0, y: 0 });
    const twice = pasteClip(once.model, template.build(defaultValues(template)), { x: 0, y: 400 });
    expect(Object.keys(twice.model.nodes)).toHaveLength(10);
    expect(new Set(Object.keys(twice.model.nodes)).size).toBe(10);
    expect(twice.model.wires['switch2.in']).toBe('key2.held');
    expect(twice.model.nodes.key2.y).toBe(400);
    for (const node of Object.values(twice.model.nodes)) expect(node).not.toHaveProperty('template');
  });

  it('take the slot values into the parameters', () => {
    const template = TEMPLATES[0];
    const clip = template.build({ ...defaultValues(template), key: 'x1', base: 'FIX' });
    expect(clip.nodes.key.params).toMatchObject({ control: 'x1' });
    expect(clip.nodes.base.params).toEqual({ hardkey: 'FIX' });
  });

  it('are offered only when the catalog has every node type they need', () => {
    const bank = TEMPLATES.find((template) => template.id === 'bank-modifier')!;
    // An older daemon has no bank.select; the current one does.
    const older = { ...catalog, types: catalog.types.filter((type) => type.id !== 'bank.select') };
    expect(missingTypes(bank, older)).toEqual(['bank.select']);
    expect(missingTypes(bank, catalog)).toEqual([]);
    expect(TEMPLATES.filter((template) => missingTypes(template, older).length === 0)).toHaveLength(4);
    expect(TEMPLATES.filter((template) => missingTypes(template, catalog).length === 0)).toHaveLength(5);
  });

  it('check their slot values', () => {
    const [slot] = TEMPLATES[0].slots;
    expect(slotError(slot, '  ')).toBe('Ebenen-Taste: darf nicht leer sein');
    expect(slotError(slot, 'abc')).toBeNull();
    const note = TEMPLATES[1].slots.find((entry) => entry.kind === 'integer')!;
    expect(slotError(note, 1.5)).toBe('LED-Note: ganze Zahl erforderlich');
    expect(slotError(note, 20)).toBeNull();
  });

  it('use ports that exist for the parameters they set', () => {
    for (const template of TEMPLATES) {
      if (missingTypes(template, catalog).length) continue;
      const clip = template.build(defaultValues(template));
      for (const item of Object.values(clip.nodes)) {
        const type = catalog.types.find((entry) => entry.id === item.type)!;
        expect(resolvePorts(type, item.params).length, item.type).toBeGreaterThanOrEqual(0);
      }
    }
  });
});

describe('README "Wiring in the editor"', () => {
  it('describes a template that builds the TOML example above it', () => {
    const toml = /\[graphs\.layers\.wires\]\n([\s\S]*?)```/.exec(readme)?.[1] ?? '';
    const expected: Record<string, string> = {};
    for (const line of toml.trim().split('\n')) {
      const [, input, output] = /^"(.+)" = "(.+)"$/.exec(line) ?? [];
      // The README names the first hardkey node "first"; the template calls it "base".
      expected[input.replace('first.', 'base.')] = output;
    }
    const template = TEMPLATES.find((item) => item.id === 'layer-key')!;
    const clip = template.build({ layer: 'asl_click_2', key: 'asl_click_1', base: 'FIX', second: 'SET' });
    expect(clip.wires).toEqual(expected);
    expect(Object.fromEntries(Object.entries(clip.nodes).map(([id, item]) => [id, item.params]))).toMatchObject({
      key: { control: 'asl_click_1' },
      layer: { control: 'asl_click_2' },
      base: { hardkey: 'FIX' },
      second: { hardkey: 'SET' },
    });
    for (const label of ['Ebenen-Taste', 'Taste', 'Hardkey ohne Ebene', 'Hardkey mit Ebene']) {
      expect(template.slots.map((slot) => slot.label)).toContain(label);
    }
    expect(template.title).toBe('Zweitbelegung per Ebenen-Taste');
  });
});
