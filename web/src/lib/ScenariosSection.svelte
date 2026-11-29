<script lang="ts">
  import { onMount } from 'svelte';

  import type { ConfigStore } from './configStore.svelte';
  import { errorMessage, notify } from './notify.svelte';
  import ScenarioDialogs, { type ScenarioDialog } from './ScenarioDialogs.svelte';
  import type { ScenarioEntry } from './scenarios';

  let { store }: { store: ConfigStore } = $props();

  let dialog = $state<ScenarioDialog | null>(null);
  let busy = $state(false);

  onMount(() => {
    void store.refreshScenarios();
  });

  async function run(title: string, action: () => Promise<void>): Promise<void> {
    if (busy) return;
    busy = true;
    try {
      await action();
      dialog = null;
    } catch (cause) {
      notify.error({
        title,
        text: errorMessage(cause, 'Die Änderung wurde nicht gespeichert.'),
      });
    } finally {
      busy = false;
    }
  }

  function openCopy(source: ScenarioEntry): void {
    dialog = { kind: 'copy', source, id: '', title: `${source.title} (Kopie)` };
  }

  function openRename(target: ScenarioEntry): void {
    dialog = { kind: 'rename', target, title: target.title };
  }
</script>

<section class="scenarios" data-testid="scenarios-section">
  <h2>Szenarien</h2>

  {#if !store.scenariosManaged}
    <p class="hint">
      Die Belegung und Verdrahtung liegen noch in der Hauptdatei. Es gibt ein Szenario
      „{store.scenarios[0]?.title ?? 'Standard'}“ ({store.scenarios[0]?.id ?? 'standard'}).
      Umwandeln legt ein eigenes Verzeichnis an und eine Sicherung. Das Verhalten bleibt gleich.
    </p>
    <div class="actions">
      <button
        type="button"
        data-testid="scenario-convert"
        disabled={busy}
        onclick={() => void run('Umwandeln fehlgeschlagen', () => store.convertScenarios())}
      >
        In Szenarien umwandeln
      </button>
    </div>
  {:else}
    <ul class="list">
      {#each store.scenarios as entry (entry.id)}
        {@const active = entry.id === store.activeScenarioId}
        <li class="card" data-testid={`scenario-${entry.id}`}>
          <div class="meta">
            <strong class="title">{entry.title}</strong>
            <code class="id">{entry.id}</code>
            {#if active}
              <span class="chip" data-testid={`scenario-active-${entry.id}`}>aktiv</span>
            {/if}
          </div>
          <div class="row">
            <button type="button" disabled={busy} onclick={() => openCopy(entry)}>Kopieren</button>
            <button type="button" disabled={busy} onclick={() => openRename(entry)}>Titel ändern</button>
            {#if active}
              <button
                type="button"
                class="danger"
                disabled
                title="Das aktive Szenario kann nicht gelöscht werden. Zuerst ein anderes aktivieren."
                data-testid={`scenario-delete-${entry.id}`}
              >
                Löschen
              </button>
            {:else}
              <button
                type="button"
                class="danger"
                disabled={busy}
                data-testid={`scenario-delete-${entry.id}`}
                onclick={() => (dialog = { kind: 'delete', target: entry })}
              >
                Löschen
              </button>
            {/if}
          </div>
          {#if active}
            <p class="note">Das aktive Szenario kann nicht gelöscht werden. Zuerst ein anderes aktivieren.</p>
          {/if}
        </li>
      {/each}
    </ul>

    <div class="actions">
      <button
        type="button"
        data-testid="scenario-restore"
        disabled={busy}
        onclick={() => (dialog = { kind: 'restore' })}
      >
        Standard wiederherstellen
      </button>
    </div>
  {/if}

  <ScenarioDialogs
    bind:dialog
    {busy}
    onCopy={(id, title, sourceId) =>
      void run('Kopieren fehlgeschlagen', () => store.createScenario(id, title, sourceId))}
    onRename={(id, title) => void run('Titel nicht geändert', () => store.renameScenario(id, title))}
    onDelete={(id) => void run('Löschen fehlgeschlagen', () => store.deleteScenario(id))}
    onRestore={() => void run('Wiederherstellen fehlgeschlagen', () => store.restoreStandardScenario())}
  />
</section>

<style>
  .scenarios {
    display: grid;
    gap: 0.75rem;
    min-width: 0;
    margin: 0 0 1.5rem;
  }

  h2 {
    margin: 0;
  }

  .hint,
  .note {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.9rem;
    overflow-wrap: anywhere;
  }

  .list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.6rem;
  }

  .card {
    display: grid;
    gap: 0.45rem;
    min-width: 0;
    padding: 0.7rem 0.8rem;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
  }

  .meta,
  .row,
  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem 0.6rem;
    align-items: center;
    min-width: 0;
  }

  .title {
    overflow-wrap: anywhere;
  }

  .id {
    font-family: var(--font-mono);
    font-size: 0.85rem;
    color: var(--text-muted);
    overflow-wrap: anywhere;
  }

  .chip {
    font-size: 0.75rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--on-accent);
    background: var(--accent);
    border-radius: 999px;
    padding: 0.1rem 0.45rem;
  }

  .danger {
    border-color: var(--danger);
    color: var(--danger);
  }
</style>
