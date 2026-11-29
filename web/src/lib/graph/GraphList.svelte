<script lang="ts">
  import { untrack } from 'svelte';
  import Copy from '@lucide/svelte/icons/copy';
  import Lock from '@lucide/svelte/icons/lock';
  import Plus from '@lucide/svelte/icons/plus';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
  import Workflow from '@lucide/svelte/icons/workflow';

  import type { ConfigStore } from '../configStore.svelte';
  import { notify } from '../notify.svelte';
  import { STANDARD_LOGIC_LABEL } from '../scenarios';
  import { duplicateGraph } from './model';

  /** Selected entry: a graph id, or `standard` for the built-in scenarios. */
  interface Props {
    store: ConfigStore;
    /** Run state per graph from the status event (`graphs`). */
    runtime?: Record<string, { active: boolean; fault: string | null }>;
    selected: string | null;
    onSelect: (id: string | null) => void;
  }

  let { store, runtime = {}, selected, onSelect }: Props = $props();

  let title = $state('');
  let confirming = $state<string | null>(null);
  let busy = $state<string | null>(null);

  const ids = $derived(store.wiring.ids);
  const standardOn = $derived(
    (store.config as { graph?: { standard_scenarios?: string } } | null)?.graph?.standard_scenarios !==
      'off',
  );

  function titleOf(id: string): string {
    return store.wiring.model(id)?.title || id;
  }

  $effect(() => {
    const faults = ids.map((id) => ({ id, fault: runtime[id]?.fault ?? null, title: titleOf(id) }));
    untrack(() => {
      for (const { id, fault, title } of faults) {
        if (fault) {
          notify.error({ key: `fault:${id}`, title: `Störung: ${title}`, text: fault });
        } else {
          notify.clearKey(`fault:${id}`);
        }
      }
    });
  });

  function enabled(id: string): boolean {
    return store.wiring.storedModel(id)?.enabled ?? true;
  }

  /** On and off take effect at once: they write only that one field, never the open draft. */
  async function setEnabled(id: string, next: boolean): Promise<void> {
    busy = id;
    try {
      await store.save({ graphs: { [id]: { enabled: next } } });
    } catch {
      // `ConfigStore` already raised a toast.
    } finally {
      busy = null;
    }
  }

  async function remove(id: string): Promise<void> {
    busy = id;
    try {
      if (!store.wiring.isNew(id)) await store.save({ graphs: { [id]: null } });
      store.wiring.discard([id]);
      confirming = null;
      if (selected === id) onSelect(null);
    } catch {
      // `ConfigStore` already raised a toast.
    } finally {
      busy = null;
    }
  }

  function create(): void {
    const created = store.wiring.create(title.trim() || 'Neuer Graph');
    title = '';
    onSelect(created);
  }

  function duplicate(id: string): void {
    const model = store.wiring.model(id);
    if (!model) return;
    const copy = store.wiring.create(`${model.title || id} (Kopie)`, duplicateGraph(model, ''));
    onSelect(copy);
  }
</script>

<nav class="graphs" aria-label="Graphen">
  <h2>Graphen <span class="count">{ids.length + 1}</span></h2>

  <ul>
    <li class={{ card: true, current: selected === 'standard' }}>
      <button
        type="button"
        class="name"
        aria-current={selected === 'standard' ? 'true' : undefined}
        data-testid="graph-standard"
        onclick={() => onSelect('standard')}
      >
        <Lock size={16} aria-hidden="true" />
        <span class="title">{STANDARD_LOGIC_LABEL}</span>
      </button>
      <div class="meta">
        <span class={{ chip: true, on: standardOn, off: !standardOn }}>{standardOn ? 'aktiv' : 'aus'}</span>
        <span class="muted">eingebaut, schreibgeschützt</span>
      </div>
    </li>

    {#each ids as id (id)}
      {@const fault = runtime[id]?.fault ?? null}
      {@const draft = store.wiring.dirty(id)}
      {@const fresh = store.wiring.isNew(id)}
      <li class={{ card: true, current: selected === id, faulty: fault !== null }} data-testid={`graph-${id}`}>
        <button
          type="button"
          class="name"
          aria-current={selected === id ? 'true' : undefined}
          onclick={() => onSelect(id)}
        >
          <Workflow size={16} aria-hidden="true" />
          <span class="title">{titleOf(id)}</span>
        </button>
        <div class="meta">
          {#if !fresh}
            <label class="switch" title={enabled(id) ? 'Graph ausschalten' : 'Graph einschalten'}>
              <input
                type="checkbox"
                role="switch"
                checked={enabled(id)}
                disabled={busy === id}
                aria-label={`${titleOf(id)} aktiv`}
                onchange={(event) => void setEnabled(id, event.currentTarget.checked)}
              />
              <span>{enabled(id) ? 'aktiv' : 'aus'}</span>
            </label>
          {:else}
            <span class="chip">neu</span>
          {/if}
          {#if draft}<span class="chip draft" title="Ungespeicherte Änderungen">Entwurf</span>{/if}
          <span class="actions">
            <button
              type="button"
              class="icon"
              aria-label={`${titleOf(id)} duplizieren`}
              title="Duplizieren"
              onclick={() => duplicate(id)}
            >
              <Copy size={15} aria-hidden="true" />
            </button>
            <button
              type="button"
              class="icon"
              aria-label={`${titleOf(id)} löschen`}
              title="Löschen"
              onclick={() => (confirming = id)}
            >
              <Trash2 size={15} aria-hidden="true" />
            </button>
          </span>
        </div>
        {#if fault}
          <p class="fault" role="status" data-testid={`fault-${id}`} title={fault}>
            <TriangleAlert size={14} aria-hidden="true" />Störung
          </p>
        {/if}
        {#if confirming === id}
          <div class="confirm" role="alertdialog" aria-label={`${titleOf(id)} löschen?`}>
            <span>Wirklich löschen?</span>
            <button type="button" class="danger" disabled={busy === id} onclick={() => void remove(id)}>
              Löschen
            </button>
            <button type="button" onclick={() => (confirming = null)}>Abbrechen</button>
          </div>
        {/if}
      </li>
    {:else}
      <li class="empty muted">Noch kein eigener Graph.</li>
    {/each}
  </ul>

  <form
    class="create"
    onsubmit={(event) => {
      event.preventDefault();
      create();
    }}
  >
    <label>
      <span class="visually-hidden">Titel des neuen Graphen</span>
      <input type="text" placeholder="Titel des neuen Graphen" bind:value={title} autocomplete="off" />
    </label>
    <button type="submit" class="add"><Plus size={16} aria-hidden="true" />Neuer Graph</button>
  </form>
</nav>

<style>
  .graphs {
    display: grid;
    gap: 0.75rem;
    align-content: start;
    min-width: 0;
  }

  h2 {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    margin: 0;
    font-size: 0.75rem;
    letter-spacing: var(--tracking-label);
    text-transform: uppercase;
    color: var(--text-muted);
  }

  .count {
    font-family: var(--font-mono);
    letter-spacing: 0;
  }

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.5rem;
  }

  .card {
    display: grid;
    gap: 0.35rem;
    padding: 0.5rem 0.6rem;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    transition: border-color 0.15s;
    min-width: 0;
    overflow: hidden;
  }

  .card:hover {
    border-color: var(--border-strong);
  }

  .card.current {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 8%, var(--surface));
  }

  .card.faulty {
    border-color: var(--danger);
  }

  .name {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    width: 100%;
    min-width: 0;
    min-height: 2rem;
    padding: 0.15rem 0;
    text-align: left;
    background: transparent;
    border: none;
    font-weight: 600;
    color: var(--text);
  }

  .name:hover {
    color: var(--accent);
    transform: none;
  }

  .title {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.4rem;
    font-size: 0.8rem;
    min-width: 0;
  }

  .chip {
    font-size: 0.65rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    border: 1px solid var(--border-strong);
    border-radius: 999px;
    padding: 0.05rem 0.5rem;
    color: var(--text-muted);
  }

  .chip.on,
  .chip.draft {
    color: var(--accent);
    border-color: var(--accent);
  }

  .chip.off {
    color: var(--warning);
    border-color: var(--warning);
  }

  .switch {
    display: inline-flex;
    gap: 0.3rem;
    align-items: center;
    color: var(--text-muted);
  }

  .actions {
    display: inline-flex;
    gap: 0.25rem;
    margin-left: auto;
  }

  .icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2rem;
    height: 2rem;
    padding: 0;
  }

  .fault {
    display: flex;
    align-items: flex-start;
    gap: 0.3rem;
    margin: 0;
    font-size: 0.8rem;
    color: var(--danger);
    min-width: 0;
    max-height: 2.6em;
    overflow: hidden;
    overflow-wrap: anywhere;
  }

  .fault :global(svg) {
    flex: none;
    margin-top: 0.15rem;
  }

  .confirm {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    align-items: center;
    font-size: 0.85rem;
  }

  .danger {
    border-color: var(--danger);
    color: var(--danger);
  }

  .empty {
    padding: 0.25rem 0.1rem;
    font-size: 0.85rem;
  }

  .create {
    display: grid;
    gap: 0.4rem;
  }

  .create input {
    width: 100%;
    min-width: 0;
  }

  .add {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.4rem;
  }

  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
</style>
