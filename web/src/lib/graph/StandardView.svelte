<script lang="ts">
  import CopyPlus from '@lucide/svelte/icons/copy-plus';
  import LayoutGrid from '@lucide/svelte/icons/layout-grid';
  import List from '@lucide/svelte/icons/list';
  import Lock from '@lucide/svelte/icons/lock';
  import { onDestroy, onMount, untrack } from 'svelte';

  import { ApiError, type ApiClient, type GraphStandard } from '../api';
  import type { ConfigStore } from '../configStore.svelte';
  import { notify } from '../notify.svelte';
  import { STANDARD_LOGIC_LABEL } from '../scenarios';
  import type { StatusStore } from '../status';
  import { SettingsForm } from '../settings/form.svelte';
  import type { ControlOption } from '../settings/types';
  import { useOpenDevices } from '../settings/devicesLink';
  import WiringLink from '../settings/WiringLink.svelte';
  import { GraphEditor } from './editor.svelte';
  import GraphCanvas from './GraphCanvas.svelte';
  import Inspector from './Inspector.svelte';
  import { GraphLive } from './live.svelte';
  import SignalTrace from './SignalTrace.svelte';
  import type { DeviceContext } from './devices';
  import { arrange } from './layout';
  import { fromRaw, moveNodes, toRaw, uniqueId, type GraphModel } from './model';
  import NodeList from './NodeList.svelte';
  import StandardSettings from './StandardSettings.svelte';
  import ViewFilter from './ViewFilter.svelte';
  import { fillViewport } from './viewport';
  import { loadUiState, patchUiState, wiringModeFallback } from '../uiState';

  interface Props {
    api: ApiClient;
    store: ConfigStore;
    status?: StatusStore | null;
    controls?: readonly ControlOption[];
    devices?: DeviceContext | null;
    /** The standard scenarios were taken over as this graph. */
    onTaken: (id: string) => void;
    /** Node to select once the graph shows (a link from the devices tab). */
    focusNode?: string | null;
  }

  let { api, store, status = null, controls = [], devices = null, onTaken, focusNode = null }: Props =
    $props();

  const live = untrack(() => (status ? new GraphLive(api, status) : null));

  let standard = $state.raw<GraphStandard | null>(null);
  let loadError = $state<string | null>(null);
  let asking = $state(false);
  let busy = $state(false);
  let mode = $state<'canvas' | 'list'>(wiringModeFallback());
  let uiHydrated = $state(false);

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

  // The values of the LED nodes live in the configuration: one form (draft `standard`)
  // holds the changes of every node, so switching nodes keeps them.
  const form = $derived(
    store.schema ? new SettingsForm({ store, schema: store.schema, id: 'standard' }) : null,
  );
  const settings = $derived(standard?.settings ?? {});
  // Without the LED output the compiled graph has no LED nodes and so nothing to set.
  const ledOff = $derived(on && Object.keys(settings).length === 0);
  const openDevices = useOpenDevices();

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
      deviceFilters: [...editor.deviceFilters],
      functionFilters: [...editor.functionFilters],
      node: editor.focused,
    };
    untrack(() => patchUiState({ wiring: snapshot }));
  });

  onMount(() => {
    void untrack(() => store.loadSchema());
  });

  onDestroy(() => live?.stop());

  // The daemon evaluates the standard graph without acting on it (a shadow graph) while the
  // built-in logic is on: a key press lights the wires it travels, though the built-in code
  // does the work.
  $effect(() => {
    if (!live || !on) return;
    untrack(() => void live.start('standard'));
    return () => live.stop();
  });

  // Read the graph again whenever the configuration changed: after saving here, and when
  // another tab or client wrote (a new toggle key appears as a node).
  $effect(() => {
    void store.generation;
    untrack(() => void load());
  });

  let requests = 0;

  async function load(): Promise<void> {
    const mine = ++requests;
    loadError = null;
    notify.clearKey('standard-load');
    try {
      const next = await api.graphStandard();
      if (mine === requests) standard = next;
    } catch (cause) {
      if (mine === requests) {
        loadError = cause instanceof ApiError ? cause.detail || cause.message : 'Laden fehlgeschlagen';
        notify.error({ key: 'standard-load', title: STANDARD_LOGIC_LABEL, text: loadError });
      }
    }
  }

  /** Whether the inspector edits this node's parameters (they come from settings). */
  function ownsParams(id: string): boolean {
    return on && form !== null && (settings[id]?.length ?? 0) > 0;
  }

  const ROLES: readonly [string, string][] = [
    ['toggle_key', 'Screen-Modus-Taste'],
    ['modifier_key', 'Modifier-Taste'],
    ['fine_key', 'Fine-Taste'],
    ['nipple_key', 'Nipple-Taste'],
    ['bank_modifier', 'Bank-Modifier'],
    ['bank_key', 'Bank-Taste'],
  ];

  /** The assignment an `input.control` node reads: control, its device and bank. */
  function originOf(id: string) {
    const node = model?.nodes[id];
    if (node?.type !== 'input.control') return null;
    const control = typeof node.params.control === 'string' ? node.params.control : '';
    if (!control) return null;
    const named = typeof node.params.device === 'string' && node.params.device ? node.params.device : null;
    const bank = typeof node.params.bank === 'number' && node.params.bank > 0 ? node.params.bank : null;
    return {
      control,
      device: named ?? devices?.controls.get(control) ?? null,
      bank,
      role: ROLES.find(([prefix]) => id.startsWith(prefix))?.[1] ?? null,
    };
  }

  /** The standard graph as an ordinary graph (with the positions the view shows), plus the switch. */
  function takeoverPatch(id: string): { graph: { standard_scenarios: 'off' }; graphs: Record<string, unknown> } {
    const base = model ?? fromRaw(undefined);
    const positions = Object.fromEntries(
      editor.storedPlaced.map((node) => [node.id, { x: node.box.x, y: node.box.y }]),
    );
    const copy = { ...moveNodes(base, positions), title: 'Standard (Kopie)', enabled: true };
    return { graph: { standard_scenarios: 'off' }, graphs: { [id]: toRaw(copy) } };
  }

  async function takeOver(): Promise<void> {
    busy = true;
    const id = uniqueId([...store.wiring.ids, 'standard'], 'standard-kopie');
    try {
      await store.save(takeoverPatch(id));
      asking = false;
      onTaken(id);
    } catch {
      // `ConfigStore` already raised a toast.
    } finally {
      busy = false;
    }
  }
</script>

{#snippet inspectorExtra(id: string | null)}
  {@const own = id ? (settings[id] ?? []) : []}
  {@const origin = id ? originOf(id) : null}
  {#if !on}
    {#if id === null || own.length > 0}
      <p class="hint" data-testid="standard-replaced">
        Durch Graph ersetzt: Die eingebaute Standard-Logik ist ausgeschaltet, ein Graph hat ihre Aufgaben
        übernommen. Die Werte sind hier nicht änderbar, sondern im ersetzenden Graphen.
        <WiringLink config={store.config} />
      </p>
    {/if}
  {:else if id === null && ledOff}
    <p class="hint" data-testid="standard-led-off">
      Modus-, Fine- und Nipple-LED fehlen hier, solange die LED-Ausgabe aus ist. Einschalten im
      Geräte-Tab unter „LED-Ausgabe“.
    </p>
  {/if}
  {#if origin}
    <div class="origin" data-testid="standard-origin">
      <p>
        {origin.role ? `${origin.role}: ` : ''}Kommt aus der Belegung von <code>{origin.control}</code
        >{origin.device ? ` (${origin.device})` : ''}.
      </p>
      {#if openDevices}
        <button
          type="button"
          onclick={() =>
            openDevices({ device: origin.device, bank: origin.bank, control: origin.control })}
        >
          Im Geräte-Tab öffnen
        </button>
      {/if}
    </div>
  {/if}
  {#if form}
    <StandardSettings {form} paths={on ? own : []} devices={store.devices} />
  {:else if store.schemaError}
    <p class="muted">Feldkatalog nicht verfügbar.</p>
  {/if}
{/snippet}

<section class="standard" data-testid="standard-view">
  <header>
    <h2><Lock size={18} aria-hidden="true" />{STANDARD_LOGIC_LABEL}</h2>
    <span class={{ badge: true, off: !on }}>{on ? 'aktiv' : 'aus'}</span>
    <div class="group" role="group" aria-label="Ansicht">
      <button type="button" class="icon" aria-pressed={mode === 'canvas'} onclick={() => (mode = 'canvas')}>
        <LayoutGrid size={16} aria-hidden="true" />Fläche
      </button>
      <button type="button" class="icon" aria-pressed={mode === 'list'} onclick={() => (mode = 'list')}>
        <List size={16} aria-hidden="true" />Liste
      </button>
    </div>
    <button type="button" class="primary icon" disabled={standard === null} onclick={() => (asking = true)}>
      <CopyPlus size={16} aria-hidden="true" />Zum Bearbeiten übernehmen
    </button>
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
  />

  <p class="readonly" role="note">
    Struktur schreibgeschützt, Werte im Inspektor änderbar: So sieht der Graph aus, den die
    eingebaute Standard-Logik (Screen-Modus per Toggle-Taste und MA-Taste, Modus-, Fine- und
    Nipple-LED) aus der Konfiguration ableitet. Wähle einen Knoten und ändere seine Werte im
    Inspektor; „Speichern“ schreibt sie in die Konfiguration. Die Farbe am Knoten zeigt das Gerät.
    {on
      ? 'Solange sie eingeschaltet sind, erledigt der Dienst diese Aufgaben direkt.'
      : 'Sie sind ausgeschaltet; eigene Graphen übernehmen ihre Aufgaben.'}
  </p>

  {#if asking}
    <div class="ask" role="alertdialog" aria-label="Eingebaute Standard-Logik übernehmen" data-testid="takeover-prompt">
      <p>
        {#if on}
          Beim Übernehmen entsteht eine Kopie als eigener Graph <code>standard-kopie</code>, und die
          eingebaute Standard-Logik wird <strong>ausgeschaltet</strong>. Danach gilt nur noch
          dieser Graph: Er verhält sich zuerst genauso, folgt aber nicht mehr dem Mapping. Toggle-Tasten
          und Modifier wirken nur noch, soweit der Graph sie verdrahtet.
        {:else}
          Beim Übernehmen entsteht eine Kopie als eigener Graph <code>standard-kopie</code>. Die
          eingebaute Standard-Logik ist schon ausgeschaltet; nichts anderes ändert sich.
        {/if}
      </p>
      <div class="buttons">
        <button type="button" class="primary" disabled={busy} onclick={() => void takeOver()}>
          Übernehmen
        </button>
        <button type="button" disabled={busy} onclick={() => (asking = false)}>Abbrechen</button>
      </div>
    </div>
  {/if}

  {#if live && on}
    <p class="live" role="status" data-testid="live-state">
      {#if live.error}
        Live-Werte nicht verfügbar: {live.error}
      {:else if live.stale}
        Live-Werte veraltet – keine Verbindung zum Dienst.
      {:else}
        Live-Werte aktiv.
      {/if}
    </p>
    <SignalTrace {live} {editor} />
  {/if}

  {#if loadError}
    <p class="muted">{STANDARD_LOGIC_LABEL} nicht geladen.</p>
  {:else if !standard || !store.graphCatalog}
    <p class="muted">Lade {STANDARD_LOGIC_LABEL} …</p>
  {:else}
    {#if standard.notes.length}
      <ul class="notes" data-testid="standard-notes">
        {#each standard.notes as note (note)}<li>{note}</li>{/each}
      </ul>
    {/if}
    <div class="panes" {@attach fillViewport}>
      <div class="main">
        {#if mode === 'canvas'}
          <GraphCanvas {editor} live={live} />
        {:else}
          <NodeList {editor} />
        {/if}
      </div>
      <aside class="side"><Inspector {editor} {controls} extra={inspectorExtra} {ownsParams} live={live} /></aside>
    </div>
  {/if}
</section>

<style>
  .standard {
    display: grid;
    gap: 0.6rem;
    min-width: 0;
    container-type: inline-size;
    container-name: standard;
  }

  .live {
    margin: 0;
    font-size: 0.85rem;
    color: var(--text-muted);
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

  .hint,
  .origin p {
    margin: 0;
    padding: 0.5rem 0.75rem;
    border: 1px solid var(--warning);
    border-radius: var(--radius);
    font-size: 0.9rem;
  }

  .origin {
    display: grid;
    gap: 0.4rem;
    justify-items: start;
  }

  .origin p {
    border-color: var(--border);
  }

  .notes {
    margin: 0;
    padding-left: 1.2rem;
    color: var(--text-muted);
    font-size: 0.85rem;
  }

  .panes {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(16rem, 18rem);
    gap: 0.75rem;
    align-items: start;
    min-width: 0;
  }

  .main {
    height: var(--canvas-height, 34rem);
    min-width: 0;
  }

  .side {
    min-width: 0;
    max-height: var(--canvas-height, 34rem);
    overflow-x: hidden;
    overflow-y: auto;
  }

  @container standard (max-width: 48rem) {
    .panes {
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

  @media (max-width: 900px) {
    .panes {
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
</style>
