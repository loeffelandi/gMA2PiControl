<script lang="ts">
  import type { FieldProps } from '../types';
  import { typedText } from './typed.svelte';

  interface Props extends FieldProps {
    /** Text naming who else uses this note (one note, one function). */
    conflict?: string | null;
  }

  let { spec, id, value, invalid = false, disabled = false, onchange, conflict = null }: Props =
    $props();

  const typing = typedText(() => value);
  const shown = $derived(typing.text ?? (typeof value === 'number' ? String(value) : ''));

  function handle(event: Event): void {
    const text = (event.currentTarget as HTMLInputElement).value;
    const parsed = Number(text);
    const next = text.trim() === '' ? (spec.nullable ? null : '') : Number.isFinite(parsed) ? parsed : text;
    typing.typed(text, next);
    onchange(next);
  }
</script>

<span class="note">
  <input
    {id}
    type="number"
    inputmode="numeric"
    min={spec.min}
    max={spec.max}
    step="1"
    value={shown}
    {disabled}
    aria-invalid={invalid || conflict !== null}
    onblur={typing.settle}
    oninput={handle}
  />
  <span class="label">MIDI-Note</span>
  {#if conflict}<span class="conflict" role="status" data-testid="note-conflict">{conflict}</span>{/if}
</span>

<style>
  .note {
    display: inline-flex;
    align-items: baseline;
    gap: 0.5rem;
    flex-wrap: wrap;
  }

  input {
    width: 4.5rem;
  }

  .label {
    color: var(--text-muted);
    font-size: 0.85rem;
  }

  .conflict {
    color: var(--warning);
    font-size: 0.85rem;
  }
</style>
