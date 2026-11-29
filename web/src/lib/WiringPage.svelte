<script lang="ts">
  import PanelLeft from '@lucide/svelte/icons/panel-left';
  import { onMount, untrack } from 'svelte';

  import type { ApiClient } from './api';
  import type { ConfigStore } from './configStore.svelte';
  import ConflictNotice from './ConflictNotice.svelte';
  import { controlsOf } from './deviceControls';
  import { deviceContext } from './graph/devices';
  import GraphList from './graph/GraphList.svelte';
  import GraphWorkspace from './graph/GraphWorkspace.svelte';
  import StandardView from './graph/StandardView.svelte';
  import type { ControlOption } from './settings/types';
  import { replacingGraphId } from './settings/wiringLink';
  import type { StatusStore, StatusState } from './status';

  interface Props {
    api: ApiClient;
    configStore: ConfigStore;
    status: StatusStore;
    /** Graph id from the address (`#/wiring/<id>`), `standard` for the built-in scenarios. */
    selected?: string | null;
    onSelect?: (id: string | null) => void;
    /** Node to select in the shown graph (a link from the devices tab). */
    node?: string | null;
  }

  let { api, configStore, status, selected = null, onSelect, node = null }: Props = $props();

  let statusState = $state.raw<StatusState | null>(null);
  /** Hide the graph list to give the canvas the full width (only while a graph is open). */
  let listHidden = $state(false);

  const runtime = $derived(statusState?.status?.graphs ?? {});
  const controls = $derived.by((): ControlOption[] => {
    const seen = new Map<string, ControlOption>();
    for (const device of configStore.visibleDevices) {
      for (const control of controlsOf(device, 1)) {
        if (!seen.has(control.id)) seen.set(control.id, { id: control.id, label: control.label ?? control.id });
      }
    }
    return [...seen.values()];
  });

  const showList = $derived(selected === null || !listHidden);

  const devices = $derived(deviceContext(configStore.devices));

  const known = $derived(
    selected === 'standard' || (selected !== null && configStore.wiring.ids.includes(selected)),
  );

  onMount(() => {
    statusState = status.state;
    const unsubscribe = status.subscribe(() => {
      statusState = status.state;
    });
    void configStore.load().then(() => configStore.loadGraphCatalog());
    return unsubscribe;
  });

  /** The graph that does the work now: the standard scenarios, or the graph that replaced them. */
  function activeGraph(): string {
    const config = configStore.config as { graph?: { standard_scenarios?: string } } | null;
    if (config?.graph?.standard_scenarios !== 'off') return 'standard';
    return replacingGraphId(config) ?? 'standard';
  }

  // Opening the tab without a graph in the address shows the active one.
  let opened = false;
  $effect(() => {
    if (opened || !configStore.loaded) return;
    opened = true;
    untrack(() => {
      if (selected === null) select(activeGraph());
    });
  });

  function select(id: string | null): void {
    onSelect?.(id);
  }
</script>

<section class="page wiring-page">
  <h1>Verdrahtung</h1>

  {#if !configStore.loaded && configStore.loading}
    <p class="muted">Lade Konfiguration …</p>
  {:else}
    {#if configStore.error && !configStore.conflict && selected === null}
      <p class="banner" role="alert">{configStore.error}</p>
    {/if}
    <ConflictNotice store={configStore} />

    {#if selected !== null}
      <button
        type="button"
        class="list-toggle"
        aria-pressed={showList}
        aria-controls="wiring-graph-list"
        onclick={() => (listHidden = showList)}
      >
        <PanelLeft size={16} aria-hidden="true" />Graphenliste
      </button>
    {/if}

    <div class={{ layout: true, full: !showList }}>
      <aside class="list" id="wiring-graph-list" hidden={!showList}>
        <GraphList store={configStore} {runtime} {selected} onSelect={select} />
      </aside>
      <div class="content">
        {#if selected === 'standard'}
          <StandardView {api} store={configStore} {controls} {devices} onTaken={select} focusNode={node} />
        {:else if selected !== null && known}
          {#key selected}
            <GraphWorkspace
              {api}
              store={configStore}
              status={status}
              graphId={selected}
              {controls}
              {devices}
              focusNode={node}
              onClosed={() => select(null)}
            />
          {/key}
        {:else if selected !== null}
          <p class="muted" data-testid="unknown-graph">Der Graph „{selected}“ existiert nicht (mehr).</p>
        {:else}
          <p class="muted">
            Wähle links einen Graphen oder lege einen neuen an. Die Standard-Szenarien zeigen, was
            der Dienst ohne eigene Graphen tut.
          </p>
        {/if}
      </div>
    </div>
  {/if}
</section>

<style>
  /* The canvas needs room: this page is not held to the narrow column of the other tabs. */
  .wiring-page {
    max-width: none;
    min-width: 0;
    container-type: inline-size;
    container-name: wiring;
  }

  .list-toggle {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    margin-bottom: 0.6rem;
  }

  .list-toggle[aria-pressed='true'] {
    border-color: var(--accent);
    color: var(--accent);
  }

  .layout {
    display: grid;
    grid-template-columns: 16rem minmax(0, 1fr);
    gap: 1rem;
    align-items: start;
    min-width: 0;
  }

  .layout.full {
    grid-template-columns: minmax(0, 1fr);
  }

  .list {
    min-width: 0;
    overflow-x: hidden;
  }

  .content {
    min-width: 0;
    overflow-x: hidden;
  }

  @container wiring (max-width: 64rem) {
    .layout {
      grid-template-columns: minmax(0, 1fr);
    }
  }

  @media (max-width: 1100px) {
    .layout {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
