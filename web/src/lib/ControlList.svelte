<script lang="ts">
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
  }

  let {
    store,
    controls,
    selection,
    activeControl = null,
    detectedControl = null,
    enabled = true,
    onSelect,
  }: Props = $props();
</script>

<table class="controls" data-testid="control-list">
  <thead>
    <tr>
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
        <td>
          <button type="button">{item.id}</button>
          {#if !item.bound && item.kind !== 'relative-encoder'}
            <span class="muted unbound">in dieser Bank nicht gebunden</span>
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
