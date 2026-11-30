/** Client-side check of one field value against its catalog entry. */

import type { FieldSpec } from '../api';
import { t, tFill } from '../locale.svelte';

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
    return tFill('muss zwischen {min} und {max} liegen', {
      min: numberText(min),
      max: numberText(max),
    });
  }
  if (spec.min_exclusive && min !== undefined) {
    return tFill('muss größer als {min} sein', { min: numberText(min) });
  }
  if (min !== undefined) return tFill('muss mindestens {min} sein', { min: numberText(min) });
  if (max !== undefined) return tFill('darf höchstens {max} sein', { max: numberText(max) });
  return null;
}

function checkNumber(spec: FieldSpec, value: unknown, options: ValidateOptions): string | null {
  if (!isNumber(value)) return spec.type === 'integer' ? t('muss eine ganze Zahl sein') : t('muss eine Zahl sein');
  if (spec.type !== 'number' && !Number.isInteger(value)) return t('muss eine ganze Zahl sein');
  if (spec.off_value !== undefined && value === spec.off_value) return null;
  const { min, max } = spec;
  if (spec.min_ref !== undefined && options.minRefValue !== undefined) {
    return value > options.minRefValue
      ? null
      : tFill('muss größer als {min} sein', { min: numberText(options.minRefValue) });
  }
  const tooLow = min !== undefined && (spec.min_exclusive ? value <= min : value < min);
  const tooHigh = max !== undefined && value > max;
  if (!tooLow && !tooHigh) return null;
  const range = rangeText(spec);
  const off =
    spec.off_value !== undefined
      ? tFill(' (oder {off} für aus)', { off: numberText(spec.off_value) })
      : '';
  return range ? `${range}${off}` : t('außerhalb des erlaubten Bereichs');
}

function checkNoteList(value: unknown): string | null {
  if (!Array.isArray(value)) return t('muss eine Liste von Noten sein');
  const seen = new Set<number>();
  for (const note of value) {
    if (!isNumber(note) || !Number.isInteger(note) || note < 0 || note > 127) {
      return t('Noten müssen ganze Zahlen von 0 bis 127 sein');
    }
    if (seen.has(note)) return tFill('Note {note} ist doppelt', { note });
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
    return spec.nullable ? null : t('darf nicht leer sein');
  }
  switch (spec.type) {
    case 'integer':
    case 'number':
    case 'note':
    case 'color-index':
    case 'led-level':
      return checkNumber(spec, value, options);
    case 'device-ref':
      if (typeof value !== 'string') return t('muss ein Gerät sein');
      return value === '' && spec.default !== '' ? t('Gerät wählen') : null;
    case 'boolean':
      return typeof value === 'boolean' ? null : t('muss ein Schalter sein');
    case 'enum':
      return typeof value === 'string' && (spec.enum ?? []).includes(value)
        ? null
        : tFill('muss einer von {values} sein', { values: (spec.enum ?? []).join(', ') });
    case 'control-ref': {
      if (typeof value !== 'string' || value.trim() === '') return t('muss ein Control sein');
      if ((spec.symbols ?? []).includes(value)) return null;
      if (options.controls && !options.controls.includes(value)) {
        return tFill('unbekanntes Control „{name}“', { name: value });
      }
      return null;
    }
    case 'note-list':
      return checkNoteList(value);
    case 'page-ref':
      return value === 'current' || (isNumber(value) && Number.isInteger(value) && value >= 1)
        ? null
        : t('muss eine Page-Nummer ab 1 oder „current“ sein');
    case 'number-list': {
      if (!Array.isArray(value) || value.length === 0) return t('muss eine nicht leere Liste von Zahlen sein');
      const bad = value.findIndex((item) => !isNumber(item));
      if (bad >= 0) return tFill('„{value}“ ist keine Zahl', { value: String(value[bad]) });
      const outside = value.find(
        (item: number) =>
          (spec.min !== undefined && item < spec.min) || (spec.max !== undefined && item > spec.max),
      );
      return outside === undefined ? null : (rangeText(spec) ?? t('außerhalb des erlaubten Bereichs'));
    }
    case 'text':
    case 'path':
      return typeof value === 'string' ? null : t('muss ein Text sein');
    default:
      return null; // unknown types are read-only; nothing to validate
  }
}
