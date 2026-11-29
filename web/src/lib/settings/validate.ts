/** Client-side check of one field value against its catalog entry. */

import type { FieldSpec } from '../api';

export interface ValidateOptions {
  /** Value of the field `min_ref` points at (exclusive lower bound). */
  minRefValue?: number;
  /** Known control names for `control-ref`; `undefined` skips the check. */
  controls?: readonly string[];
}

const isNumber = (value: unknown): value is number =>
  typeof value === 'number' && Number.isFinite(value);

function numberText(value: number): string {
  return String(value).replace('.', ',');
}

function rangeText(spec: FieldSpec): string | null {
  const { min, max } = spec;
  if (min !== undefined && max !== undefined && !spec.min_exclusive) {
    return `muss zwischen ${numberText(min)} und ${numberText(max)} liegen`;
  }
  if (spec.min_exclusive && min !== undefined) return `muss größer als ${numberText(min)} sein`;
  if (min !== undefined) return `muss mindestens ${numberText(min)} sein`;
  if (max !== undefined) return `darf höchstens ${numberText(max)} sein`;
  return null;
}

function checkNumber(spec: FieldSpec, value: unknown, options: ValidateOptions): string | null {
  if (!isNumber(value)) return spec.type === 'integer' ? 'muss eine ganze Zahl sein' : 'muss eine Zahl sein';
  if (spec.type !== 'number' && !Number.isInteger(value)) return 'muss eine ganze Zahl sein';
  if (spec.off_value !== undefined && value === spec.off_value) return null;
  const { min, max } = spec;
  if (spec.min_ref !== undefined && options.minRefValue !== undefined) {
    return value > options.minRefValue ? null : `muss größer als ${numberText(options.minRefValue)} sein`;
  }
  const tooLow = min !== undefined && (spec.min_exclusive ? value <= min : value < min);
  const tooHigh = max !== undefined && value > max;
  if (!tooLow && !tooHigh) return null;
  const range = rangeText(spec);
  const off = spec.off_value !== undefined ? ` (oder ${numberText(spec.off_value)} für aus)` : '';
  return range ? `${range}${off}` : 'außerhalb des erlaubten Bereichs';
}

function checkNoteList(value: unknown): string | null {
  if (!Array.isArray(value)) return 'muss eine Liste von Noten sein';
  const seen = new Set<number>();
  for (const note of value) {
    if (!isNumber(note) || !Number.isInteger(note) || note < 0 || note > 127) {
      return 'Noten müssen ganze Zahlen von 0 bis 127 sein';
    }
    if (seen.has(note)) return `Note ${note} ist doppelt`;
    seen.add(note);
  }
  return null;
}

/** `null` when the value is acceptable, else the message to show at the field. */
export function validateValue(
  spec: FieldSpec,
  value: unknown,
  options: ValidateOptions = {},
): string | null {
  if (value === null || value === undefined) {
    return spec.nullable ? null : 'darf nicht leer sein';
  }
  switch (spec.type) {
    case 'integer':
    case 'number':
    case 'note':
    case 'color-index':
    case 'led-level':
      return checkNumber(spec, value, options);
    case 'device-ref':
      if (typeof value !== 'string') return 'muss ein Gerät sein';
      return value === '' && spec.default !== '' ? 'Gerät wählen' : null;
    case 'boolean':
      return typeof value === 'boolean' ? null : 'muss ein Schalter sein';
    case 'enum':
      return typeof value === 'string' && (spec.enum ?? []).includes(value)
        ? null
        : `muss einer von ${(spec.enum ?? []).join(', ')} sein`;
    case 'control-ref': {
      if (typeof value !== 'string' || value.trim() === '') return 'muss ein Control sein';
      if ((spec.symbols ?? []).includes(value)) return null;
      if (options.controls && !options.controls.includes(value)) {
        return `unbekanntes Control „${value}“`;
      }
      return null;
    }
    case 'note-list':
      return checkNoteList(value);
    case 'page-ref':
      return value === 'current' || (isNumber(value) && Number.isInteger(value) && value >= 1)
        ? null
        : 'muss eine Page-Nummer ab 1 oder „current“ sein';
    case 'number-list': {
      if (!Array.isArray(value) || value.length === 0) return 'muss eine nicht leere Liste von Zahlen sein';
      const bad = value.findIndex((item) => !isNumber(item));
      if (bad >= 0) return `„${String(value[bad])}“ ist keine Zahl`;
      const outside = value.find(
        (item: number) =>
          (spec.min !== undefined && item < spec.min) || (spec.max !== undefined && item > spec.max),
      );
      return outside === undefined ? null : (rangeText(spec) ?? 'außerhalb des erlaubten Bereichs');
    }
    case 'text':
    case 'path':
      return typeof value === 'string' ? null : 'muss ein Text sein';
    default:
      return null; // unknown types are read-only; nothing to validate
  }
}
