<script lang="ts">
  import type { DeviceLed } from '../../api';
  import { previewColor, previewText, swatchColor } from '../colors';
  import { colorLabel, colorNameOf } from '../leds';
  import { t } from '../../locale.svelte';
  import type { FieldProps } from '../types';
  import { typedText } from './typed.svelte';

  interface Props extends FieldProps {
    /** Colour name → index, from the catalog, for the preview text. */
    colorNames?: Record<string, number>;
    /** LEDs of the device the field addresses; with it the field is a colour picker. */
    led?: DeviceLed | null;
  }

  let {
    spec,
    id,
    value,
    invalid = false,
    disabled = false,
    onchange,
    colorNames = {},
    led = null,
  }: Props = $props();

  const typing = typedText(() => value);

  const shown = $derived(typing.text ?? (typeof value === 'number' ? String(value) : ''));
  const currentName = $derived(
    typeof value === 'number'
      ? (Object.entries(colorNames).find(([, index]) => index === value)?.[0] ?? '')
      : '',
  );
  const preview = $derived(
    typeof value === 'number' && Number.isInteger(value) && value >= 0 && value <= 127
      ? previewColor(value, colorNames)
      : null,
  );

  const chosen = $derived(led?.palette.find((entry) => entry.index === value) ?? null);
  const custom = $derived(led !== null && chosen === null && typeof value === 'number');
  // Only the ASL takes any index; other protocols know just their palette.
  const anyIndex = $derived(led?.protocol === 'asl-mk2');
  const all = Array.from({ length: 128 }, (_, index) => index);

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

{#if led}
  <span class="picker" {id} role="group" aria-label={spec.label}>
    <span class="swatches">
      {#each led.palette as entry (entry.name)}
        <button
          type="button"
          class="swatch"
          style:background={entry.css}
          aria-label={colorLabel(entry.name)}
          aria-pressed={entry.index === value}
          title={`${colorLabel(entry.name)} · Index ${entry.index}`}
          {disabled}
          onclick={() => onchange(entry.index)}
        ></button>
      {/each}
      {#if custom}
        <span
          class="swatch own"
          style:background={swatchColor(value as number)}
          title={`${anyIndex ? colorNameOf(value as number, led.palette) : t('Eigene Farbe')} · Index ${value}`}
          aria-hidden="true"
        ></span>
      {/if}
    </span>
    <span class="name" data-testid="color-name">
      {chosen
        ? colorLabel(chosen.name)
        : custom
          ? anyIndex
            ? colorNameOf(value as number, led.palette)
            : t('eigene Farbe')
          : t('keine Farbe')}
    </span>
    {#if anyIndex && !disabled}
      <details class="more">
        <summary>Weitere Farben</summary>
        <span class="grid">
          {#each all as index (index)}
            <button
              type="button"
              class="swatch small"
              style:background={swatchColor(index)}
              aria-label={`Farbe ${index}`}
              aria-pressed={index === value}
              title={`Index ${index}`}
              onclick={() => onchange(index)}
            ></button>
          {/each}
        </span>
      </details>
    {/if}
  </span>
{:else}
  <span class="color">
    {#if preview}
      <span
        class="swatch"
        style:background={preview.css}
        title={previewText(preview)}
        data-testid="color-swatch"
        aria-hidden="true"
      ></span>
    {/if}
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
      <select aria-label="Benannte Farbe" {disabled} value={currentName} onchange={pickName}>
        <option value="">Farbname…</option>
        {#each Object.keys(colorNames) as name (name)}
          <option value={name}>{name}</option>
        {/each}
      </select>
    {/if}
    {#if preview}
      <span class="preview" data-testid="color-preview">{previewText(preview)}</span>
    {/if}
  </span>
{/if}

<style>
  .color {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    flex-wrap: wrap;
  }

  input[type='number'] {
    width: 4.5rem;
  }

  select {
    max-width: 8rem;
  }

  .swatch {
    width: 1.6rem;
    height: 1.6rem;
    padding: 0;
    flex: none;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
  }

  /* Same text as the swatch tooltip, kept for screen readers only. */
  .preview {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }

  .picker {
    display: grid;
    gap: 0.35rem;
  }

  .swatches {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
  }

  button.swatch {
    cursor: pointer;
  }

  button.swatch:disabled {
    cursor: default;
    opacity: 0.6;
  }

  .swatch[aria-pressed='true'],
  .own {
    outline: 2px solid var(--text);
    outline-offset: 2px;
  }

  .name {
    font-size: 0.85rem;
    color: var(--text-muted);
  }

  .more summary {
    cursor: pointer;
    font-size: 0.8rem;
    color: var(--text-muted);
  }

  .grid {
    display: grid;
    grid-template-columns: repeat(16, 1rem);
    gap: 0.2rem;
    margin-top: 0.4rem;
  }

  .small {
    width: 1rem;
    height: 1rem;
    border-radius: 3px;
  }
</style>
