<script lang="ts">
  import type { FieldProps } from '../types';
  import { typedText } from './typed.svelte';

  let { spec, id, value, invalid = false, disabled = false, onchange }: FieldProps = $props();

  // The text stays what the user typed so a half-typed number is not rewritten;
  // an unparsable text is passed on as a string and flagged by the validation.
  const typing = typedText(() => value);

  const shown = $derived(
    typing.text ?? (value === null || value === undefined ? '' : String(value)),
  );

  function handle(event: Event): void {
    const text = (event.currentTarget as HTMLInputElement).value;
    const parsed = Number(text.replace(',', '.'));
    const next = text.trim() === '' ? (spec.nullable ? null : '') : Number.isFinite(parsed) ? parsed : text;
    typing.typed(text, next);
    onchange(next);
  }
</script>

<span class="number">
  <input
    {id}
    type="number"
    inputmode={spec.type === 'integer' ? 'numeric' : 'decimal'}
    min={spec.min}
    max={spec.max}
    step={spec.step ?? (spec.type === 'integer' ? 1 : 'any')}
    value={shown}
    {disabled}
    aria-invalid={invalid}
    oninput={handle}
    onblur={typing.settle}
  />
  {#if spec.unit}<span class="unit">{spec.unit}</span>{/if}
</span>

<style>
  .number {
    display: inline-flex;
    align-items: baseline;
    gap: 0.4rem;
  }

  input {
    width: 6rem;
  }

  .unit {
    color: var(--text-muted);
    font-size: 0.85rem;
  }
</style>
