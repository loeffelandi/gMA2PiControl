<script lang="ts">
  import { onMount } from 'svelte';

  import type { ConfigStore } from './configStore.svelte';

  let { store }: { store: ConfigStore } = $props();

  let pendingId = $state<string | null>(null);
  let pendingTitle = $derived(
    pendingId ? (store.scenarios.find((entry) => entry.id === pendingId)?.title ?? pendingId) : '',
  );

  onMount(() => {
    void store.refreshScenarios();
  });

  function revertSelect(select: HTMLSelectElement): void {
    select.value = store.activeScenarioId ?? '';
  }

  function requestSwitch(id: string, select: HTMLSelectElement): void {
    if (!id || id === store.activeScenarioId || store.switching) {
      revertSelect(select);
      return;
    }
    revertSelect(select);
    if (store.hasUnsavedDrafts) {
      pendingId = id;
      return;
    }
    void runSwitch(id);
  }

  async function runSwitch(id: string): Promise<void> {
    const ok = await store.activateScenario(id);
    if (ok) pendingId = null;
  }

  function confirmSwitch(): void {
    const id = pendingId;
    if (!id) return;
    pendingId = null;
    void runSwitch(id);
  }
</script>

{#if store.showScenarioSwitcher}
  <div class="switcher" data-testid="scenario-switcher">
    <label for="scenario-active">Szenario</label>
    <select
      id="scenario-active"
      data-testid="scenario-select"
      value={store.activeScenarioId ?? ''}
      disabled={store.switching}
      onchange={(event) =>
        requestSwitch((event.currentTarget as HTMLSelectElement).value, event.currentTarget as HTMLSelectElement)}
    >
      {#each store.scenarios as entry (entry.id)}
        <option value={entry.id}>{entry.title}</option>
      {/each}
    </select>
    {#if store.switching}
      <span class="status" role="status">Wechsel läuft…</span>
    {/if}
  </div>
{/if}

{#if pendingId}
  <div class="banner warn" role="alertdialog" aria-label="Ungespeicherte Änderungen" data-testid="scenario-confirm">
    <p>
      Es gibt ungespeicherte Änderungen. Zu „{pendingTitle}“ wechseln und sie verwerfen?
    </p>
    <button type="button" class="danger" onclick={confirmSwitch}>Verwerfen und wechseln</button>
    <button type="button" onclick={() => (pendingId = null)}>Weiter bearbeiten</button>
  </div>
{/if}

<style>
  .switcher {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.35rem 0.55rem;
    min-width: 0;
    max-width: 100%;
  }

  label {
    font-size: 0.72rem;
    letter-spacing: var(--tracking-label);
    text-transform: uppercase;
    color: var(--text-muted);
  }

  select {
    font: inherit;
    color: inherit;
    background: var(--surface-inset);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    padding: 0.3rem 0.5rem;
    min-width: 0;
    max-width: 16rem;
  }

  .status {
    font-size: 0.85rem;
    color: var(--text-muted);
  }

  .banner {
    position: fixed;
    z-index: 20;
    left: 0.75rem;
    right: 0.75rem;
    top: 4.25rem;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.6rem;
    margin: 0;
    padding: 0.65rem 0.85rem;
    background: var(--danger-bg);
    border: 1px solid var(--danger);
    border-radius: var(--radius);
    color: var(--danger);
  }

  .banner p {
    margin: 0;
    flex: 1 1 12rem;
    overflow-wrap: anywhere;
  }

  .danger {
    border-color: var(--danger);
    color: var(--danger);
  }
</style>
