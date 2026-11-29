<script lang="ts">
  import { previewColor, previewText } from '../colors';
  import type { FieldProps } from '../types';
  import { typedText } from './typed.svelte';

  interface Props extends FieldProps {
    /** Colour name → index, from the catalog, for the preview text. */
    colorNames?: Record<string, number>;
  }

  let {
    spec,
    id,
    value,
    invalid = false,
    disabled = false,
    onchange,
    colorNames = {},
  }: Props = $props();

  const typing = typedText(() => value);

  const shown = $derived(typing.text ?? (typeof value === 'number' ? String(value) : ''));
  const preview = $derived(
    typeof value === 'number' && Number.isInteger(value) && value >= 0 && value <= 127
      ? previewColor(value, colorNames)
      : null,
  );

  function handle(event: Event): void {
    const text = (event.currentTarget as HTMLInputElement).value;
    const parsed = Number(text);
    const next = text.trim() === '' ? (spec.nullable ? null : '') : Number.isFinite(parsed) ? parsed : text;
    typing.typed(text, next);
    onchange(next);
  }

  function pickName(event: Event): void {
    const name = (event.currentTarget as HTMLSelectElement).value;
    if (name in colorNames) {
      typing.settle();
      onchange(colorNames[name]);
    }
  }
</script>

<span class="color">
  <input
    {id}
    type="number"
    inputmode="numeric"
    min={spec.min}
    max={spec.max}
    step="1"
    value={shown}
    {disabled}
    aria-invalid={invalid}
    oninput={handle}
    onblur={typing.settle}
  />
  {#if Object.keys(colorNames).length > 0}
    <select aria-label="Benannte Farbe" {disabled} onchange={pickName}>
      <option value="">Farbname…</option>
      {#each Object.keys(colorNames) as name (name)}
        <option value={name}>{name}</option>
      {/each}
    </select>
  {/if}
  {#if preview}
    <span class="swatch" style:background={preview.css} data-testid="color-swatch" aria-hidden="true"></span>
    <span class="preview" data-testid="color-preview">{previewText(preview)}</span>
  {/if}
</span>

<style>
  .color {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    flex-wrap: wrap;
  }

  input[type='number'] {
    width: 5rem;
  }

  .swatch {
    width: 1.1rem;
    height: 1.1rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
  }

  .preview {
    color: var(--text-muted);
    font-size: 0.8rem;
  }
</style>
