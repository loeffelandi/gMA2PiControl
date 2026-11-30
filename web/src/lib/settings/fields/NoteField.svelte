<script lang="ts">
  import { t, tFill } from '../../locale.svelte';
  import type { LedKey } from '../leds';
  import type { FieldProps } from '../types';
  import { typedText } from './typed.svelte';

  interface Props extends FieldProps {
    /** Text naming who else uses this note (one note, one function). */
    conflict?: string | null;
    /** Keys with an LED on the addressed device; with them the field picks a key. */
    keys?: readonly LedKey[] | null;
  }

  let {
    spec,
    id,
    value,
    invalid = false,
    disabled = false,
    onchange,
    conflict = null,
    keys = null,
  }: Props = $props();

  const typing = typedText(() => value);
  const shown = $derived(typing.text ?? (typeof value === 'number' ? String(value) : ''));
  const loose = $derived(
    keys !== null && typeof value === 'number' && !keys.some((key) => key.note === value),
  );

  function handle(event: Event): void {
    const text = (event.currentTarget as HTMLInputElement).value;
    const parsed = Number(text);
    const next = text.trim() === '' ? (spec.nullable ? null : '') : Number.isFinite(parsed) ? parsed : text;
    typing.typed(text, next);
    onchange(next);
  }

  function keyText(key: LedKey): string {
    return key.label ? `${key.label} · ${key.control}` : key.control;
  }
</script>

<span class="note">
  {#if keys}
    <select
      {id}
      value={typeof value === 'number' ? value : ''}
      {disabled}
      aria-invalid={invalid || conflict !== null}
      onchange={(event) => onchange(Number(event.currentTarget.value))}
    >
      {#if typeof value !== 'number'}<option value="" disabled>{t('Taste wählen…')}</option>{/if}
      {#each keys as key (key.note)}
        <option value={key.note} title={tFill('Note {note}', { note: key.note })}>{keyText(key)}</option>
      {/each}
      {#if loose}<option value={value as number}>{tFill('Note {note}', { note: value as number })}</option>{/if}
    </select>
  {:else}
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
    <span class="label">{t('MIDI-Note')}</span>
  {/if}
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
