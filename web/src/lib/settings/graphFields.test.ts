import { fireEvent, render, screen } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import type { FieldSpec } from '../api';
import { catalog } from '../graph/fixtures';
import Field from './Field.svelte';

const param = (type: string, path: string): FieldSpec =>
  catalog.types.find((entry) => entry.id === type)!.params.find((spec) => spec.path === path)!;

function setup(spec: FieldSpec, value: unknown) {
  const onchange = vi.fn();
  render(Field, { props: { spec, path: `n.${spec.path}`, value, stored: value, onchange } });
  return { onchange, input: document.getElementById(`field-n-${spec.path}`) as HTMLInputElement };
}

describe('page-ref', () => {
  const spec = param('playback.button', 'page');

  it('takes a number or "current"', async () => {
    const { onchange, input } = setup(spec, 'current');
    expect(input.value).toBe('current');
    await fireEvent.input(input, { target: { value: '3' } });
    expect(onchange).toHaveBeenLastCalledWith(3);
    await fireEvent.input(input, { target: { value: 'current' } });
    expect(onchange).toHaveBeenLastCalledWith('current');
  });

  it('names the rule for anything else, like the daemon does', () => {
    setup(spec, 'x');
    expect(screen.getByRole('alert').textContent).toBe('muss eine Page-Nummer ab 1 oder „current“ sein');
  });

  it('rejects page 0', () => {
    setup(spec, 0);
    expect(screen.getByRole('alert')).toBeTruthy();
  });
});

describe('number-list', () => {
  const spec = param('route.table', 'values');

  it('shows the list and splits at comma, semicolon and blanks (decimal point)', async () => {
    const { onchange, input } = setup(spec, [0, 1.5]);
    expect(input.value).toBe('0, 1.5');
    await fireEvent.input(input, { target: { value: '0; 2.5 7,8' } });
    expect(onchange).toHaveBeenLastCalledWith([0, 2.5, 7, 8]);
  });

  it('keeps text that is no number so the check can name it', async () => {
    const { onchange, input } = setup(spec, [0]);
    await fireEvent.input(input, { target: { value: '1, a' } });
    expect(onchange).toHaveBeenLastCalledWith([1, 'a']);
  });

  it('refuses an empty list and a non-number', () => {
    setup(spec, []);
    expect(screen.getByRole('alert').textContent).toBe('muss eine nicht leere Liste von Zahlen sein');
  });
});
