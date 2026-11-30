<script lang="ts">
  import { untrack } from 'svelte';

  import type { ApiClient, DeviceEntry, GraphStandard } from './api';
  import type { ConfigStore } from './configStore.svelte';
  import type { ControlInfo } from './deviceControls';
  import { hasLedFeedback, ledOrigins, type LedOrigin } from './feedbackOrigin';
  import { groupsOf } from './settings/layout';
  import SettingsPanel from './settings/SettingsPanel.svelte';
  import { useOpenWiring } from './settings/wiringLink';
  import { t, tFill } from './locale.svelte';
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

  // The compiled standard graph holds the LED nodes of the ASL; read them again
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
      'Die Modus-LED des Standard-Graphen zeigt den Encoder-Modus: Screen-Farbe im Screen-Modus, Attribut-Farbe sonst.',
    led_fine: 'Die Fine-LED des Standard-Graphen leuchtet, solange der Fine-Modifier gehalten wird.',
    led_nipple: 'Die Nipple-LED des Standard-Graphen leuchtet, solange die Taste gedrückt ist.',
  };

  function sentence(origin: LedOrigin): string {
    switch (origin.kind) {
      case 'executor': {
        const page = origin.page === 'current' ? t('der aktuellen Page') : tFill('Page {page}', { page: origin.page });
        const base = tFill('Die LED zeigt den Zustand von Executor {executor} ({page}).', {
          executor: origin.executor,
          page,
        });
        return origin.enabled
          ? base
          : `${base} ${t('Das Executor-Feedback ist ausgeschaltet, die LED bleibt dunkel, bis es unten aktiviert wird.')}`;
      }
      case 'graph':
        return (
          (origin.standard ? t(NODE_TEXT[origin.node] ?? '') : '') ||
          (origin.standard
            ? tFill('Die LED steuert der Knoten „{node}“ im Standard-Graph.', { node: origin.node })
            : tFill('Die LED steuert der Knoten „{node}“ im Graphen „{graph}“.', {
                node: origin.node,
                graph: origin.graphTitle,
              }))
        );
      default:
        return t('Dieses Control hat keine Rückmeldung.');
    }
  }
</script>

<div class="feedback" data-testid="control-feedback">
  {#each origins as origin, index (index)}
    <div class="origin" data-testid={`led-origin-${origin.kind}`}>
      <p class="sentence">{sentence(origin)}</p>
      {#if origin.kind === 'graph'}
        <p class="from">{t('Kommt aus der Verdrahtung.')}</p>
        {#if openWiring}
          <button
            type="button"
            data-testid="open-led-node"
            onclick={() => openWiring(origin.graph, origin.node)}
          >
            {tFill('Knoten „{node}“ in der Verdrahtung öffnen', { node: origin.node })}
          </button>
        {/if}
      {/if}
    </div>
  {/each}

  {#if fieldsApply}
    <details class="fields" open={executorHere}>
      <summary>{t('Executor-Rückmeldung einstellen')}</summary>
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
          feedback: tFill(
            'Gilt für alle Tasten von {name} und für jedes andere Gerät mit Executor-Rückmeldung.',
            { name: device.name },
          ),
          'profile.led_feedback': tFill(
            'Gilt für alle Tasten von {name} und jedes weitere Gerät mit dem Profil „{profile}“.',
            { name: device.name, profile: device.profile },
          ),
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
