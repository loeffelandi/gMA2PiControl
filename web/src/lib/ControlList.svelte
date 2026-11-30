<script lang="ts">
  import { tick } from 'svelte';

  import { t, tFill } from './locale.svelte';
import AssignmentBadges from './AssignmentBadges.svelte';
  import type { ConfigStore } from './configStore.svelte';
  import type { ControlInfo } from './deviceControls';
  import { selectGesture } from './selectGesture';

  /**
   * The controls of the shown device as rows: what each one does, where that
   * comes from, and whether the shown bank binds it.  A row is selected like a
   * cell of the surface.
   */
  interface Props {
    store: ConfigStore;
    controls: readonly ControlInfo[];
    /** Selected control ids. */
    selection: readonly string[];
    /** Control a learning session currently waits for. */
    activeControl?: string | null;
    /** Control the daemon just detected. */
    detectedControl?: string | null;
    /** Selection is off while a learning session runs. */
    enabled?: boolean;
    onSelect: (control: string, how: { extend: boolean; context: boolean }) => void;
    /** The row's checkbox: add the control to the selection or take it out. */
    onToggle?: (control: string) => void;
    /** The header checkbox: pick exactly these controls (an empty list clears the selection). */
    onPickAll?: (controls: string[]) => void;
  }

  let {
    store,
    controls,
    selection,
    activeControl = null,
    detectedControl = null,
    enabled = true,
    onSelect,
    onToggle,
    onPickAll,
  }: Props = $props();

  const picked = $derived(controls.filter((item) => selection.includes(item.id)).length);
  const allPicked = $derived(controls.length > 0 && picked === controls.length);
  // The row checkboxes are controlled by the selection; a change the page holds back
  // (unsaved panel input) must not leave the box in the state the click gave it.
  function resync(box: HTMLInputElement, expected: () => boolean): void {
    void tick().then(() => {
      box.checked = expected();
    });
  }

  function toggleRow(event: Event & { currentTarget: HTMLInputElement }, id: string): void {
    onToggle?.(id);
    resync(event.currentTarget, () => selection.includes(id));
  }

  function toggleAll(event: Event & { currentTarget: HTMLInputElement }): void {
    // Everything picked: the box empties the selection; otherwise it picks every row,
    // the ones already picked keeping their place in the click order.
    const rest = controls.map((item) => item.id).filter((id) => !selection.includes(id));
    const kept = selection.filter((id) => controls.some((item) => item.id === id));
    onPickAll?.(allPicked ? [] : [...kept, ...rest]);
    resync(event.currentTarget, () => allPicked);
  }
</script>

<table class="controls" data-testid="control-list">
  <thead>
    <tr>
      <th class="pick">
        <label class="box">
          <input
            type="checkbox"
            aria-label={t('Alle Controls mitnehmen')}
            data-testid="pick-all"
            checked={allPicked}
            disabled={!enabled || controls.length === 0}
            {@attach (box) => {
              box.indeterminate = picked > 0 && !allPicked;
            }}
            onchange={toggleAll}
          />
        </label>
      </th>
      <th>Control</th><th>Art</th><th>Belegung</th><th>Herkunft</th>
    </tr>
  </thead>
  <tbody>
    {#each controls as item (item.id)}
      {@const marker = store.markerFor(item)}
      <tr
        class={{
          active: item.id === activeControl || item.id === detectedControl,
          selected: selection.includes(item.id),
        }}
        data-control={item.id}
        {@attach selectGesture(() => ({ control: item.id, enabled, onSelect }))}
      >
        <td class="pick" data-select-ignore>
          <label class="box">
            <input
              type="checkbox"
              aria-label={tFill('{id} mitnehmen', { id: item.id })}
              checked={selection.includes(item.id)}
              disabled={!enabled}
              onchange={(event) => toggleRow(event, item.id)}
            />
          </label>
        </td>
        <td>
          <button type="button">{item.id}</button>
          {#if !item.bound && item.kind !== 'relative-encoder'}
            <span class="muted unbound">{t('in dieser Bank nicht gebunden')}</span>
          {/if}
        </td>
        <td>{item.kind}</td>
        <td>{store.labelFor(item) ?? '–'}</td>
        <td><AssignmentBadges source={marker.source} conflict={marker.conflict} /></td>
      </tr>
    {/each}
  </tbody>
</table>

<style>
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.8rem;
  }

  th,
  td {
    padding: 0.3rem 0.4rem;
    border-bottom: 1px solid var(--border);
    text-align: left;
  }

  .pick {
    width: 1px;
    padding: 0;
  }

  /* The label around the box is the touch target (about 1.9rem square). */
  .box {
    display: grid;
    place-items: center;
    min-width: 1.9rem;
    min-height: 1.9rem;
    cursor: pointer;
  }

  .pick input {
    width: 1.1rem;
    height: 1.1rem;
    margin: 0;
    cursor: inherit;
  }

  .pick input:disabled {
    cursor: default;
  }

  tr[data-control] {
    cursor: pointer;
  }

  tr.selected {
    outline: 2px solid var(--accent-hover);
    outline-offset: -2px;
  }

  tr.active {
    outline: 2px solid #ffd166;
    outline-offset: -2px;
    background: rgba(255, 209, 102, 0.12);
  }

  .unbound {
    margin-left: 0.4rem;
    font-size: 0.7rem;
  }
</style>
