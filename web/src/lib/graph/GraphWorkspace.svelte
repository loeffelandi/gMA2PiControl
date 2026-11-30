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
  import RefreshCw from '@lucide/svelte/icons/refresh-cw';
  import Save from '@lucide/svelte/icons/save';
  import Scan from '@lucide/svelte/icons/scan';
  import Trash2 from '@lucide/svelte/icons/trash-2';
  import Undo2 from '@lucide/svelte/icons/undo-2';
  import WandSparkles from '@lucide/svelte/icons/wand-sparkles';
  import X from '@lucide/svelte/icons/x';
  import ZoomIn from '@lucide/svelte/icons/zoom-in';
  import ZoomOut from '@lucide/svelte/icons/zoom-out';

  import type { ApiClient } from '../api';
  import type { ConfigStore } from '../configStore.svelte';
  import { t, tFill } from '../locale.svelte';
  import { displayGraphTitle } from './titles';
  import { notify } from '../notify.svelte';
  import type { StatusStore } from '../status';
  import type { ControlOption } from '../settings/types';
  import type { DeviceContext } from './devices';
  import { activeGraphId } from './active';
  import { wireReason } from './check';
  import { GraphEditor } from './editor.svelte';
  import {
    createPresenceQueue,
    foreignSessions,
    presenceId,
    presenceMarks,
    presenceName,
    setPresenceName,
    type PresenceBody,
  } from './presence';
  import GraphCanvas from './GraphCanvas.svelte';
  import Inspector from './Inspector.svelte';
  import { GraphLive } from './live.svelte';
  import { setTitle, type GraphModel } from './model';
  import NodeList from './NodeList.svelte';
  import SignalTrace from './SignalTrace.svelte';
  import ViewFilter from './ViewFilter.svelte';
  import NodeSearch from './NodeSearch.svelte';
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
  let saving = $state(false);
  let saved = $state(false);

  const model = $derived(editor.model);
  const stored = $derived(store.wiring.storedModel(graphId));
  const dirty = $derived(store.wiring.dirty(graphId));
  const isNew = $derived(store.wiring.isNew(graphId));
  const blocked = $derived(editor.invalidParams);
  const canSave = $derived(
    dirty && blocked.length === 0 && !saving && !store.conflict && !store.canvasQuestion?.[graphId],
  );
  const selfId = presenceId();
  let myName = $state(presenceName());
  const others = $derived(foreignSessions(status.state.wiringSessions, graphId, selfId));
  const marks = $derived(
    presenceMarks(status.state.wiringSessions, graphId, selfId, (id) => editor.passesFilter(id)),
  );
  let seenFrame = 0;
  let seenGeneration: number | null = null;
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
        notify.error({ key: `live:${id}`, title: t('Live-Werte nicht verfügbar'), text: err });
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

  const postPresence = createPresenceQueue((body) => api.wiringPresence(body));

  $effect(() => {
    const id = graphId;
    const timer = setInterval(() => {
      untrack(() => postPresence(currentBody(id)));
    }, 5000);
    untrack(() => postPresence(currentBody(id)));
    return () => {
      clearInterval(timer);
      postPresence({ id: selfId, name: presenceName(), graph: '', touch: null, written: [] });
    };
  });

  $effect(() => {
    const name = myName;
    const id = graphId;
    const touch = editor.focused
      ? { kind: 'node' as const, id: editor.focused }
      : editor.selectedWire
        ? { kind: 'wire' as const, id: editor.selectedWire }
        : null;
    untrack(() => postPresence({ id: selfId, name, graph: id, touch, written: touch ? [touch] : [] }));
  });

  $effect(() => {
    const frame = store.canvasFrame;
    if (!frame || !frame.graphs.includes(graphId) || frame.token === seenFrame) return;
    const token = frame.token;
    untrack(() => {
      seenFrame = token;
      editor.sealFilter();
      if (editor.filterActive) editor.fitBlocks();
      else editor.fit();
    });
  });

  $effect(() => {
    const generation = store.generation;
    const asking = Boolean(store.canvasQuestion?.[graphId]);
    const dirtyNow = store.wiring.dirty(graphId);
    if (generation === null || asking || dirtyNow) return;
    untrack(() => {
      if (seenGeneration === null) {
        seenGeneration = generation;
        return;
      }
      if (seenGeneration === generation) return;
      seenGeneration = generation;
      editor.sealFilter();
      if (!editor.filterActive) editor.fit();
    });
  });

  function currentBody(id: string): PresenceBody {
    const touch = editor.focused
      ? { kind: 'node' as const, id: editor.focused }
      : editor.selectedWire
        ? { kind: 'wire' as const, id: editor.selectedWire }
        : null;
    return { id: selfId, name: myName, graph: id, touch, written: touch ? [touch] : [] };
  }

  function rename(value: string): void {
    setPresenceName(value);
    myName = presenceName();
  }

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
      notify.success({
        title: 'Gespeichert',
        text: tFill('Graph „{title}“ gespeichert.', {
          title: displayGraphTitle(model?.title || graphId),
        }),
      });
    } catch {
      // `store.error` and the field error mark where it went wrong.
    } finally {
      saving = false;
    }
  }

  function discard(): void {
    store.discardCanvas(graphId);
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
    const stored = model?.title ?? '';
    if (value === displayGraphTitle(stored) || value === stored) return;
    store.wiring.edit(graphId, (current) => setTitle(current, value));
  }

  function noticeText(notice: string): string {
    const copied = /^(\d+) Knoten kopiert$/.exec(notice);
    if (copied) return tFill('{count} Knoten kopiert', { count: copied[1] });
    const dropped = /^Leitungen entfernt, weil die Ports nicht mehr passen: (.+)$/.exec(notice);
    if (dropped) {
      return tFill('Leitungen entfernt, weil die Ports nicht mehr passen: {ports}', { ports: dropped[1] });
    }
    return wireReason(notice);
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
  function holes(german: string, first: string, second: string): [string, string, string] {
    const [before, rest = ''] = tFill(german, { [first]: '\u0000', [second]: '\u0001' }).split('\u0000');
    const [middle, after = ''] = rest.split('\u0001');
    return [before, middle, after];
  }
</script>

<svelte:window onkeydown={onKeydown} />

<section class="workspace" {@attach hold} data-testid="wiring-workspace">
  <header class="toolbar">
    <label class="title">
      <span class="visually-hidden">{t('Titel des Graphen')}</span>
      <input
        type="text"
        value={displayGraphTitle(model?.title ?? '')}
        placeholder={graphId}
        title={tFill('Titel des Graphen (Kennung: {id})', { id: graphId })}
        autocomplete="off"
        {@attach focusTitle}
        onchange={(event) => commitTitle(event.currentTarget.value)}
      />
    </label>

    <div class="group" role="group" aria-label={t('Bearbeiten')}>
      <button type="button" class="icon only" disabled={!store.wiring.canUndo(graphId)} onclick={undo} aria-label={t('Rückgängig')} data-tip={t('Rückgängig')}>
        <Undo2 size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" disabled={!store.wiring.canRedo(graphId)} onclick={redo} aria-label={t('Wiederholen')} data-tip={t('Wiederholen')}>
        <Redo2 size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" disabled={editor.selection.length === 0} onclick={() => editor.copy()} aria-label={t('Kopieren')} data-tip={t('Kopieren')}>
        <Copy size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" disabled={editor.clip === null} onclick={() => editor.paste()} aria-label={t('Einfügen')} data-tip={t('Einfügen')}>
        <ClipboardPaste size={16} aria-hidden="true" />
      </button>
      <button
        type="button"
        class="icon only"
        disabled={editor.selection.length === 0 && editor.selectedWire === null}
        onclick={() => editor.removeSelection()}
        aria-label={t('Löschen')}
        data-tip={t('Löschen')}
      >
        <Trash2 size={16} aria-hidden="true" />
      </button>
    </div>

    <div class="group" role="group" aria-label={t('Ansicht')}>
      <button type="button" class="icon only" aria-pressed={mode === 'canvas'} onclick={() => (mode = 'canvas')} aria-label={t('Fläche')} data-tip={t('Fläche')}>
        <LayoutGrid size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" aria-pressed={mode === 'list'} onclick={() => (mode = 'list')} aria-label={t('Liste')} data-tip={t('Liste')}>
        <List size={16} aria-hidden="true" />
      </button>
      <button
        type="button"
        class="icon only"
        aria-pressed={showPalette}
        data-testid="palette-toggle"
        onclick={() => (showPalette = !showPalette)}
        aria-label={t('Palette')}
        data-tip={t('Palette')}
      >
        <PanelLeft size={16} aria-hidden="true" />
      </button>
      <button
        type="button"
        class="icon only"
        aria-pressed={showInspector}
        onclick={() => (showInspector = !showInspector)}
        aria-label={t('Inspektor')}
        data-tip={t('Inspektor')}
      >
        <PanelRight size={16} aria-hidden="true" />
      </button>
      {#if mode === 'canvas'}
        <button type="button" class="icon only" aria-label={t('Verkleinern')} data-tip={t('Verkleinern')} onclick={() => editor.zoomBy(1 / 1.2)}>
          <ZoomOut size={16} aria-hidden="true" />
        </button>
        <button type="button" class="icon only" aria-label={t('Vergrößern')} data-tip={t('Vergrößern')} onclick={() => editor.zoomBy(1.2)}>
          <ZoomIn size={16} aria-hidden="true" />
        </button>
      <button type="button" class="icon only" onclick={() => editor.fit()} aria-label={t('Einpassen')} data-tip={t('Einpassen')}>
          <Scan size={16} aria-hidden="true" />
        </button>
        <button
          type="button"
          class="icon only"
          data-testid="canvas-reload"
          onclick={() => void store.reloadCanvas(graphId)}
          aria-label={t('Fläche neu laden')}
          data-tip={t('Fläche neu laden')}
        >
          <RefreshCw size={16} aria-hidden="true" />
        </button>
        <button
          type="button"
          class="icon only"
          disabled={!model || Object.keys(model.nodes).length === 0}
          onclick={() => editor.arrangeAll()}
          aria-label={t('Anordnen')}
          data-tip={t('Alle Knoten neu anordnen, ohne Überlappung')}
        >
          <WandSparkles size={16} aria-hidden="true" />
        </button>
      {/if}
    </div>


    <NodeSearch {editor} />

    <label class="presence-name">
      <span class="muted">{t('Dein Name')}</span>
      <input value={myName} aria-label={t('Dein Name')} onchange={(event) => rename(event.currentTarget.value)} />
    </label>
    {#if others.length}
      <ul class="presence" data-testid="wiring-presence">
        {#each others as session (session.id)}
          <li style:color={session.color}>{session.name}</li>
        {/each}
      </ul>
    {/if}

    <div class="group save" role="group" aria-label={t('Speichern')}>
      {#if dirty}<span class="badge">{t('Ungespeichert')}</span>{:else if saved}<span class="muted" role="status">{t('Gespeichert')}</span>{/if}
      <button type="button" class="primary icon only" disabled={!canSave} onclick={() => void save()} aria-label={t('Speichern')} data-tip={t('Speichern')}>
        <Save size={16} aria-hidden="true" />
      </button>
      <button type="button" class="icon only" disabled={!dirty} onclick={discard} aria-label={t('Verwerfen')} data-tip={t('Verwerfen')}>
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
      {t('Speichern gesperrt:')} {blocked.map((item) => `${item.node} · ${item.label} ${item.message}`).join('; ')}
    </p>
  {/if}

  {#if editor.pendingReplace}
    {@const pending = editor.pendingReplace}
    <div class="replace" role="alertdialog" aria-label={t('Leitung ersetzen')} data-testid="replace-prompt">
      <p>
        {holes('Der Eingang {input} ist schon mit {wire} verbunden. Die alte Leitung ersetzen?', 'input', 'wire')[0]}<code>{pending.target.node}.{pending.target.port}</code>{holes('Der Eingang {input} ist schon mit {wire} verbunden. Die alte Leitung ersetzen?', 'input', 'wire')[1]}<code>{pending.replaces}</code>{holes('Der Eingang {input} ist schon mit {wire} verbunden. Die alte Leitung ersetzen?', 'input', 'wire')[2]}
      </p>
      <button type="button" onclick={() => editor.confirmReplace()}>{t('Ersetzen')}</button>
      <button type="button" onclick={() => editor.cancelReplace()}>{t('Abbrechen')}</button>
    </div>
  {/if}

  {#if editor.notice}
    <p class="notice" role="status" data-testid="wiring-notice">{noticeText(editor.notice)}</p>
  {/if}

  {#if asking}
    <div class="ask" role="alertdialog" aria-label={t('Standard-Graph speichern')} data-testid="takeover-prompt">
      <p>
        {t('Dieser Graph ersetzt die Standard-Logik. Die einfachen Felder der Geräteseite (Toggle-Tasten, LEDs, Bank-Umschaltung) wirken dann nicht mehr.')}
      </p>
      <div class="buttons">
        <button type="button" class="primary" disabled={saving} onclick={() => void commitSave()}>
          {t('Speichern')}
        </button>
        <button type="button" disabled={saving} onclick={() => (asking = false)}>{t('Abbrechen')}</button>
      </div>
    </div>
  {/if}

  {#if canWatch}
    <p class="live" role="status" data-testid="live-state">
      {#if live.error || live.stale}
        {t('Live-Werte veraltet')}
      {:else}
        {t('Live-Werte aktiv')}{dirty ? t(' (für den gespeicherten Stand)') : ''}.
      {/if}
    </p>
  {:else if !isNew && !isActive}
    <p class="live" role="status" data-testid="live-state">{t('Live-Werte nur für den aktiven Graphen.')}</p>
  {/if}

  {#if !store.graphCatalog}
    <p class="muted">
      {store.graphCatalogError ? t('Knotenkatalog nicht verfügbar.') : t('Lade Knotenkatalog …')}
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
            <GraphCanvas {editor} {marks} live={canWatch ? live : null} />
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

  .presence-name {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    min-width: 0;
  }

  .presence-name input {
    width: 8rem;
    min-width: 0;
  }

  .presence {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: 0.85rem;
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
