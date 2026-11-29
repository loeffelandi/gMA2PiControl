<script lang="ts">
  import type { FieldProps } from '../types';
  import { typedText } from './typed.svelte';

  let { id, value, invalid = false, disabled = false, onchange }: FieldProps = $props();

  const typing = typedText(() => value);
  const shown = $derived(typing.text ?? (value === null || value === undefined ? '' : String(value)));

  function handle(event: Event): void {
    const text = (event.currentTarget as HTMLInputElement).value;
    const trimmed = text.trim();
    const next = /^\d+$/.test(trimmed) ? Number(trimmed) : trimmed;
    typing.typed(text, next);
    onchange(next);
  }
</script>

<input
  {id}
  type="text"
  inputmode="text"
  value={shown}
  placeholder="Nummer oder current"
  {disabled}
  autocomplete="off"
  spellcheck="false"
  aria-invalid={invalid}
  oninput={handle}
  onblur={typing.settle}
/>

<style>
  input {
    width: 10rem;
  }
</style>
