<script lang="ts">
  import { t, tFill } from '../locale.svelte';
  import { SIGNAL_STYLES, leadSignal, paletteOf } from './catalog';
  import type { GraphEditor } from './editor.svelte';
  import { iconForGroup, iconForNode } from './nodeIcons';

  interface Props {
    editor: GraphEditor;
  }

  let { editor }: Props = $props();

  let filter = $state('');
  /** `undefined` until the user toggles; then the open category or `null` when all closed. */
  let openCategory = $state<string | null | undefined>(undefined);

  const groups = $derived(editor.catalog ? paletteOf(editor.catalog, filter) : []);
  const needle = $derived(filter.trim().toLowerCase());
  const searching = $derived(needle !== '');
  const activeCategory = $derived(
    openCategory !== undefined
      ? openCategory
      : editor.catalog
        ? (paletteOf(editor.catalog)[0]?.category ?? null)
        : null,
  );

  function onSummaryClick(event: MouseEvent, category: string): void {
    // Keep `<details open>` under our control; the toggle event is not cancelable.
    event.preventDefault();
    if (searching) return;
    openCategory = activeCategory === category ? null : category;
  }
</script>

<section class="palette" aria-label={t('Palette')} data-testid="palette">
  <label class="search">
    <span class="visually-hidden">{t('Knotentyp suchen')}</span>
    <input
      type="search"
      placeholder={t('Knotentyp suchen')}
      bind:value={filter}
      autocomplete="off"
    />
  </label>

  {#if editor.readOnly}
    <p class="muted">{t('Dieser Graph ist schreibgeschützt.')}</p>
  {/if}

  {#each groups as group (group.category)}
    {@const GroupIcon = iconForGroup(group.category)}
    <details
      open={searching || group.category === activeCategory}
      data-testid={`palette-group-${group.category}`}
    >
      <summary onclick={(event) => onSummaryClick(event, group.category)}>
        <GroupIcon size={14} />{t(group.category)}
      </summary>
      <ul>
        {#each group.types as type (type.id)}
          {@const Icon = iconForNode(type.id)}
          {@const tone = SIGNAL_STYLES[leadSignal(type)].color}
          <li>
            <button
              type="button"
              class="type"
              disabled={editor.readOnly}
              title={type.help}
              data-testid={`add-${type.id}`}
              onclick={() => editor.addNode(type.id)}
            >
              <span class="ports" aria-hidden="true">
                <Icon size={16} color={tone} />
              </span>
              <span class="name">{type.label}</span>
              <span class="id">{type.id}</span>
            </button>
          </li>
        {/each}
      </ul>
    </details>
  {:else}
    {#if editor.catalog && needle}
      <p class="muted">{tFill('Kein Knotentyp passt zu „{filter}“.', { filter })}</p>
    {/if}
  {/each}
</section>

<style>
  .palette {
    display: grid;
    gap: 0.5rem;
    align-content: start;
    font-size: 0.9rem;
    min-width: 0;
    overflow-x: hidden;
    /* Platz für den Fokusrahmen, den overflow sonst abschneidet */
    padding: 0.2rem;
  }

  .search {
    position: sticky;
    top: 0;
    z-index: 1;
    background: var(--bg);
    padding-bottom: 0.15rem;
  }

  .search,
  .search input {
    min-width: 0;
    width: 100%;
  }

  details > summary {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    cursor: pointer;
    letter-spacing: var(--tracking-label);
    text-transform: uppercase;
    font-size: 0.75rem;
    color: var(--text-muted);
    padding: 0.2rem 0;
  }

  ul {
    list-style: none;
    margin: 0.25rem 0 0;
    padding: 0;
    display: grid;
    gap: 0.25rem;
    min-width: 0;
  }

  li {
    min-width: 0;
  }

  .type {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    column-gap: 0.5rem;
    row-gap: 0.05rem;
    align-items: center;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    text-align: left;
    padding: 0.3rem 0.5rem;
    min-height: 2.2rem;
  }

  .ports {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    grid-column: 1;
    grid-row: 1 / span 2;
    align-self: center;
  }

  .type .name {
    grid-column: 2;
    grid-row: 1;
    min-width: 0;
    overflow-wrap: anywhere;
    line-height: 1.25;
  }

  .type .id {
    grid-column: 2;
    grid-row: 2;
    min-width: 0;
    color: var(--text-muted);
    font-family: var(--font-mono);
    font-size: 0.68rem;
    line-height: 1.2;
    overflow-wrap: anywhere;
  }

  .muted {
    overflow-wrap: anywhere;
  }

  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
</style>
