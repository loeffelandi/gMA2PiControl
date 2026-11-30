<script lang="ts">
  import type { ControlInfo } from './deviceControls';
  import { t, tFill } from './locale.svelte';

  /**
   * The selection of the devices tab at a glance: how many controls are picked,
   * in which click order (the order a stepped assignment follows), and a button
   * to start over.  Sits between the surface or list and the panel.
   */
  interface Props {
    /** Selected controls in click order; the bar is only shown for a non-empty selection. */
    controls: readonly ControlInfo[];
    /** Off while a learning session owns the controls. */
    enabled?: boolean;
    /** Take one control out of the selection. */
    onRemove: (control: string) => void;
    /** Empty the selection. */
    onClear: () => void;
  }

  let { controls, enabled = true, onRemove, onClear }: Props = $props();
</script>

<div class="bar" data-testid="selection-bar">
  <strong class="count" data-testid="selection-count">{tFill('{count} ausgewählt', { count: controls.length })}</strong>
  {#if controls.length > 1}
    <div class="chips" data-testid="selection-order">
      {#each controls as control, index (control.id)}
        <button type="button" disabled={!enabled} onclick={() => onRemove(control.id)}>
          {index + 1}. {control.id} ×
        </button>
      {/each}
    </div>
  {/if}
  <button type="button" class="clear" disabled={!enabled} onclick={onClear}>{t('Auswahl leeren')}</button>
</div>

<style>
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    margin-top: 0.75rem;
    padding: 0.4rem 0.6rem;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    font-size: 0.8rem;
  }

  .count {
    font-weight: 500;
  }

  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.25rem;
  }

  .clear {
    margin-left: auto;
  }
</style>
