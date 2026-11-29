<script lang="ts">
  import { untrack } from 'svelte';

  import type { ApiClient, DeviceEntry, GraphStandard } from './api';
  import type { ConfigStore } from './configStore.svelte';
  import type { ControlInfo } from './deviceControls';
  import { hasLedFeedback, ledOrigins, type LedOrigin } from './feedbackOrigin';
  import { groupsOf } from './settings/layout';
  import SettingsPanel from './settings/SettingsPanel.svelte';
  import { useOpenWiring } from './settings/wiringLink';
  import type { StatusStore } from './status';

  interface Props {
    api: ApiClient;
    store: ConfigStore;
    status?: StatusStore;
    device: DeviceEntry;
    /** The control the panel is about (the first one of a multi selection). */
    control: ControlInfo;
  }

  let { api, store, status, device, control }: Props = $props();

  const openWiring = useOpenWiring();
  const FEEDBACK_GROUPS = groupsOf('feedback');

  // The compiled standard scenarios hold the LED nodes of the ASL; read them again
  // whenever the configuration moved on, like the wiring tab does.
  let standard = $state.raw<GraphStandard | null>(null);
  let requests = 0;

  $effect(() => {
    void store.generation;
    untrack(() => void loadStandard());
  });

  async function loadStandard(): Promise<void> {
    if (typeof api.graphStandard !== 'function') return;
    const mine = ++requests;
    try {
      const next = await api.graphStandard();
      if (mine === requests) standard = next;
    } catch {
      if (mine === requests) standard = null;
    }
  }

  const assignment = $derived(store.resolve(control).assignment);
  const origins = $derived(
    ledOrigins({ config: store.config, device, control, assignment, standard }),
  );
  const executorHere = $derived(origins.some((origin) => origin.kind === 'executor'));
  const fieldsApply = $derived(executorHere || hasLedFeedback(store.config, device));

  const NODE_TEXT: Record<string, string> = {
    led_mode:
      'Die Modus-LED der eingebauten Standard-Logik zeigt den Encoder-Modus: Screen-Farbe im Screen-Modus, Attribut-Farbe sonst.',
    led_fine: 'Die Fine-LED der eingebauten Standard-Logik leuchtet, solange der Fine-Modifier gehalten wird.',
    led_nipple: 'Die Nipple-LED der eingebauten Standard-Logik leuchtet, solange die Taste gedrückt ist.',
  };

  function sentence(origin: LedOrigin): string {
    switch (origin.kind) {
      case 'executor': {
        const page = origin.page === 'current' ? 'der aktuellen Page' : `Page ${origin.page}`;
        const base = `Die LED zeigt den Zustand von Executor ${origin.executor} (${page}).`;
        return origin.enabled
          ? base
          : `${base} Das Executor-Feedback ist ausgeschaltet, die LED bleibt dunkel, bis es unten aktiviert wird.`;
      }
      case 'graph':
        return (
          (origin.standard ? NODE_TEXT[origin.node] : undefined) ??
          `Die LED steuert der Knoten „${origin.node}“ ${
            origin.standard ? 'in der eingebauten Standard-Logik' : `im Graphen „${origin.graphTitle}“`
          }.`
        );
      default:
        return 'Dieses Control hat keine Rückmeldung.';
    }
  }
</script>

<div class="feedback" data-testid="control-feedback">
  {#each origins as origin, index (index)}
    <div class="origin" data-testid={`led-origin-${origin.kind}`}>
      <p class="sentence">{sentence(origin)}</p>
      {#if origin.kind === 'graph'}
        <p class="from">Kommt aus der Verdrahtung.</p>
        {#if openWiring}
          <button
            type="button"
            data-testid="open-led-node"
            onclick={() => openWiring(origin.graph, origin.node)}
          >
            Knoten „{origin.node}“ in der Verdrahtung öffnen
          </button>
        {/if}
      {/if}
    </div>
  {/each}

  {#if fieldsApply}
    <details class="fields" open={executorHere}>
      <summary>Executor-Rückmeldung einstellen</summary>
      <SettingsPanel
        {store}
        {status}
        id="control-feedback"
        title="Executor-Rückmeldung"
        groups={FEEDBACK_GROUPS}
        profile={device.profile}
        searchable={false}
        standalone={false}
        notes={{
          feedback: `Gilt für alle Tasten von ${device.name} und für jedes andere Gerät mit Executor-Rückmeldung.`,
          'profile.led_feedback': `Gilt für alle Tasten von ${device.name} und jedes weitere Gerät mit dem Profil „${device.profile}“.`,
        }}
      />
    </details>
  {/if}
</div>

<style>
  .feedback {
    display: grid;
    gap: 0.75rem;
  }

  .origin {
    display: grid;
    justify-items: start;
    gap: 0.35rem;
  }

  .sentence {
    margin: 0;
    font-size: 0.9rem;
  }

  .from {
    margin: 0;
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  summary {
    cursor: pointer;
    margin-bottom: 0.5rem;
    font-size: 0.85rem;
    color: var(--text-muted);
  }
</style>
