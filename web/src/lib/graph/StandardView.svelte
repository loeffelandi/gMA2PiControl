<script lang="ts">
  import { onDestroy, onMount, untrack } from 'svelte';

  import { t, tFill } from '../locale.svelte';
  import { ApiError, type ApiClient, type GraphStandard } from '../api';
  import type { ConfigStore } from '../configStore.svelte';
  import { notify } from '../notify.svelte';
  import type { StatusStore } from '../status';
  import { SettingsForm } from '../settings/form.svelte';
  import type { ControlOption } from '../settings/types';
  import { useOpenDevices } from '../settings/devicesLink';
  import WiringLink from '../settings/WiringLink.svelte';
  import { STANDARD_ID, hasStoredStandard } from './active';
  import type { DeviceContext } from './devices';
  import { arrange } from './layout';
  import { fromRaw, moveNodes, type GraphModel } from './model';
  import GraphWorkspace from './GraphWorkspace.svelte';
  import StandardSettings from './StandardSettings.svelte';

  interface Props {
    api: ApiClient;
    store: ConfigStore;
    status?: StatusStore | null;
    controls?: readonly ControlOption[];
    devices?: DeviceContext | null;
    /** Node to select once the graph shows (a link from the devices tab). */
    focusNode?: string | null;
  }

  let { api, store, status = null, controls = [], devices = null, focusNode = null }: Props =
    $props();

  let standard = $state.raw<GraphStandard | null>(null);
  let loadError = $state<string | null>(null);

  const stored = $derived(hasStoredStandard(store.config));
  const structureDraft = $derived(store.wiring.model(STANDARD_ID) !== null && store.wiring.isNew(STANDARD_ID));

  const compiled = $derived.by((): GraphModel | null => {
    if (!standard) return null;
    const raw = fromRaw(standard.graph);
    const titled = raw.title ? raw : { ...raw, title: 'Standard' };
    return store.graphCatalog ? moveNodes(titled, arrange(titled, store.graphCatalog)) : titled;
  });

  const form = $derived(
    store.schema ? new SettingsForm({ store, schema: store.schema, id: STANDARD_ID }) : null,
  );
  const settings = $derived(standard?.settings ?? {});
  const ledOff = $derived(!stored && Object.keys(settings).length === 0);
  const openDevices = useOpenDevices();
  const useFields = $derived(!stored && !structureDraft);

  const ROLES: readonly [string, string][] = [
    ['toggle_key', 'Screen-Modus-Taste'],
    ['modifier_key', 'Modifier-Taste'],
    ['fine_key', 'Fine-Taste'],
    ['nipple_key', 'Nipple-Taste'],
    ['bank_modifier', 'Bank-Modifier'],
    ['bank_key', 'Bank-Taste'],
  ];

  function originOf(id: string) {
    const node = (store.wiring.model(STANDARD_ID) ?? compiled)?.nodes[id];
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

  function ownsParams(id: string): boolean {
    return useFields && form !== null && (settings[id]?.length ?? 0) > 0;
  }

  onMount(() => {
    void untrack(() => store.loadSchema());
  });

  onDestroy(() => notify.clearKey('standard-load'));

  $effect(() => {
    void store.generation;
    if (stored) return;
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
        loadError = cause instanceof ApiError ? cause.detail || cause.message : t('Laden fehlgeschlagen');
        notify.error({ key: 'standard-load', title: t('Standard-Graph'), text: loadError });
      }
    }
  }
  function hole(german: string, values: Record<string, string | number>): [string, string] {
    const [before, after = ''] = tFill(german, { ...values, control: '\u0000' }).split('\u0000');
    return [before, after];
  }
</script>

{#snippet inspectorExtra(id: string | null)}
  {@const own = id && useFields ? (settings[id] ?? []) : []}
  {@const origin = id ? originOf(id) : null}
  {#if stored}
    <p class="hint" data-testid="standard-replaced">
      {t('Durch Graph ersetzt: Ein gespeicherter Standard-Graph übernimmt diese Aufgaben. Die einfachen Felder der Geräteseite wirken nicht mehr.')}
      <WiringLink config={store.config} />
    </p>
  {:else if id === null && ledOff}
    <p class="hint" data-testid="standard-led-off">
      {t('Modus-, Fine- und Nipple-LED fehlen hier, solange die LED-Ausgabe aus ist. Einschalten im Geräte-Tab unter „LED-Ausgabe“.')}
    </p>
  {/if}
  {#if origin}
    <div class="origin" data-testid="standard-origin">
      <p>
        {hole(
          origin.role ? '{role}: Kommt aus der Belegung von {control}' : 'Kommt aus der Belegung von {control}',
          { role: origin.role ? t(origin.role) : '' },
        )[0]}<code>{origin.control}</code>{hole(
          origin.role ? '{role}: Kommt aus der Belegung von {control}' : 'Kommt aus der Belegung von {control}',
          { role: origin.role ? t(origin.role) : '' },
        )[1]}{origin.device ? tFill(' ({device})', { device: origin.device }) : ''}.
      </p>
      {#if openDevices}
        <button
          type="button"
          onclick={() =>
            openDevices({ device: origin.device, bank: origin.bank, control: origin.control })}
        >
          {t('Im Geräte-Tab öffnen')}
        </button>
      {/if}
    </div>
  {/if}
  {#if useFields && form}
    <StandardSettings {form} paths={own} devices={store.devices} />
  {:else if useFields && store.schemaError}
    <p class="muted">{t('Feldkatalog nicht verfügbar.')}</p>
  {/if}
{/snippet}

<section class="standard" data-testid="standard-view">
  {#if stored}
    {#if status}
      <GraphWorkspace
        {api}
        {store}
        {status}
        graphId={STANDARD_ID}
        {controls}
        {devices}
        {focusNode}
        extra={inspectorExtra}
        {ownsParams}
      />
    {/if}
  {:else if loadError}
    <p class="muted">{t('Standard-Graph nicht geladen.')}</p>
  {:else if !compiled || !store.graphCatalog}
    <p class="muted">{t('Lade Standard-Graph …')}</p>
  {:else if status}
    {#if standard?.notes.length}
      <ul class="notes" data-testid="standard-notes">
        {#each standard.notes as note (note)}<li>{note}</li>{/each}
      </ul>
    {/if}
    <p class="readonly" role="note">
      {t('Werte im Inspektor ändern die einfachen Felder, solange die Vorgabe gilt. Eine Änderung an Knoten oder Leitungen speichert den Graphen als Standard-Graph und ersetzt die Standard-Logik.')}
    </p>
    <GraphWorkspace
      {api}
      {store}
      {status}
      graphId={STANDARD_ID}
      {controls}
      {devices}
      {focusNode}
      fallback={compiled}
      explainFirstSave={true}
      extra={inspectorExtra}
      {ownsParams}
    />
  {/if}
</section>

<style>
  .standard {
    display: grid;
    gap: 0.6rem;
    min-width: 0;
  }

  .readonly {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.9rem;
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
</style>
