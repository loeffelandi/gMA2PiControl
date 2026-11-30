<script lang="ts">
  import type { DeviceLed } from '../../api';
  import { LEVEL_STEPS, fromPercent, stepOf, toPercent } from '../leds';
  import { t } from '../../locale.svelte';
  import type { FieldProps } from '../types';

  interface Props extends FieldProps {
    /** LEDs of the device; stepped devices get a choice instead of percent. */
    led?: DeviceLed | null;
  }

  let { id, value, invalid = false, disabled = false, onchange, led = null }: Props = $props();

  const level = $derived(typeof value === 'number' ? value : 0);
  const percent = $derived(toPercent(level));
</script>

{#if led?.levels === 'steps'}
  <select
    {id}
    value={stepOf(level)}
    {disabled}
    aria-invalid={invalid}
    onchange={(event) => onchange(Number(event.currentTarget.value))}
  >
    {#each LEVEL_STEPS as step (step.value)}
      <option value={step.value}>{t(step.label)}</option>
    {/each}
  </select>
{:else}
  <span class="level">
    <input
      {id}
      type="range"
      min="0"
      max="100"
      step="1"
      value={percent}
      {disabled}
      aria-invalid={invalid}
      aria-valuetext={`${percent} %`}
      oninput={(event) => onchange(fromPercent(Number(event.currentTarget.value)))}
    />
    <output for={id} data-testid="level-percent">{percent} %</output>
  </span>
{/if}

<style>
  .level {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
  }

  input {
    width: 9rem;
    accent-color: var(--accent);
  }

  output {
    min-width: 3rem;
    font-variant-numeric: tabular-nums;
  }
</style>
