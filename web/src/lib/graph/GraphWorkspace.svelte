<script lang="ts">
  import { onDestroy, untrack, type Snippet } from 'svelte';
  import type { Attachment } from 'svelte/attachments';

  import ClipboardPaste from '@lucide/svelte/icons/clipboard-paste';
  import Copy from '@lucide/svelte/icons/copy';
  import LayoutGrid from '@lucide/svelte/icons/layout-grid';
  import List from '@lucide/svelte/icons/list';
  import PanelLeft from '@lucide/svelte/icons/panel-left';
  import PanelRight from '@lucide/svelte/icons/panel-right';
  import Redo2 from '@lucide/svelte/icons/redo-2';
  import Save from '@lucide/svelte/icons/save';
  import Scan from '@lucide/svelte/icons/scan';
  import Search from '@lucide/svelte/icons/search';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import Undo2 from '@lucide/svelte/icons/undo-2';
  import WandSparkles from '@lucide/svelte/icons/wand-sparkles';
  import X from '@lucide/svelte/icons/x';
  import ZoomIn from '@lucide/svelte/icons/zoom-in';
  import ZoomOut from '@lucide/svelte/icons/zoom-out';

  import type { ApiClient } from '../api';
  import type { ConfigStore } from '../configStore.svelte';
  import { notify } from '../notify.svelte';
  import type { StatusStore } from '../status';
  import type { ControlOption } from '../settings/types';
  import type { DeviceContext } from './devices';
  import { activeGraphId } from './active';
  import { GraphEditor } from './editor.svelte';
  import GraphCanvas from './GraphCanvas.svelte';
  import Inspector from './Inspector.svelte';
  import { GraphLive } from './live.svelte';
  import { setTitle, type GraphModel } from './model';
  import NodeList from './NodeList.svelte';
  import SignalTrace from './SignalTrace.svelte';
  import ViewFilter from './ViewFilter.svelte';
  import Palette from './Palette.svelte';
  import { fillViewport } from './viewport';
  import { loadUiState, patchUiState, wiringModeFallback } from '../uiState';

  interface Props {
    api: ApiClient;
    store: ConfigStore;
    status: StatusStore;
    graphId: string;
    controls?: readonly ControlOption[];
    devices?: DeviceContext | null;
    /** The draft is gone (a graph that was never saved): leave the editor. */
    onClosed?: () => void;
    /** Node to select once the graph shows (a link from the devices tab). */
    focusNode?: string | null;
    /** Compiled standard graph, used until a stored `graphs.standard` exists. */
    fallback?: GraphModel | null;
    /** First save of a new standard graph needs an explanation. */
    explainFirstSave?: boolean;
    extra?: Snippet<[string | null]>;
    ownsParams?: (node: string) => boolean;
  }

  let {
    api,
    store,
    status,
    graphId,
    controls = [],
    devices = null,
    onClosed,
    focusNode = null,
    fallback = null,
    explainFirstSave = false,
    extra,
    ownsParams,
  }: Props = $props();

  const editor = new GraphEditor({
    graphId: () => graphId,
    model: () => store.wiring.model(graphId) ?? fallback,
    catalog: () => store.graphCatalog,
    edit: (change) => {
      if (store.wiring.model(graphId) === null && fallback) store.wiring.seed(graphId, fallback);
      store.wiring.edit(graphId, change);
    },
    error: () => {
      const error = store.wiringError;
      return error && error.graph === graphId ? error : null;
    },
    devices: () => devices,
  });

  // The session lives as long as this component; a different graph remounts it (`{#key}`).
  const live = untrack(() => new GraphLive(api, status));
  const savedWiring = untrack(() => loadUiState().wiring);

  let mode = $state<'canvas' | 'list'>(wiringModeFallback());
  /** Palette and inspector can be folded away to give the canvas the width. */
  let showPalette = $state(savedWiring?.showPalette ?? true);
  let showInspector = $state(savedWiring?.showInspector ?? true);
  let uiHydrated = $state(false);
  let search = $state('');
  let found = $state<number | null>(null);
  let saving = $state(false);
  let saved = $state(false);

  const model = $derived(editor.model);
  const stored = $derived(store.wiring.storedModel(graphId));
  const dirty = $derived(store.wiring.dirty(graphId));
  const isNew = $derived(store.wiring.isNew(graphId));
  const blocked = $derived(editor.invalidParams);
  const canSave = $derived(dirty && blocked.length === 0 && !saving && !store.conflict);
  const isActive = $derived(activeGraphId(store.config) === graphId);
  const canWatch = $derived(isActive && (stored !== null || fallback !== null));
  let asking = $state(false);

  // Live values only for the active graph; a graph that was never saved has none.
  $effect(() => {
    if (canWatch && store.graphCatalog) {
      untrack(() => void live.start(graphId));
      return () => live.stop();
    }
    live.stop();
  });

  $effect(() => {
    const err = live.error;
    const id = graphId;
    if (!canWatch) return;
    untrack(() => {
      if (err) {
        notify.error({ key: `live:${id}`, title: 'Live-Werte nicht verfügbar', text: err });
      } else {
        notify.clearKey(`live:${id}`);
      }
    });
  });

  // A link from the devices tab names the node to show.
  let shownNode: string | null = null;
  $effect(() => {
    const wanted = focusNode;
    if (!wanted || wanted === shownNode || !model || !(wanted in model.nodes)) return;
    shownNode = wanted;
    untrack(() => {
      editor.select([wanted]);
      editor.centerOn(wanted);
    });
  });

  $effect(() => {
    if (uiHydrated || !model) return;
    untrack(() => {
      const saved = loadUiState().wiring;
      if (saved) {
        if ((saved.deviceFilters?.length ?? 0) > 0 || (saved.functionFilters?.length ?? 0) > 0) {
          editor.restoreFilters(saved.deviceFilters ?? [], saved.functionFilters ?? []);
        }
        if (!focusNode && saved.node && saved.node in model.nodes) {
          editor.select([saved.node]);
        }
      }
      uiHydrated = true;
    });
  });

  $effect(() => {
    if (!uiHydrated) return;
    const snapshot = {
      mode,
      showPalette,
      showInspector,
      deviceFilters: [...editor.deviceFilters],
      functionFilters: [...editor.functionFilters],
      node: editor.focused,
    };
    untrack(() => patchUiState({ wiring: snapshot }));
  });

  // Whatever the daemon or another client changed under an open draft may remove nodes.
  $effect(() => {
    void model;
    untrack(() => editor.pruneSelection());
  });

  onDestroy(() => live.stop());

  async function save(): Promise<void> {
    if (explainFirstSave && isNew) {
      asking = true;
      return;
    }
    await commitSave();
  }

  async function commitSave(): Promise<void> {
    saving = true;
    saved = false;
    asking = false;
    try {
      await store.saveWiring([graphId]);
      saved = true;
      editor.notice = null;
      notify.success({ title: 'Gespeichert', text: `Graph „${model?.title || graphId}“ gespeichert.` });
    } catch {
      // `store.error` and the field error mark where it went wrong.
    } finally {
      saving = false;
    }
  }

  function discard(): void {
    store.wiring.discard([graphId]);
    saved = false;
    editor.clearSelection();
    if (isNew) onClosed?.();
  }

  function undo(): void {
    store.wiring.undo(graphId);
    editor.pruneSelection();
  }

  function redo(): void {
    store.wiring.redo(graphId);
    editor.pruneSelection();
  }

  function commitTitle(value: string): void {
    if (value !== model?.title) store.wiring.edit(graphId, (current) => setTitle(current, value));
  }

  function runSearch(): void {
    found = editor.showMatches(search);
  }

  let root: HTMLElement | null = null;

  /** Nur direkt nach „Neuer Graph“ oder „Duplizieren“, nicht beim Öffnen der Seite. */
  const focusTitle: Attachment<HTMLInputElement> = (element) => {
    if (!untrack(() => store.wiring.takeTitleFocus(graphId))) return;
    element.focus();
    element.select();
  };

  const hold: Attachment<HTMLElement> = (element) => {
    root = element;
    return () => {
      root = null;
    };
  };

  function onKeydown(event: KeyboardEvent): void {
    if (!root?.contains(document.activeElement)) return;
    const target = event.target as HTMLElement | null;
    if (target && ['INPUT', 'SELECT', 'TEXTAREA'].includes(target.tagName)) return;
    if (!(event.ctrlKey || event.metaKey)) return;
    const key = event.key.toLowerCase();
    if (key === 'z') {
      event.preventDefault();
      if (event.shiftKey) redo();
      else undo();
    } else if (key === 'y') {
      event.preventDefault();
      redo();
    } else if (key === 's') {
      event.preventDefault();
      if (canSave) void save();
    }
  }
</script>

<svelte:window onkeydown={onKeydown} />

<section class="workspace" {@attach hold} data-testid="wiring-workspace">
  <header class="toolbar">
    <label class="title">
      <span class="visually-hidden">Titel des Graphen</span>
      <input
        type="text"
        value={model?.title ?? ''}
        placeholder={graphId}
        title={`Titel des Graphen (Kennung: ${graphId})`}
        autocomplete="off"
        {@attach focusTitle}
        onchange={(event) => commitTitle(event.currentTarget.value)}
      />
    </label>

    <div class="group" role="group" aria-label="Bearbeiten">
      <button type="button" class="icon only" disabled={!store.wiring.canUndo(graphId)} onclick={undo} aria-label="Rückgängig" data-tip="Rückgängig">
        <Undo2 size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" disabled={!store.wiring.canRedo(graphId)} onclick={redo} aria-label="Wiederholen" data-tip="Wiederholen">
        <Redo2 size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" disabled={editor.selection.length === 0} onclick={() => editor.copy()} aria-label="Kopieren" data-tip="Kopieren">
        <Copy size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" disabled={editor.clip === null} onclick={() => editor.paste()} aria-label="Einfügen" data-tip="Einfügen">
        <ClipboardPaste size={16} aria-hidden="true" />
      </button>
      <button
        type="button"
        class="icon only"
        disabled={editor.selection.length === 0 && editor.selectedWire === null}
        onclick={() => editor.removeSelection()}
        aria-label="Löschen"
        data-tip="Löschen"
      >
        <Trash2 size={16} aria-hidden="true" />
      </button>
    </div>

    <div class="group" role="group" aria-label="Ansicht">
      <button type="button" class="icon only" aria-pressed={mode === 'canvas'} onclick={() => (mode = 'canvas')} aria-label="Fläche" data-tip="Fläche">
        <LayoutGrid size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" aria-pressed={mode === 'list'} onclick={() => (mode = 'list')} aria-label="Liste" data-tip="Liste">
        <List size={16} aria-hidden="true" />
      </button>
      <button
        type="button"
        class="icon only"
        aria-pressed={showPalette}
        data-testid="palette-toggle"
        onclick={() => (showPalette = !showPalette)}
        aria-label="Palette"
        data-tip="Palette"
      >
        <PanelLeft size={16} aria-hidden="true" />
      </button>
      <button
        type="button"
        class="icon only"
        aria-pressed={showInspector}
        onclick={() => (showInspector = !showInspector)}
        aria-label="Inspektor"
        data-tip="Inspektor"
      >
        <PanelRight size={16} aria-hidden="true" />
      </button>
      {#if mode === 'canvas'}
        <button type="button" class="icon only" aria-label="Verkleinern" data-tip="Verkleinern" onclick={() => editor.zoomBy(1 / 1.2)}>
          <ZoomOut size={16} aria-hidden="true" />
        </button>
        <button type="button" class="icon only" aria-label="Vergrößern" data-tip="Vergrößern" onclick={() => editor.zoomBy(1.2)}>
          <ZoomIn size={16} aria-hidden="true" />
        </button>
        <button type="button" class="icon only" onclick={() => editor.fit()} aria-label="Einpassen" data-tip="Einpassen">
          <Scan size={16} aria-hidden="true" />
        </button>
        <button
          type="button"
          class="icon only"
          disabled={!model || Object.keys(model.nodes).length === 0}
          onclick={() => editor.arrangeAll()}
          aria-label="Anordnen"
          data-tip="Alle Knoten neu anordnen, ohne Überlappung"
        >
          <WandSparkles size={16} aria-hidden="true" />
        </button>
      {/if}
    </div>


    <form
      class="search"
      role="search"
      onsubmit={(event) => {
        event.preventDefault();
        runSearch();
      }}
    >
      <input
        type="search"
        placeholder="Knoten suchen"
        aria-label="Knoten im Graphen suchen"
        bind:value={search}
        autocomplete="off"
      />
      <button type="submit" class="icon only" aria-label="Suchen" data-tip="Suchen">
        <Search size={16} aria-hidden="true" />
      </button>
      {#if found !== null}
        <span class="muted" role="status">{found === 0 ? 'Nichts gefunden' : `${found} gefunden`}</span>
      {/if}
    </form>

    <div class="group save" role="group" aria-label="Speichern">
      {#if dirty}<span class="badge">Ungespeichert</span>{:else if saved}<span class="muted" role="status">Gespeichert</span>{/if}
      <button type="button" class="primary icon only" disabled={!canSave} onclick={() => void save()} aria-label="Speichern" data-tip="Speichern">
        <Save size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" disabled={!dirty} onclick={discard} aria-label="Verwerfen" data-tip="Verwerfen">
        <X size={16} aria-hidden="true" />
      </button>
    </div>
  </header>

  <ViewFilter
    devices={editor.deviceChips}
    selectedDevices={editor.deviceFilters}
    functions={editor.functionChoices}
    selectedFunctions={editor.functionFilters}
    active={editor.filterActive}
    onToggleDevice={(name) => editor.toggleDeviceFilter(name)}
    onClearDevices={() => editor.clearDeviceFilters()}
    onToggleFunction={(id) => editor.toggleFunctionFilter(id)}
    onToggleGroup={(title) => editor.toggleFunctionGroup(title)}
    onClearFunctions={() => editor.clearFunctionFilters()}
    {editor}
    {controls}
  />

  {#if blocked.length}
    <p class="blocked" role="status" data-testid="save-blocked">
      Speichern gesperrt: {blocked.map((item) => `${item.node} · ${item.label} ${item.message}`).join('; ')}
    </p>
  {/if}

  {#if editor.pendingReplace}
    {@const pending = editor.pendingReplace}
    <div class="replace" role="alertdialog" aria-label="Leitung ersetzen" data-testid="replace-prompt">
      <p>
        Der Eingang <code>{pending.target.node}.{pending.target.port}</code> ist schon mit
        <code>{pending.replaces}</code> verbunden. Die alte Leitung ersetzen?
      </p>
      <button type="button" onclick={() => editor.confirmReplace()}>Ersetzen</button>
      <button type="button" onclick={() => editor.cancelReplace()}>Abbrechen</button>
    </div>
  {/if}

  {#if editor.notice}
    <p class="notice" role="status" data-testid="wiring-notice">{editor.notice}</p>
  {/if}

  {#if asking}
    <div class="ask" role="alertdialog" aria-label="Standard-Graph speichern" data-testid="takeover-prompt">
      <p>
        Dieser Graph ersetzt die Standard-Logik. Die einfachen Felder der Geräteseite (Toggle-Tasten,
        LEDs, Bank-Umschaltung) wirken dann nicht mehr.
      </p>
      <div class="buttons">
        <button type="button" class="primary" disabled={saving} onclick={() => void commitSave()}>
          Speichern
        </button>
        <button type="button" disabled={saving} onclick={() => (asking = false)}>Abbrechen</button>
      </div>
    </div>
  {/if}

  {#if canWatch}
    <p class="live" role="status" data-testid="live-state">
      {#if live.error || live.stale}
        Live-Werte veraltet
      {:else}
        Live-Werte aktiv{dirty ? ' (für den gespeicherten Stand)' : ''}.
      {/if}
    </p>
  {:else if !isNew && !isActive}
    <p class="live" role="status" data-testid="live-state">Live-Werte nur für den aktiven Graphen.</p>
  {/if}

  {#if !store.graphCatalog}
    <p class="muted">
      {store.graphCatalogError ? 'Knotenkatalog nicht verfügbar.' : 'Lade Knotenkatalog …'}
    </p>
  {:else}
    <div
      class={{ panes: true, 'no-palette': !showPalette, 'no-inspector': !showInspector }}
      {@attach fillViewport}
    >
      {#if showPalette}
        <aside class="side">
          <Palette {editor} />
        </aside>
      {/if}
      <div class="main">
        <div class="stage">
          {#if mode === 'canvas'}
            <GraphCanvas {editor} live={canWatch ? live : null} />
          {:else}
            <NodeList {editor} />
          {/if}
        </div>
        {#if canWatch}
          <SignalTrace {live} {editor} />
        {/if}
      </div>
      {#if showInspector}
        <aside class="side inspector-side">
          <Inspector
            {editor}
            {store}
            {stored}
            {controls}
            live={canWatch ? live : null}
            {extra}
            {ownsParams}
          />
        </aside>
      {/if}
    </div>
  {/if}
</section>

<style>
  .workspace {
    display: grid;
    gap: 0.6rem;
    min-width: 0;
    container-type: inline-size;
    container-name: workspace;
  }

  .toolbar {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem 1rem;
    align-items: center;
    min-width: 0;
    padding: 0.2rem;
  }

  .title {
    flex: 1 1 12rem;
    min-width: 0;
    max-width: 22rem;
  }

  .title input {
    width: 100%;
    min-width: 0;
    font-weight: 600;
  }

  .title input:focus-visible {
    outline-offset: -2px;
  }

  .group {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
    align-items: center;
    min-width: 0;
  }

  .icon {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
  }

  .icon.only {
    padding-inline: 0.5rem;
  }

  .toolbar button[data-tip] {
    position: relative;
  }

  .toolbar button[data-tip]::after {
    content: attr(data-tip);
    position: absolute;
    top: calc(100% + 6px);
    left: 50%;
    transform: translateX(-50%);
    z-index: 30;
    padding: 0.25rem 0.5rem;
    background: var(--surface-raised, var(--surface));
    color: var(--text);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    font-size: 0.75rem;
    font-weight: 400;
    white-space: nowrap;
    pointer-events: none;
    opacity: 0;
    transition: opacity 0.12s 0.25s;
  }

  .toolbar button[data-tip]:hover::after,
  .toolbar button[data-tip]:focus-visible::after {
    opacity: 1;
  }

  .toolbar button[data-tip]:disabled::after {
    opacity: 0;
  }

  .save button[data-tip]::after {
    left: auto;
    right: 0;
    transform: none;
  }

  .group button[aria-pressed='true'] {
    border-color: var(--accent);
    color: var(--accent);
  }

  .save {
    margin-left: auto;
  }

  @media (max-width: 1400px) {
    .save {
      flex: 1 0 100%;
      margin-left: 0;
      justify-content: flex-end;
    }
  }

  .search {
    display: flex;
    gap: 0.6rem;
    align-items: center;
    flex: 1 1 10rem;
    min-width: 0;
    max-width: 18rem;
  }

  .search input {
    min-width: 0;
    width: 100%;
  }

  .badge {
    font-size: 0.7rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--accent);
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    padding: 0 0.35rem;
  }

  .primary:not(:disabled) {
    background: var(--accent);
    color: var(--on-accent);
  }

  .panes {
    display: grid;
    grid-template-columns: 16rem minmax(0, 1fr) 17rem;
    gap: 0.75rem;
    align-items: stretch;
    min-width: 0;
  }

  .panes.no-palette {
    grid-template-columns: minmax(0, 1fr) 17rem;
  }

  .panes.no-inspector {
    grid-template-columns: 16rem minmax(0, 1fr);
  }

  .panes.no-palette.no-inspector {
    grid-template-columns: minmax(0, 1fr);
  }

  .main {
    min-width: 0;
    height: var(--canvas-height, 34rem);
    display: grid;
    grid-template-rows: minmax(0, 1fr) auto;
    gap: 0.35rem;
  }

  .stage {
    min-height: 0;
    min-width: 0;
    height: 100%;
    overflow: auto;
  }

  .side {
    min-width: 0;
    max-height: var(--canvas-height, 34rem);
    overflow-x: hidden;
    overflow-y: auto;
  }

  .blocked,
  .notice {
    margin: 0;
    font-size: 0.85rem;
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .blocked {
    color: var(--warning);
  }

  .live {
    margin: 0;
    font-size: 0.8rem;
    line-height: 1.3;
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .replace {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    align-items: center;
    padding: 0.5rem 0.75rem;
    border: 1px solid var(--warning);
    border-radius: var(--radius);
    min-width: 0;
  }

  .replace p {
    margin: 0;
    flex: 1 1 12rem;
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .ask {
    display: grid;
    gap: 0.5rem;
    padding: 0.6rem 0.8rem;
    border: 1px solid var(--warning);
    border-radius: var(--radius);
  }

  .ask p {
    margin: 0;
  }

  .buttons {
    display: flex;
    gap: 0.5rem;
  }

  @container workspace (max-width: 70rem) {
    .panes,
    .panes.no-inspector {
      grid-template-columns: 16rem minmax(0, 1fr);
    }

    .panes.no-palette,
    .panes.no-palette.no-inspector {
      grid-template-columns: minmax(0, 1fr);
    }

    .panes .inspector-side {
      grid-column: 1 / -1;
      max-height: min(22rem, var(--canvas-height, 34rem));
    }
  }

  @container workspace (max-width: 40rem) {
    .panes,
    .panes.no-palette,
    .panes.no-inspector,
    .panes.no-palette.no-inspector {
      grid-template-columns: minmax(0, 1fr);
    }

    .main {
      order: -1;
      height: auto;
      min-height: 20rem;
    }

    .side {
      max-height: 22rem;
    }
  }

  @media (max-width: 1100px) {
    .panes,
    .panes.no-inspector {
      grid-template-columns: 16rem minmax(0, 1fr);
    }

    .panes.no-palette,
    .panes.no-palette.no-inspector {
      grid-template-columns: minmax(0, 1fr);
    }

    .panes .inspector-side {
      grid-column: 1 / -1;
      max-height: min(22rem, var(--canvas-height, 34rem));
    }
  }

  @media (max-width: 820px) {
    .panes,
    .panes.no-palette,
    .panes.no-inspector,
    .panes.no-palette.no-inspector {
      grid-template-columns: minmax(0, 1fr);
    }

    .main {
      order: -1;
      height: auto;
      min-height: 20rem;
    }

    .side {
      max-height: 22rem;
    }
  }

  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
</style>
