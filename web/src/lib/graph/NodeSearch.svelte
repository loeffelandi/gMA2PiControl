<script lang="ts">
  import { tick } from 'svelte';
  import type { Attachment } from 'svelte/attachments';
  import Search from '@lucide/svelte/icons/search';

  import type { GraphEditor } from './editor.svelte';
  import { nodeDetail } from './nodeDetail';
  import { t, tFill } from '../locale.svelte';

  interface Props {
    editor: GraphEditor;
  }

  let { editor }: Props = $props();

  let query = $state('');
  /** `null` while the menu is closed. An empty list is an open menu with no hit. */
  let matches = $state<string[] | null>(null);
  let current = $state<string | null>(null);

  const uid = $props.id();
  const menuId = `${uid}-hits`;

  function run(): void {
    const needle = query.trim();
    if (!needle) {
      matches = null;
      current = null;
      return;
    }
    const found = editor.find(needle);
    matches = found;
    const next = found[0] ?? null;
    if (next && next !== current) {
      current = next;
      editor.focusMatch(next);
    } else if (!next) {
      current = null;
    }
  }

  function jump(id: string): void {
    current = id;
    editor.focusMatch(id);
    void tick().then(() => {
      const row = document.getElementById(`${menuId}-${id}`);
      row?.scrollIntoView?.({ block: 'nearest' });
    });
  }

  function move(delta: number): void {
    if (!matches?.length) return;
    const at = current ? matches.indexOf(current) : -1;
    const index =
      at < 0 ? (delta > 0 ? 0 : matches.length - 1) : Math.min(matches.length - 1, Math.max(0, at + delta));
    const next = matches[index];
    if (!next || next === current) return;
    jump(next);
  }

  function close(): void {
    matches = null;
  }

  const dismiss: Attachment<HTMLElement> = (element) => {
    const onPointer = (event: PointerEvent) => {
      if (matches === null) return;
      const target = event.target;
      if (target instanceof Node && element.contains(target)) return;
      close();
    };
    const onKey = (event: KeyboardEvent) => {
      if (matches === null || event.key !== 'Escape') return;
      event.stopPropagation();
      close();
    };
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  };

  function label(count: number): string {
    if (count === 0) return t('Nichts gefunden');
    if (count === 1) return t('1 Treffer');
    return tFill('{count} Treffer', { count });
  }
</script>

<form
  class="search"
  role="search"
  {@attach dismiss}
  onsubmit={(event) => {
    event.preventDefault();
    run();
  }}
>
  <input
    type="search"
    placeholder={t('Knoten suchen')}
    aria-label={t('Knoten im Graphen suchen')}
    aria-controls={menuId}
    aria-activedescendant={current ? `${menuId}-${current}` : undefined}
    value={query}
    autocomplete="off"
    oninput={(event) => {
      query = event.currentTarget.value;
      run();
    }}
    onkeydown={(event) => {
      if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
      if (!matches?.length) return;
      event.preventDefault();
      move(event.key === 'ArrowDown' ? 1 : -1);
    }}
  />
  <button type="submit" class="icon only" aria-label={t('Suchen')} data-tip={t('Suchen')}>
    <Search size={16} aria-hidden="true" />
  </button>

  {#if matches}
    <div id={menuId} class="menu" role="dialog" aria-label={t('Treffer')} data-testid="node-search-hits">
      <p class="count">{label(matches.length)}</p>
      {#if matches.length}
        <ul>
          {#each matches as id (id)}
            {@const detail = nodeDetail(editor, id)}
            <li>
              <button
                type="button"
                id={`${menuId}-${id}`}
                class="hit"
                aria-current={id === current}
                onclick={() => jump(id)}
              >
                <span class="name">{detail.typeLabel || id}</span>
                <span class="meta">{detail.text || id}</span>
              </button>
            </li>
          {/each}
        </ul>
      {/if}
    </div>
  {/if}
</form>

<style>
  .search {
    position: relative;
    display: flex;
    gap: 0.6rem;
    align-items: center;
    flex: 1 1 10rem;
    min-width: 0;
    max-width: 18rem;
  }

  input {
    min-width: 0;
    width: 100%;
    /* So hoch wie ein Icon-Knopf: 16px Inhalt, 0.35rem Abstand, 1px Rahmen. */
    appearance: none;
    box-sizing: border-box;
    height: calc(16px + 0.7rem + 2px);
    min-height: 0;
    padding: 0 0.75rem;
    line-height: 16px;
  }

  .icon {
    display: inline-flex;
    align-items: center;
  }

  .only {
    position: relative;
    padding-inline: 0.5rem;
    flex: none;
  }

  .only[data-tip]::after {
    content: attr(data-tip);
    position: absolute;
    top: calc(100% + 6px);
    left: 50%;
    transform: translateX(-50%);
    z-index: 30;
    padding: 0.25rem 0.5rem;
    background: var(--surface-raised);
    color: var(--text);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    font-size: 0.75rem;
    font-weight: 400;
    letter-spacing: 0;
    text-transform: none;
    white-space: nowrap;
    pointer-events: none;
    opacity: 0;
    transition: opacity 0.12s 0.25s;
  }

  .only[data-tip]:hover::after,
  .only[data-tip]:focus-visible::after {
    opacity: 1;
  }

  .menu {
    position: absolute;
    left: 0;
    right: 0;
    top: calc(100% + 0.35rem);
    z-index: 30;
    max-height: min(18rem, 50vh);
    overflow: auto;
    padding: 0.35rem;
    background: var(--surface-raised);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-lg);
    box-shadow: 0 10px 28px rgb(0 0 0 / 0.5);
  }

  .count {
    margin: 0;
    padding: 0.2rem 0.45rem 0.35rem;
    font-size: 0.75rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-muted);
  }

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.1rem;
  }

  .hit {
    display: grid;
    width: 100%;
    text-align: left;
    background: transparent;
    border-color: transparent;
    padding: 0.35rem 0.5rem;
    line-height: 1.25;
  }

  .hit:hover:not(:disabled) {
    background: var(--surface);
    border-color: transparent;
    color: var(--text);
  }

  .hit[aria-current='true'] {
    background: var(--surface);
    border-color: transparent;
    color: var(--accent);
  }

  .name {
    overflow-wrap: anywhere;
  }

  .meta {
    color: var(--text-muted);
    font-family: var(--font-mono);
    font-size: 0.75rem;
    overflow-wrap: anywhere;
  }

  .hit[aria-current='true'] .meta {
    color: var(--accent);
  }
</style>
