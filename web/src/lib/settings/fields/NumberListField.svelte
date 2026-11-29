<script lang="ts">
  import type { FieldProps } from '../types';
  import { typedText } from './typed.svelte';

  let { id, value, invalid = false, disabled = false, onchange }: FieldProps = $props();

  const typing = typedText(() => value);
  const shown = $derived(
    typing.text ?? (Array.isArray(value) ? value.map((item) => String(item)).join(', ') : ''),
  );

  /** Comma, semicolon or blank separate; the decimal mark is a point. Non-numbers stay text so the check names them. */
  function parse(text: string): unknown[] {
    return text
      .split(/[;,\s]+/)
      .filter((part) => part !== '')
      .map((part) => {
        const parsed = Number(part);
        return Number.isFinite(parsed) ? parsed : part;
      });
  }

  function handle(event: Event): void {
    const text = (event.currentTarget as HTMLInputElement).value;
    const next = parse(text);
    typing.typed(text, next);
    onchange(next);
  }
</script>

<input
  {id}
  type="text"
  value={shown}
  placeholder="Zahlen, z. B. 0, 0.5, 1"
  {disabled}
  autocomplete="off"
  spellcheck="false"
  aria-invalid={invalid}
  oninput={handle}
  onblur={typing.settle}
/>

<style>
  input {
    width: 16rem;
    max-width: 100%;
  }
</style>
