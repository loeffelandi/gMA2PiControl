/** Patch for `[mapping.bank_select]`: keys that switch the software bank of a device. */

import { AssignmentError, type Patch } from './assignment';
import { t, tFill } from './locale.svelte';

export interface BankSelectRow {
  control: string;
  device: string;
  bank: number;
}

export interface BankSelectInput {
  /** Control that has to be held; empty = the keys switch without a modifier. */
  modifier: string;
  assign: BankSelectRow[];
}

/** The rows are an array and therefore sent in full. */
export function buildBankSelectPatch(input: BankSelectInput): Patch {
  const seen = new Set<string>();
  const assign = input.assign.map((row, index) => {
    const control = row.control.trim();
    const where = `mapping.bank_select.assign[${index}]`;
    if (!control) throw new AssignmentError(`${where}.control`, t('Control fehlt'));
    if (!row.device) throw new AssignmentError(`${where}.device`, t('Gerät fehlt'));
    if (!Number.isInteger(row.bank) || row.bank < 1) {
      throw new AssignmentError(`${where}.bank`, t('Bank muss eine ganze Zahl ab 1 sein'));
    }
    const key = `${control}\u0000${row.device}`;
    if (seen.has(key)) {
      throw new AssignmentError(
        where,
        tFill('{control} steht für {device} doppelt in der Liste', {
          control,
          device: row.device,
        }),
      );
    }
    seen.add(key);
    return { control, device: row.device, bank: row.bank };
  });
  return { mapping: { bank_select: { modifier: input.modifier.trim(), assign } } };
}
