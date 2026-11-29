<script module lang="ts">
  import type { ScenarioEntry } from './scenarios';

  export type ScenarioDialog =
    | { kind: 'copy'; source: ScenarioEntry; id: string; title: string }
    | { kind: 'rename'; target: ScenarioEntry; title: string }
    | { kind: 'delete'; target: ScenarioEntry }
    | { kind: 'restore' };
</script>

<script lang="ts">
  import { scenarioIdError } from './scenarios';

  let {
    dialog = $bindable(),
    busy,
    onCopy,
    onRename,
    onDelete,
    onRestore,
  }: {
    dialog: ScenarioDialog | null;
    busy: boolean;
    onCopy: (id: string, title: string, sourceId: string) => void;
    onRename: (id: string, title: string) => void;
    onDelete: (id: string) => void;
    onRestore: () => void;
  } = $props();

  const copyIdError = $derived(dialog?.kind === 'copy' ? scenarioIdError(dialog.id) : null);

  function submitCopy(event: Event): void {
    event.preventDefault();
    const current = dialog;
    if (current?.kind !== 'copy' || scenarioIdError(current.id) || !current.title.trim()) return;
    onCopy(current.id.trim(), current.title.trim(), current.source.id);
  }

  function submitRename(event: Event): void {
    event.preventDefault();
    const current = dialog;
    if (current?.kind !== 'rename' || !current.title.trim()) return;
    onRename(current.target.id, current.title.trim());
  }
</script>

{#if dialog?.kind === 'copy'}
  <form class="dialog" data-testid="scenario-copy" onsubmit={submitCopy}>
    <h3>Szenario kopieren</h3>
    <p class="hint">Kopie von „{dialog.source.title}“. Die neue Kennung darf es noch nicht geben.</p>
    <label for="scenario-copy-id">Kennung</label>
    <input id="scenario-copy-id" bind:value={dialog.id} autocomplete="off" spellcheck="false" />
    {#if copyIdError}
      <p class="field-error">{copyIdError}</p>
    {/if}
    <label for="scenario-copy-title">Titel</label>
    <input id="scenario-copy-title" bind:value={dialog.title} />
    <div class="row">
      <button type="submit" class="primary" disabled={busy || Boolean(copyIdError) || !dialog.title.trim()}>
        Kopieren
      </button>
      <button type="button" disabled={busy} onclick={() => (dialog = null)}>Abbrechen</button>
    </div>
  </form>
{:else if dialog?.kind === 'rename'}
  <form class="dialog" data-testid="scenario-rename" onsubmit={submitRename}>
    <h3>Titel ändern</h3>
    <label for="scenario-rename-title">Titel</label>
    <input id="scenario-rename-title" bind:value={dialog.title} />
    <div class="row">
      <button type="submit" class="primary" disabled={busy || !dialog.title.trim()}>Speichern</button>
      <button type="button" disabled={busy} onclick={() => (dialog = null)}>Abbrechen</button>
    </div>
  </form>
{:else if dialog?.kind === 'delete'}
  <div class="dialog" role="alertdialog" aria-label="Szenario löschen" data-testid="scenario-delete-confirm">
    <p>Szenario „{dialog.target.title}“ wirklich löschen? Das lässt sich nur über ein Backup rückgängig machen.</p>
    <div class="row">
      <button
        type="button"
        class="danger"
        disabled={busy}
        onclick={() => {
          const current = dialog;
          if (current?.kind === 'delete') onDelete(current.target.id);
        }}
      >
        Ja, löschen
      </button>
      <button type="button" disabled={busy} onclick={() => (dialog = null)}>Abbrechen</button>
    </div>
  </div>
{:else if dialog?.kind === 'restore'}
  <div class="dialog" role="alertdialog" aria-label="Standard wiederherstellen" data-testid="scenario-restore-confirm">
    <p>
      Setzt nur das Szenario „Standard“ auf die mitgelieferte Vorgabe zurück. Andere Szenarien bleiben.
      Davor wird eine Sicherung angelegt.
    </p>
    <div class="row">
      <button type="button" disabled={busy} onclick={() => onRestore()}>Ja, Standard zurücksetzen</button>
      <button type="button" disabled={busy} onclick={() => (dialog = null)}>Abbrechen</button>
    </div>
  </div>
{/if}

<style>
  .hint,
  .field-error {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.9rem;
    overflow-wrap: anywhere;
  }

  .field-error {
    color: var(--danger);
  }

  .row {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem 0.6rem;
    align-items: center;
  }

  .dialog {
    display: grid;
    gap: 0.45rem;
    min-width: 0;
    padding: 0.75rem 0.85rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--surface-raised);
  }

  h3 {
    margin: 0;
  }

  .dialog input {
    font: inherit;
    color: inherit;
    background: var(--surface-inset);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    padding: 0.4rem 0.55rem;
    min-width: 0;
    max-width: 100%;
  }

  .danger {
    border-color: var(--danger);
    color: var(--danger);
  }

  .primary:not(:disabled) {
    background: var(--accent);
    color: var(--on-accent);
    border-color: var(--accent);
  }
</style>
