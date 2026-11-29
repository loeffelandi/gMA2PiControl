<script lang="ts">
  import CopyPlus from '@lucide/svelte/icons/copy-plus';
  import LayoutGrid from '@lucide/svelte/icons/layout-grid';
  import List from '@lucide/svelte/icons/list';
  import Lock from '@lucide/svelte/icons/lock';
  import { onMount } from 'svelte';

  import { ApiError, type ApiClient, type GraphStandard } from '../api';
  import type { ConfigStore } from '../configStore.svelte';
  import type { ControlOption } from '../settings/types';
  import { GraphEditor } from './editor.svelte';
  import GraphCanvas from './GraphCanvas.svelte';
  import Inspector from './Inspector.svelte';
  import type { DeviceContext } from './devices';
  import { arrange } from './layout';
  import { fromRaw, moveNodes, toRaw, uniqueId, type GraphModel } from './model';
  import NodeList from './NodeList.svelte';
  import { fillViewport } from './viewport';

  interface Props {
    api: ApiClient;
    store: ConfigStore;
    controls?: readonly ControlOption[];
    devices?: DeviceContext | null;
    /** The standard scenarios were taken over as this graph. */
    onTaken: (id: string) => void;
  }

  let { api, store, controls = [], devices = null, onTaken }: Props = $props();

  let standard = $state.raw<GraphStandard | null>(null);
  let loadError = $state<string | null>(null);
  let asking = $state(false);
  let busy = $state(false);
  let failure = $state<string | null>(null);
  let mode = $state<'canvas' | 'list'>('canvas');

  // The daemon only sketches positions; the view lays the graph out so nothing overlaps.
  const model = $derived.by((): GraphModel | null => {
    if (!standard) return null;
    const raw = fromRaw(standard.graph);
    return store.graphCatalog ? moveNodes(raw, arrange(raw, store.graphCatalog)) : raw;
  });
  const on = $derived(
    (store.config as { graph?: { standard_scenarios?: string } } | null)?.graph?.standard_scenarios !==
      'off',
  );

  const editor = new GraphEditor({
    graphId: () => 'standard',
    model: () => model,
    catalog: () => store.graphCatalog,
    edit: null,
    devices: () => devices,
  });

  onMount(() => {
    void load();
  });

  async function load(): Promise<void> {
    loadError = null;
    try {
      standard = await api.graphStandard();
    } catch (cause) {
      loadError = cause instanceof ApiError ? cause.detail || cause.message : 'Laden fehlgeschlagen';
    }
  }

  /** The standard graph as an ordinary graph (with the positions the view shows), plus the switch. */
  function takeoverPatch(id: string): { graph: { standard_scenarios: 'off' }; graphs: Record<string, unknown> } {
    const base = model ?? fromRaw(undefined);
    const positions = Object.fromEntries(
      editor.placed.map((node) => [node.id, { x: node.box.x, y: node.box.y }]),
    );
    const copy = { ...moveNodes(base, positions), title: 'Standard (Kopie)', enabled: true };
    return { graph: { standard_scenarios: 'off' }, graphs: { [id]: toRaw(copy) } };
  }

  async function takeOver(): Promise<void> {
    busy = true;
    failure = null;
    const id = uniqueId([...store.wiring.ids, 'standard'], 'standard-kopie');
    try {
      await store.save(takeoverPatch(id));
      asking = false;
      onTaken(id);
    } catch {
      failure = store.error;
    } finally {
      busy = false;
    }
  }
</script>

<section class="standard" data-testid="standard-view">
  <header>
    <h2><Lock size={18} aria-hidden="true" />Standard-Szenarien</h2>
    <span class={{ badge: true, off: !on }}>{on ? 'aktiv' : 'aus'}</span>
    <div class="group" role="group" aria-label="Ansicht">
      <button type="button" class="icon" aria-pressed={mode === 'canvas'} onclick={() => (mode = 'canvas')}>
        <LayoutGrid size={16} aria-hidden="true" />Fläche
      </button>
      <button type="button" class="icon" aria-pressed={mode === 'list'} onclick={() => (mode = 'list')}>
        <List size={16} aria-hidden="true" />Liste
      </button>
    </div>
    {#if editor.deviceOptions.length > 0}
      <label class="device-filter">
        <span class="visually-hidden">Gerätefilter</span>
        <select
          class="log-device-filter"
          aria-label="Gerätefilter"
          data-testid="wiring-device-filter"
          value={editor.deviceFilter}
          onchange={(event) => editor.setDeviceFilter(event.currentTarget.value)}
        >
          <option value="">Alle Geräte</option>
          {#each editor.deviceOptions as name (name)}
            <option value={name}>{name}</option>
          {/each}
        </select>
      </label>
    {/if}
    <button type="button" class="primary icon" disabled={standard === null} onclick={() => (asking = true)}>
      <CopyPlus size={16} aria-hidden="true" />Zum Bearbeiten übernehmen
    </button>
  </header>

  <p class="readonly" role="note">
    Schreibgeschützt: So sieht der Graph aus, den die eingebauten Standard-Szenarien
    (Screen-Modus per Toggle-Taste und MA-Taste, Modus-, Fine- und Nipple-LED) aus der
    Konfiguration ableiten. Die Farbe am Knoten zeigt das Gerät.
    {on
      ? 'Solange sie eingeschaltet sind, erledigt der Dienst diese Aufgaben direkt.'
      : 'Sie sind ausgeschaltet; eigene Graphen übernehmen ihre Aufgaben.'}
  </p>

  {#if asking}
    <div class="ask" role="alertdialog" aria-label="Standard-Szenarien übernehmen" data-testid="takeover-prompt">
      <p>
        {#if on}
          Beim Übernehmen entsteht eine Kopie als eigener Graph <code>standard-kopie</code>, und die
          eingebauten Standard-Szenarien werden <strong>ausgeschaltet</strong>. Danach gilt nur noch
          dieser Graph: Er verhält sich zuerst genauso, folgt aber nicht mehr dem Mapping. Toggle-Tasten
          und Modifier wirken nur noch, soweit der Graph sie verdrahtet.
        {:else}
          Beim Übernehmen entsteht eine Kopie als eigener Graph <code>standard-kopie</code>. Die
          Standard-Szenarien sind schon ausgeschaltet; nichts anderes ändert sich.
        {/if}
      </p>
      <div class="buttons">
        <button type="button" class="primary" disabled={busy} onclick={() => void takeOver()}>
          Übernehmen
        </button>
        <button type="button" disabled={busy} onclick={() => (asking = false)}>Abbrechen</button>
      </div>
      {#if failure}<p class="error" role="alert">{failure}</p>{/if}
    </div>
  {/if}

  {#if loadError}
    <p class="error" role="alert">{loadError}</p>
  {:else if !standard || !store.graphCatalog}
    <p class="muted">Lade Standard-Szenarien …</p>
  {:else}
    {#if standard.notes.length}
      <ul class="notes" data-testid="standard-notes">
        {#each standard.notes as note (note)}<li>{note}</li>{/each}
      </ul>
    {/if}
    <div class="panes" {@attach fillViewport}>
      <div class="main">
        {#if mode === 'canvas'}
          <GraphCanvas {editor} />
        {:else}
          <NodeList {editor} />
        {/if}
      </div>
      <aside class="side"><Inspector {editor} {controls} /></aside>
    </div>
  {/if}
</section>

<style>
  .standard {
    display: grid;
    gap: 0.6rem;
    min-width: 0;
  }

  header {
    display: flex;
    gap: 0.75rem;
    align-items: center;
    flex-wrap: wrap;
  }

  h2 {
    display: inline-flex;
    align-items: center;
    gap: 0.45rem;
    margin: 0;
    font-size: 1.1rem;
  }

  .icon {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
  }

  .badge {
    font-size: 0.7rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    border: 1px solid var(--accent);
    color: var(--accent);
    padding: 0 0.35rem;
    border-radius: var(--radius);
  }

  .badge.off {
    border-color: var(--warning);
    color: var(--warning);
  }

  .group {
    display: flex;
    gap: 0.3rem;
  }

  .device-filter {
    display: inline-flex;
    align-items: center;
  }

  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }

  .group button[aria-pressed='true'] {
    border-color: var(--accent);
    color: var(--accent);
  }

  .primary:not(:disabled) {
    background: var(--accent);
    color: var(--on-accent);
  }

  .readonly {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.9rem;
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

  .error {
    color: var(--danger);
  }

  .notes {
    margin: 0;
    padding-left: 1.2rem;
    color: var(--text-muted);
    font-size: 0.85rem;
  }

  .panes {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 17rem;
    gap: 0.75rem;
    align-items: start;
  }

  .main {
    height: var(--canvas-height, 34rem);
    min-width: 0;
  }

  .side {
    max-height: var(--canvas-height, 34rem);
    overflow: auto;
  }

  @media (max-width: 900px) {
    .panes {
      grid-template-columns: minmax(0, 1fr);
    }

    .main {
      height: auto;
      min-height: 20rem;
    }
  }
</style>
