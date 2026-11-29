import type { FieldSpec } from '../api';

/** A control a `control-ref` field may point at. */
export interface ControlOption {
  id: string;
  label: string;
}

/** Props every field component shares; `Field.svelte` passes them on. */
export interface FieldProps {
  spec: FieldSpec;
  /** Concrete path, wildcards replaced. */
  path: string;
  /** DOM id of the input, so the label can point at it. */
  id: string;
  /** Effective value: the draft value, else the stored one, else the default. */
  value: unknown;
  invalid?: boolean;
  disabled?: boolean;
  onchange: (value: unknown) => void;
}
