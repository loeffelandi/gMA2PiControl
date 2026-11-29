<script lang="ts">
  import type { FieldProps } from '../types';
  import { typedText } from './typed.svelte';

  interface Props extends FieldProps {
    /** Notes of the profile; shown as a hint what can be listed. */
    available?: readonly number[];
    /** Notes of the list that another LED function already owns. */
    conflicts?: readonly string[];
  }

  let {
    spec,
    id,
    value,
    invalid = false,
    disabled = false,
    onchange,
    available = [],
    conflicts = [],
  }: Props = $props();

  const typing = typedText(() => value);

  const listed = $derived(Array.isArray(value) ? (value as number[]) : []);
  const shown = $derived(typing.text ?? listed.join(', '));

  function handle(event: Event): void {
    const text = (event.currentTarget as HTMLInputElement).value;
    const parts = text.split(/[\s,;]+/).filter((part) => part !== '');
    const numbers = parts.map(Number);
    const next =
      text.trim() === ''
        ? spec.nullable
          ? null
          : []
        : numbers.every((entry) => Number.isInteger(entry))
          ? numbers
          : text;
    typing.typed(text, next);
    onchange(next);
  }
</script>

<span class="notes">
  <input
    {id}
    type="text"
    inputmode="numeric"
    value={shown}
    placeholder={spec.nullable ? 'alle Tastennoten' : '9, 10, 11'}
    {disabled}
    autocomplete="off"
    aria-invalid={invalid || conflicts.length > 0}
    onblur={typing.settle}
    oninput={handle}
  />
  {#if available.length > 0}
    <span class="available">Profilnoten: {available.join(', ')}</span>
  {/if}
  {#each conflicts as text (text)}
    <span class="conflict" role="status" data-testid="note-conflict">{text}</span>
  {/each}
</span>

<style>
  .notes {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
  }

  input {
    width: 100%;
    max-width: 28rem;
  }

  .available {
    color: var(--text-muted);
    font-size: 0.85rem;
  }

  .conflict {
    color: var(--warning);
    font-size: 0.85rem;
  }
</style>
