import { describe, expect, it } from 'vitest';

import { midicraft } from '../testing';
import { catalog } from './fixtures';
import { GraphEditor } from './editor.svelte';
import { deviceContext } from './devices';
import { fromRaw, type GraphModel } from './model';
import { nodeDetail } from './nodeDetail';

function editorFor(model: GraphModel): GraphEditor {
  return new GraphEditor({
    graphId: () => 'g',
    model: () => model,
    catalog: () => catalog,
    edit: null,
    devices: () => deviceContext([midicraft]),
  });
}

describe('nodeDetail', () => {
  it('names the device and the control of an input.control node', () => {
    const editor = editorFor(
      fromRaw({ nodes: { key: { type: 'input.control', control: 'mc_click_1', x: 0, y: 0 } }, wires: {} }),
    );
    const detail = nodeDetail(editor, 'key');
    expect(detail.tag?.name).toBe('midicraft');
    expect(detail.text).toContain('midicraft');
    expect(detail.text).toContain('mc_click_1');
  });

  it('has no device tag for a node without a device, text only when it has parameters', () => {
    const editor = editorFor(
      fromRaw({
        nodes: {
          delay: { type: 'state.delay', on_ms: 5, x: 0, y: 0 },
          not: { type: 'logic.not', x: 0, y: 160 },
        },
        wires: {},
      }),
    );
    const delay = nodeDetail(editor, 'delay');
    expect(delay.tag).toBeNull();
    expect(delay.text).not.toBe('');

    const not = nodeDetail(editor, 'not');
    expect(not.tag).toBeNull();
    expect(not.text).toBe('');
  });

  it('gives the catalog label of the node type', () => {
    const editor = editorFor(
      fromRaw({ nodes: { key: { type: 'input.control', control: 'mc_click_1', x: 0, y: 0 } }, wires: {} }),
    );
    const label = catalog.types.find((type) => type.id === 'input.control')?.label;
    expect(label).toBeTruthy();
    expect(nodeDetail(editor, 'key').typeLabel).toBe(label);
  });

  it('returns no tag, empty text and empty type label for an unknown id', () => {
    const editor = editorFor(fromRaw({ nodes: {}, wires: {} }));
    expect(nodeDetail(editor, 'missing')).toEqual({ tag: null, text: '', typeLabel: '' });
  });

  it('clips long text with a trailing ellipsis, to 29 characters with a device and 32 without', () => {
    const editor = editorFor(
      fromRaw({
        nodes: {
          withDevice: { type: 'input.control', device: 'midicraft', control: 'c'.repeat(60), x: 0, y: 0 },
          plain: { type: 'input.control', control: 'p'.repeat(60), x: 0, y: 160 },
        },
        wires: {},
      }),
    );

    const withDevice = nodeDetail(editor, 'withDevice');
    expect(withDevice.tag?.name).toBe('midicraft');
    expect(withDevice.text).toHaveLength(29);
    expect(withDevice.text.endsWith('…')).toBe(true);

    const plain = nodeDetail(editor, 'plain');
    expect(plain.tag).toBeNull();
    expect(plain.text).toHaveLength(32);
    expect(plain.text.endsWith('…')).toBe(true);
  });
});
