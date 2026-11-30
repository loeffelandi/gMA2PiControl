<script lang="ts">
  import { onMount, untrack, type Snippet } from 'svelte';

  import type { FieldScope, StatusInfo } from '../api';
  import type { ConfigStore } from '../configStore.svelte';
  import ConflictNotice from '../ConflictNotice.svelte';
  import type { StatusStore } from '../status';
  import { SettingsForm } from './form.svelte';
  import { searchSections, sectionsOf, specForPath } from './layout';
  import SettingsSection from './SettingsSection.svelte';
  import { t, tFill } from '../locale.svelte';
  import { loadUiState, patchUiState } from '../uiState';

  interface Props {
    store: ConfigStore;
    /** Draft id and DOM anchor (`settings-<id>`). */
    id: string;
    title: string;
    /** Catalog groups of this scope (all of them) ... */
    scope?: FieldScope;
    /** ... or exactly these groups, in this order. */
    groups?: readonly string[];
    /** Profile `profiles.*` fields refer to. */
    profile?: string | null;
    /** Live status, for the control an `auto` binding currently resolves to. */
    status?: StatusStore;
    /** Per-group note that replaces the catalog description. */
    notes?: Readonly<Record<string, string>>;
    searchable?: boolean;
    /**
     * The panel shows the conflict notice and general save errors itself.  A
     * page that already shows them above its content turns this off.
     */
    standalone?: boolean;
    /** Free content above the sections (hints, links to another tab). */
    intro?: Snippet;
  }

  let {
    store,
    id,
    title,
    scope,
    groups,
    profile = null,
    status,
    notes = {},
    searchable = true,
    standalone = true,
    intro,
  }: Props = $props();

  let query = $state('');
  let showAdvanced = $state(false);
  let saving = $state(false);
  let confirming = $state(false);
  let selectedGroup = $state<string | null>(loadUiState().settings?.group ?? null);
  let groupRestored = $state(false);
  // `StatusStore.state` is plain data that notifies by callback, so mirror it.
  let bindings = $state.raw<StatusInfo['bindings']>(undefined);

  const schema = $derived(store.schema);
  const form = $derived(
    schema
      ? new SettingsForm({
          store,
          schema,
          id,
          profile: () => profile,
          bindings: () => bindings,
        })
      : null,
  );
  const sections = $derived(schema ? searchSections(sectionsOf(schema, { scope, groups }), query) : []);
  const changeCount = $derived(form ? Object.keys(form.changes).length : 0);
  const unplaced = $derived.by(() => {
    const error = store.fieldError;
    if (!form?.failed || !schema || !error) return null;
    const spec = specForPath(schema, error.field);
    const shown = spec !== undefined && sections.some((section) => section.fields.includes(spec));
    return shown ? null : error;
  });

  $effect(() => {
    if (id !== 'general') return;
    const group = selectedGroup;
    untrack(() => patchUiState({ settings: { group } }));
  });

  $effect(() => {
    if (groupRestored || id !== 'general' || !selectedGroup || !schema || !store.loaded) return;
    const group = selectedGroup;
    if (!sections.some((section) => section.group === group)) return;
    groupRestored = true;
    untrack(() => {
      const section = document.querySelector(`[data-testid="section-${group}"]`);
      if (section instanceof HTMLElement && typeof section.scrollIntoView === 'function') {
        section.scrollIntoView({ block: 'nearest' });
      }
    });
  });

  onMount(() => {
    void untrack(() => store.loadSchema());
    if (!status) return undefined;
    const live = status;
    const read = (): void => {
      bindings = live.state.status?.bindings;
    };
    read();
    return live.subscribe(read);
  });

  async function save(confirmed = false): Promise<void> {
    if (!form) return;
    if (!confirmed && form.warnings().length > 0 && form.invalidPaths().length === 0) {
      confirming = true;
      return;
    }
    confirming = false;
    saving = true;
    try {
      await form.save();
    } finally {
      saving = false;
    }
  }
</script>

<section class="panel" id={`settings-${id}`} data-testid={`settings-${id}`}>
  <header class="head">
    <h2>{t(title)}</h2>
    {#if searchable && schema}
      <div class="tools">
        <input
          type="search"
          placeholder={t('Einstellung suchen')}
          aria-label={tFill('{title}: Einstellung suchen', { title: t(title) })}
          bind:value={query}
        />
        <label class="advanced-toggle">
          <input type="checkbox" bind:checked={showAdvanced} />
          {t('Alle Details zeigen')}
        </label>
      </div>
    {/if}
  </header>

  {@render intro?.()}
  {#if standalone}<ConflictNotice {store} />{/if}

  {#if store.schemaError}
    <p class="muted">{t('Feldkatalog nicht verfügbar.')}</p>
  {:else if !schema || !store.loaded}
    <p class="muted">{t('Lade Einstellungen …')}</p>
  {:else if form}
    {#each sections as section (section.group)}
      <SettingsSection
        {form}
        {section}
        showAdvanced={showAdvanced || query.trim() !== ''}
        note={notes[section.group]}
        selected={selectedGroup === section.group}
        onSelect={() => (selectedGroup = section.group)}
      />
    {:else}
      <p class="muted" data-testid="no-sections">
        {query.trim() ? t('Keine Einstellung gefunden.') : t('Keine Einstellungen vorhanden.')}
      </p>
    {/each}

    {#if unplaced}
      <span class="visually-hidden" data-testid="unplaced-error">{unplaced.field}: {unplaced.message}</span>
    {/if}

    {#if form.dirty}
      <div class="bar" role="status" data-testid={`unsaved-${id}`}>
        <span>
          {changeCount === 1 ? t('1 ungespeicherte Änderung') : tFill('{count} ungespeicherte Änderungen', { count: changeCount })}
        </span>
        {#if form.blocked}
          <span class="blocked" role="alert">{t('Bitte die markierten Felder korrigieren.')}</span>
        {/if}
        <span class="actions">
          <button type="button" class="primary" disabled={saving || store.saving} onclick={() => save()}>
            {t('Speichern')}
          </button>
          <button
            type="button"
            disabled={saving || store.saving}
            onclick={() => {
              confirming = false;
              form.discard();
            }}
          >
            {t('Verwerfen')}
          </button>
        </span>
      </div>
      {#if confirming && form.warnings().length > 0}
        <div class="banner warn" role="alertdialog" aria-label={t('Speichern bestätigen')} data-testid={`confirm-${id}`}>
          {#each form.warnings() as text (text)}<p>{text}</p>{/each}
          <button type="button" class="danger" disabled={saving || store.saving} onclick={() => save(true)}>
            {t('Trotzdem speichern')}
          </button>
          <button type="button" onclick={() => (confirming = false)}>{t('Abbrechen')}</button>
        </div>
      {/if}
    {:else if form.restartPending.length > 0}
      <p class="banner warn" role="status" data-testid={`restart-${id}`}>
        {tFill('Gespeichert. Für {fields} ist ein Neustart des Dienstes nötig.', {
          fields: form.restartPending.join(', '),
        })}
      </p>
    {/if}
  {/if}
</section>

<style>
  .panel {
    display: grid;
    gap: 0.75rem;
    max-width: 72rem;
  }

  .panel :global(input:not([type='checkbox'])),
  .panel :global(select) {
    font: inherit;
    color: inherit;
    background: var(--surface-inset);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    padding: 0.35rem 0.5rem;
  }

  .panel :global(input[type='checkbox']) {
    width: 1.1rem;
    height: 1.1rem;
    accent-color: var(--accent);
  }

  .panel :global(input[aria-invalid='true']),
  .panel :global(select[aria-invalid='true']) {
    border-color: var(--danger);
  }

  .head {
    display: flex;
    flex-wrap: wrap;
    gap: 0.75rem;
    align-items: baseline;
    justify-content: space-between;
  }

  h2 {
    margin: 0;
  }

  .tools {
    display: flex;
    gap: 0.75rem;
    align-items: center;
  }

  .advanced-toggle {
    display: flex;
    gap: 0.3rem;
    align-items: center;
    font-size: 0.85rem;
  }

  .bar {
    position: sticky;
    bottom: 0;
    display: flex;
    flex-wrap: wrap;
    gap: 0.75rem;
    align-items: center;
    justify-content: space-between;
    padding: 0.5rem 0.75rem;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--surface);
  }

  .blocked {
    color: var(--danger);
  }

  .actions {
    display: flex;
    gap: 0.5rem;
  }

  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
</style>
