<script lang="ts">
  import { untrack } from 'svelte';
  import Copy from '@lucide/svelte/icons/copy';
  import Plus from '@lucide/svelte/icons/plus';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import TriangleAlert from '@lucide/svelte/icons/triangle-alert';
  import Workflow from '@lucide/svelte/icons/workflow';

  import { t, tFill } from '../locale.svelte';
  import type { ConfigStore } from '../configStore.svelte';
  import { notify } from '../notify.svelte';
  import { STANDARD_ID, activeGraphId, customGraphIds, hasStoredStandard, isGraphActive } from './active';
  import { duplicateGraph } from './model';
  import { displayGraphTitle } from './titles';

  /** Selected entry: a graph id, or `standard` for the built-in graph. */
  interface Props {
    store: ConfigStore;
    /** Run state per graph from the status event (`graphs`). */
    runtime?: Record<string, { active: boolean; fault: string | null }>;
    selected: string | null;
    onSelect: (id: string | null) => void;
  }

  let { store, runtime = {}, selected, onSelect }: Props = $props();

  let confirming = $state<string | null>(null);
  let pendingActivate = $state<string | null>(null);
  let pendingReset = $state(false);
  let busy = $state<string | null>(null);

  const ids = $derived(customGraphIds(store.wiring.ids));
  const active = $derived(activeGraphId(store.config));
  const storedStandard = $derived(hasStoredStandard(store.config));
  const locked = $derived(busy !== null || store.saving);

  function titleOf(id: string): string {
    if (id === STANDARD_ID) return t('Standard');
    return displayGraphTitle(store.wiring.model(id)?.title || id);
  }

  $effect(() => {
    const faults = ids.map((id) => ({ id, fault: runtime[id]?.fault ?? null, title: titleOf(id) }));
    untrack(() => {
      for (const { id, fault, title } of faults) {
        if (fault) {
          notify.error({ key: `fault:${id}`, title: tFill('Störung: {title}', { title }), text: fault });
        } else {
          notify.clearKey(`fault:${id}`);
        }
      }
    });
  });

  function hasOpenDraft(): boolean {
    return store.wiring.dirty() || store.drafts.dirty();
  }

  function requestActivate(id: string): void {
    if (isGraphActive(store.config, id) || locked) return;
    if (hasOpenDraft()) {
      pendingActivate = id;
      return;
    }
    void activate(id);
  }

  async function confirmActivate(): Promise<void> {
    const id = pendingActivate;
    pendingActivate = null;
    if (!id) return;
    store.wiring.discard();
    store.drafts.discard();
    await activate(id);
  }

  async function activate(id: string): Promise<void> {
    busy = id;
    try {
      await store.save({ graph: { active: id } });
    } catch {
      // `ConfigStore` already raised a toast.
    } finally {
      busy = null;
    }
  }

  async function resetStandard(): Promise<void> {
    busy = STANDARD_ID;
    try {
      await store.resetStandard();
      pendingReset = false;
    } catch {
      // `ConfigStore` already raised a toast.
    } finally {
      busy = null;
    }
  }

  async function remove(id: string): Promise<void> {
    if (id === STANDARD_ID || id === active) return;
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
    // Der Titel wird gleich im geöffneten Graphen eingegeben (Fokus liegt dort).
    onSelect(store.wiring.create('Neuer Graph'));
  }

  function duplicate(id: string): void {
    const model = store.wiring.model(id);
    if (!model) return;
    const copy = store.wiring.create(
      `${model.title || id} (Kopie)`,
      duplicateGraph(model, ''),
    );
    onSelect(copy);
  }

  function deleteHint(id: string): string | null {
    if (id === STANDARD_ID) return t('Der Standard-Graph ist nicht löschbar.');
    if (id === active) return t('Zuerst einen anderen Graphen aktivieren.');
    return null;
  }
</script>

<nav class="graphs" aria-label={t('Graphen')}>
  <h2>{t('Graphen')} <span class="count">{ids.length + 1}</span></h2>

  <ul>
    <li class={{ card: true, current: selected === STANDARD_ID }} data-testid="graph-standard">
      <button
        type="button"
        class="hit"
        aria-label={t('Standard öffnen')}
        aria-current={selected === STANDARD_ID ? 'true' : undefined}
        onclick={() => onSelect(STANDARD_ID)}
      ></button>
      <div class="name">
        <Workflow size={16} aria-hidden="true" />
        <span class="title">{t('Standard')}</span>
      </div>
      <div class="meta">
        {#if active === STANDARD_ID}
          <span class="chip on">{t('aktiv')}</span>
        {:else}
          <button
            type="button"
            class="activate"
            disabled={locked}
            data-testid="activate-standard"
            onclick={() => requestActivate(STANDARD_ID)}
          >
            {t('Aktivieren')}
          </button>
        {/if}
        {#if store.wiring.dirty(STANDARD_ID)}
          <span class="chip draft" title={t('Ungespeicherte Änderungen')}>{t('Entwurf')}</span>
        {/if}
        {#if storedStandard}
          <button
            type="button"
            class="reset"
            disabled={locked}
            data-testid="reset-standard"
            onclick={() => (pendingReset = true)}
          >
            {t('Auf Standard zurücksetzen')}
          </button>
        {/if}
      </div>
      <p class="hint muted">
        {#if !storedStandard}<span data-testid="standard-default">{t('Vorgabe gilt.')}</span>{/if}
        {deleteHint(STANDARD_ID)}
      </p>
      {#if pendingReset}
        <div class="confirm" role="alertdialog" aria-label={t('Auf Standard zurücksetzen?')} data-testid="reset-prompt">
          <span>
            {t('Die eigenen Änderungen am Standard-Graphen gehen verloren. Andere Graphen bleiben unberührt.')}
          </span>
          <button type="button" class="danger" disabled={locked} onclick={() => void resetStandard()}>
            {t('Zurücksetzen')}
          </button>
          <button type="button" disabled={locked} onclick={() => (pendingReset = false)}>{t('Abbrechen')}</button>
        </div>
      {/if}
    </li>

    {#each ids as id (id)}
      {@const fault = runtime[id]?.fault ?? null}
      {@const draft = store.wiring.dirty(id)}
      {@const fresh = store.wiring.isNew(id)}
      {@const blocked = deleteHint(id)}
      <li class={{ card: true, current: selected === id, faulty: fault !== null }} data-testid={`graph-${id}`}>
        <button
          type="button"
          class="hit"
          aria-label={tFill('{title} öffnen', { title: titleOf(id) })}
          aria-current={selected === id ? 'true' : undefined}
          onclick={() => onSelect(id)}
        ></button>
        <div class="name">
          <Workflow size={16} aria-hidden="true" />
          <span class="title">{titleOf(id)}</span>
        </div>
        <div class="meta">
          {#if fresh}
            <span class="chip">{t('neu')}</span>
          {:else if id === active}
            <span class="chip on">{t('aktiv')}</span>
          {:else}
            <button
              type="button"
              class="activate"
              disabled={locked}
              data-testid={`activate-${id}`}
              onclick={() => requestActivate(id)}
            >
              {t('Aktivieren')}
            </button>
          {/if}
          {#if draft}<span class="chip draft" title={t('Ungespeicherte Änderungen')}>{t('Entwurf')}</span>{/if}
          <span class="actions">
            <button
              type="button"
              class="icon"
              aria-label={tFill('{title} duplizieren', { title: titleOf(id) })}
              data-tip={t('Duplizieren')}
              onclick={() => duplicate(id)}
            >
              <Copy size={15} aria-hidden="true" />
            </button>
            {#if blocked}
              <span class="muted hint-inline" title={blocked}>{blocked}</span>
            {:else}
              <button
                type="button"
                class="icon"
                aria-label={tFill('{title} löschen', { title: titleOf(id) })}
                data-tip={t('Löschen')}
                onclick={() => (confirming = id)}
              >
                <Trash2 size={15} aria-hidden="true" />
              </button>
            {/if}
          </span>
        </div>
        {#if fault}
          <p class="fault" role="status" data-testid={`fault-${id}`} title={fault}>
            <TriangleAlert size={14} aria-hidden="true" />{t('Störung')}
          </p>
        {/if}
        {#if confirming === id}
          <div class="confirm" role="alertdialog" aria-label={tFill('{title} löschen?', { title: titleOf(id) })}>
            <span>{t('Wirklich löschen?')}</span>
            <button type="button" class="danger" disabled={locked} onclick={() => void remove(id)}>
              {t('Löschen')}
            </button>
            <button type="button" onclick={() => (confirming = null)}>{t('Abbrechen')}</button>
          </div>
        {/if}
      </li>
    {:else}
      <li class="empty muted">{t('Noch kein eigener Graph.')}</li>
    {/each}
  </ul>

  {#if pendingActivate}
    <div class="confirm ask" role="alertdialog" aria-label={t('Entwurf verwerfen?')} data-testid="activate-draft-prompt">
      <span>
        {t('Es gibt einen ungespeicherten Entwurf. Wechseln verwirft ihn. Abbrechen behält Entwurf und aktiven Graphen.')}
      </span>
      <button type="button" class="danger" disabled={locked} onclick={() => void confirmActivate()}>
        {t('Verwerfen und aktivieren')}
      </button>
      <button type="button" disabled={locked} onclick={() => (pendingActivate = null)}>{t('Abbrechen')}</button>
    </div>
  {/if}

  <form
    class="create"
    onsubmit={(event) => {
      event.preventDefault();
      create();
    }}
  >
    <button type="submit" class="add"><Plus size={16} aria-hidden="true" />{t('Neuer Graph')}</button>
  </form>
</nav>

<style>
  .graphs {
    display: grid;
    gap: 0.75rem;
    align-content: start;
    min-width: 0;
    /* Platz für den Fokusrahmen, den die Seitenleiste sonst abschneidet */
    padding: 0.2rem;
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
    display: flex;
    flex-direction: column;
    align-items: stretch;
    gap: 0.35rem;
    padding: 0.5rem 0.6rem;
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    transition: border-color 0.15s;
    min-width: 0;
    overflow: hidden;
    position: relative;
    cursor: pointer;
  }

  /* Liegt unter dem Inhalt und fängt jeden Klick, der keinen eigenen Knopf trifft. */
  .hit {
    position: absolute;
    inset: 0;
    z-index: 0;
    margin: 0;
    padding: 0;
    background: transparent;
    border: none;
    border-radius: inherit;
  }

  .card:has(.hit:focus-visible) {
    outline: 2px solid var(--accent);
    outline-offset: 2px;
  }

  .card > :not(.hit) {
    position: relative;
    z-index: 1;
    pointer-events: none;
  }

  .card button:not(.hit),
  .card .confirm {
    pointer-events: auto;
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
    white-space: normal;
    background: transparent;
    border: none;
    font-weight: 600;
    color: var(--text);
  }

  .title {
    min-width: 0;
    overflow-wrap: anywhere;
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

  .activate,
  .reset {
    font-size: 0.8rem;
  }

  .actions {
    display: inline-flex;
    gap: 0.25rem;
    margin-left: auto;
    align-items: center;
    flex-wrap: wrap;
    justify-content: flex-end;
  }

  .icon[data-tip] {
    position: relative;
  }

  .icon[data-tip]::after {
    content: attr(data-tip);
    position: absolute;
    bottom: calc(100% + 6px);
    right: 0;
    z-index: 30;
    padding: 0.25rem 0.5rem;
    background: var(--surface-raised, var(--surface));
    color: var(--text);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    font-size: 0.75rem;
    white-space: nowrap;
    pointer-events: none;
    opacity: 0;
    transition: opacity 0.12s 0.25s;
  }

  .icon[data-tip]:hover::after,
  .icon[data-tip]:focus-visible::after {
    opacity: 1;
  }

  .icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2rem;
    height: 2rem;
    padding: 0;
  }

  .hint {
    margin: 0;
    font-size: 0.75rem;
  }

  .hint-inline {
    font-size: 0.75rem;
    max-width: 11rem;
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
    gap: 0.5rem;
    align-items: center;
    min-width: 0;
    font-size: 0.85rem;
  }

  /* Frage in eigener Zeile, die beiden Knöpfe gleich breit nebeneinander */
  .confirm > span {
    flex: 1 0 100%;
  }

  /* Gleich hoch, aber nicht schmaler als die Beschriftung. Sonst schneidet
     die Karte „Zurücksetzen“ ab; passt die Zeile nicht, rutscht der zweite Knopf um. */
  .confirm > button {
    flex: 1 1 auto;
    min-width: max-content;
    max-width: 100%;
    white-space: nowrap;
    text-align: center;
  }

  .ask {
    padding: 0.5rem 0.6rem;
    border: 1px solid var(--warning);
    border-radius: var(--radius);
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

  .add {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.4rem;
  }
</style>
