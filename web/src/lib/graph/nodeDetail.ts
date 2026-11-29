/**
 * The short text that describes a node: its device and key parameters.
 *
 * Shared by the canvas (the line under a node header) and any other view that
 * wants the same wording.  Reads the graph through the editor, so it shows the
 * graph as drawn (including a drag in progress).
 */

import { editableParams, paramValue } from './catalog';
import type { GraphEditor } from './editor.svelte';
import type { DeviceTag } from './devices';

/** `text` cut to `length` characters, the last one replaced by '…' when cut. */
export function clip(text: string, length: number): string {
  return text.length > length ? `${text.slice(0, length - 1)}…` : text;
}

/** Detail line of a node: its device and up to two key parameters. */
export function nodeDetail(
  editor: GraphEditor,
  id: string,
): { tag: DeviceTag | null; text: string; typeLabel: string } {
  const raw = editor.model?.nodes[id];
  const type = raw ? editor.types.get(raw.type) : undefined;
  const tag = editor.deviceOf(id);
  const typeLabel = raw ? (type?.label ?? raw.type) : '';
  if (!raw || !type) return { tag, text: '', typeLabel };
  const values = editableParams(type)
    .filter((spec) => !(tag && spec.path === 'device'))
    .filter((spec) => raw.params[spec.path] !== undefined && raw.params[spec.path] !== null)
    .map((spec) => {
      const value = paramValue(type, raw.params, spec.path);
      return typeof value === 'string' ? value : `${spec.label} ${String(value)}`;
    });
  const parts = tag ? [tag.name, ...values.slice(0, 1)] : values.slice(0, 2);
  return { tag, text: clip(parts.join(' · '), tag ? 29 : 32), typeLabel };
}
