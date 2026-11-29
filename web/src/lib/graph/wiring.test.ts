import { describe, expect, it } from 'vitest';

import { ApiError } from '../api';
import { baseConfig, loadedStore } from '../testing';
import { catalog } from './fixtures';
import { addNode, connect, copyNodes, moveNodes, pasteClip, removeNodes, setParam } from './model';

const stored = {
  title: 'Ebenen',
  nodes: {
    key: { type: 'input.control', control: 'fix', x: 0, y: 0 },
    hard: { type: 'ma.hardkey', hardkey: 'FIX', x: 300, y: 0 },
  },
  wires: { 'hard.in': 'key.held' },
};

const withGraph = () => loadedStore({ ...baseConfig(), graphs: { layers: stored } });

describe('WiringDrafts in the ConfigStore', () => {
  it('shows the stored graph until it is edited and then the draft', async () => {
    const { store } = await withGraph();
    expect(store.wiring.ids).toEqual(['layers']);
    expect(store.wiring.dirty()).toBe(false);
    store.wiring.edit('layers', (m) => moveNodes(m, { key: { x: 40, y: 20 } }));
    expect(store.wiring.model('layers')!.nodes.key).toMatchObject({ x: 40, y: 20 });
    expect(store.wiring.storedModel('layers')!.nodes.key).toMatchObject({ x: 0, y: 0 });
    expect(store.wiring.dirtyIds).toEqual(['layers']);
  });

  it('saves only the change, with the generation it was read at', async () => {
    const { store, daemon } = await withGraph();
    store.wiring.edit('layers', (m) => setParam(m, catalog, 'hard', 'hardkey', 'GO').model);
    await store.saveWiring();
    expect(daemon.patches()).toEqual([{ graphs: { layers: { nodes: { hard: { hardkey: 'GO' } } } } }]);
    expect(daemon.config().graphs.layers.nodes.hard.hardkey).toBe('GO');
    expect(store.wiring.dirty()).toBe(false);
    expect(store.wiring.canUndo('layers')).toBe(false); // history is gone after a save
  });

  it('writes a new graph whole, then it is a stored graph', async () => {
    const { store, daemon } = await withGraph();
    const id = store.wiring.create('Zweitbelegung');
    expect(id).toBe('zweitbelegung');
    store.wiring.edit(id, (m) => addNode(m, 'key', 'input.control', { x: 0, y: 0 }, { control: 'set' }));
    expect(store.wiring.ids).toEqual(['layers', 'zweitbelegung']);
    await store.saveWiring([id]);
    expect(daemon.patches()[0].graphs.zweitbelegung).toMatchObject({
      title: 'Zweitbelegung',
      nodes: { key: { type: 'input.control', control: 'set', x: 0, y: 0 } },
    });
    expect(store.wiring.isNew(id)).toBe(false);
  });

  it('never takes a reserved or used id', async () => {
    const { store } = await withGraph();
    expect(store.wiring.create('Standard')).toBe('standard2');
    expect(store.wiring.create('Ebenen')).toBe('ebenen');
    expect(store.wiring.create('layers')).toBe('layers2');
  });

  it('deletes a stored graph with null and drops a new one without a write', async () => {
    const { store, daemon } = await withGraph();
    const fresh = store.wiring.create('Neu');
    store.wiring.remove(fresh);
    expect(store.wiring.ids).toEqual(['layers']);
    expect(store.wiring.dirty()).toBe(false);
    store.wiring.remove('layers');
    expect(store.wiring.ids).toEqual([]);
    await store.saveWiring();
    expect(daemon.patches()).toEqual([{ graphs: { layers: null } }]);
    expect(daemon.config().graphs).toEqual({});
  });

  it('undoes and redoes, including a deletion, and is clean again at the stored state', async () => {
    const { store } = await withGraph();
    store.wiring.edit('layers', (m) => removeNodes(m, ['hard']));
    expect(Object.keys(store.wiring.model('layers')!.nodes)).toEqual(['key']);
    expect(store.wiring.canUndo('layers')).toBe(true);
    store.wiring.undo('layers');
    expect(store.wiring.model('layers')!.wires).toEqual({ 'hard.in': 'key.held' });
    expect(store.wiring.dirty('layers')).toBe(false);
    expect(store.wiring.canRedo('layers')).toBe(true);
    store.wiring.redo('layers');
    expect(Object.keys(store.wiring.model('layers')!.nodes)).toEqual(['key']);
    store.wiring.remove('layers');
    store.wiring.undo('layers');
    expect(store.wiring.ids).toEqual(['layers']);
  });

  it('forgets the redo steps once something new is changed', async () => {
    const { store } = await withGraph();
    store.wiring.edit('layers', (m) => removeNodes(m, ['hard']));
    store.wiring.undo('layers');
    store.wiring.edit('layers', (m) => moveNodes(m, { key: { x: 1, y: 1 } }));
    expect(store.wiring.canRedo('layers')).toBe(false);
  });

  it('copies nodes inside a draft and pastes them with their wire', async () => {
    const { store } = await withGraph();
    const clip = copyNodes(store.wiring.model('layers')!, ['key', 'hard']);
    store.wiring.edit('layers', (m) => pasteClip(m, clip, { x: 0, y: 100 }).model);
    const model = store.wiring.model('layers')!;
    expect(Object.keys(model.nodes)).toEqual(['key', 'hard', 'key2', 'hard2']);
    expect(model.wires['hard2.in']).toBe('key2.held');
  });

  it('keeps the draft across a conflict, sends the diff on the new generation', async () => {
    const { store, daemon } = await withGraph();
    store.wiring.edit('layers', (m) => connect(m, { node: 'key', port: 'pressed' }, { node: 'hard', port: 'in' }));
    daemon.externalWrite({ graphs: { layers: { title: 'Anders' } } });
    await expect(store.saveWiring()).rejects.toMatchObject({ stale: true });
    expect(store.conflict).toBe(true);
    expect(store.wiring.dirty('layers')).toBe(true);
    await store.resolveConflict('reload');
    expect(store.wiring.model('layers')!.wires['hard.in']).toBe('key.pressed');
    await store.saveWiring();
    expect(daemon.config().graphs.layers).toMatchObject({ title: 'Anders', wires: { 'hard.in': 'key.pressed' } });
  });

  it('drops drafts when the user discards after a conflict', async () => {
    const { store, daemon } = await withGraph();
    store.wiring.edit('layers', (m) => removeNodes(m, ['hard']));
    daemon.externalWrite({ graphs: { layers: { title: 'Anders' } } });
    await expect(store.saveWiring()).rejects.toBeDefined();
    await store.resolveConflict('discard');
    expect(store.wiring.dirty()).toBe(false);
    expect(store.wiring.model('layers')!.title).toBe('Anders');
  });

  it('forgets a draft that an external write made identical to the stored graph', async () => {
    const { store, daemon } = await withGraph();
    store.wiring.edit('layers', (m) => setParam(m, catalog, 'hard', 'hardkey', 'GO').model);
    daemon.externalWrite({ graphs: { layers: { nodes: { hard: { hardkey: 'GO' } } } } });
    await store.reload();
    expect(store.wiring.dirty()).toBe(false);
  });

  it('tells where the daemon found the problem and keeps the draft', async () => {
    const { store, daemon } = await withGraph();
    store.wiring.edit('layers', (m) => setParam(m, catalog, 'key', 'control', 'nope').model);
    (daemon.api.updateConfig as unknown as { mockRejectedValueOnce: (e: unknown) => void }).mockRejectedValueOnce(
      new ApiError(422, 'invalid_config', 'unbekanntes Bedienelement', 'graphs.layers.nodes.key.control'),
    );
    await expect(store.saveWiring()).rejects.toMatchObject({ field: 'graphs.layers.nodes.key.control' });
    expect(store.wiringError).toEqual({
      kind: 'param',
      graph: 'layers',
      node: 'key',
      param: 'control',
      message: 'unbekanntes Bedienelement',
    });
    expect(store.wiring.dirty('layers')).toBe(true);
  });

  it('loads the node catalog once', async () => {
    const { store, daemon } = await withGraph();
    await store.loadGraphCatalog();
    await store.loadGraphCatalog();
    expect(store.graphCatalog?.types.length).toBeGreaterThan(20);
    expect(daemon.api.graphNodes).toHaveBeenCalledTimes(1);
  });

  it('carries a draft over a graph another client changed, keeping both changes', async () => {
    const { store, daemon } = await withGraph();
    store.wiring.edit('layers', (m) => moveNodes(m, { key: { x: 40, y: 20 } }));
    daemon.externalWrite({
      graphs: { layers: { title: 'Anders', nodes: { hard: { hardkey: 'GO' }, extra: { type: 'meta.note', text: 'x' } } } },
    });
    await store.reload();
    const model = store.wiring.model('layers')!;
    expect(model.title).toBe('Anders');
    expect(model.nodes.hard.params).toEqual({ hardkey: 'GO' });
    expect(model.nodes.extra).toBeDefined();
    expect(model.nodes.key).toMatchObject({ x: 40, y: 20 });
    expect(store.wiring.canUndo('layers')).toBe(false);
    await store.saveWiring();
    expect(daemon.patches().at(-1)).toEqual({
      graphs: { layers: { nodes: { key: { x: 40, y: 20 } } } },
    });
  });

  it('keeps a draft whole when its graph was deleted elsewhere', async () => {
    const { store, daemon } = await withGraph();
    store.wiring.edit('layers', (m) => moveNodes(m, { key: { x: 40, y: 20 } }));
    daemon.externalWrite({ graphs: { layers: null } });
    await store.reload();
    expect(Object.keys(store.wiring.model('layers')!.nodes)).toEqual(['key', 'hard']);
    await store.saveWiring();
    expect(daemon.config().graphs.layers.nodes.key).toMatchObject({ x: 40, y: 20 });
  });
});
