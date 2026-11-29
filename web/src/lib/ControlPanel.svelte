<script lang="ts">
  import type { Snippet } from 'svelte';

  import type { ApiClient, DeviceEntry } from './api';
  import AssignmentForm from './AssignmentForm.svelte';
  import type { ConfigStore } from './configStore.svelte';
  import ControlFeedback from './ControlFeedback.svelte';
  import ControlGroupSettings from './ControlGroupSettings.svelte';
  import { controlSentence } from './controlSentence';
  import type { ControlInfo } from './deviceControls';
  import type { StatusStore } from './status';

  /**
   * What the selection of the devices tab opens under the surface: one sentence
   * on what the control does, then the tabs "Control" (the assignment form and
   * the settings of the group the control belongs to) and "Feedback" (where its
   * LED comes from).  Replaces the modal assignment dialog.
   */
  interface Props {
    api: ApiClient;
    store: ConfigStore;
    status?: StatusStore;
    device: DeviceEntry;
    /** Selected controls in click order; never empty. */
    controls: ControlInfo[];
    tab?: 'control' | 'feedback';
    /** Take one control out of the selection. */
    onRemove?: (control: string) => void;
    /** Extra buttons next to the selection (re-learn). */
    actions?: Snippet;
  }

  let { api, store, status, device, controls, tab = $bindable('control'), onRemove, actions }: Props =
    $props();

  let root: HTMLElement | null = null;
  let form = $state<ReturnType<typeof AssignmentForm> | null>(null);
  // Saving or discarding re-reads the form from the stored configuration.
  let epoch = $state(0);

  const primary = $derived(controls[0]);
  const multi = $derived(controls.length > 1);
  const sentence = $derived(controlSentence(controls, store.resolve(primary)));
  const formKey = $derived(`${controls.map((control) => control.id).join('\u0000')}:${store.bank}:${epoch}`);

  /** Unsaved input in the assignment form. */
  export function isDirty(): boolean {
    return form?.isDirty() ?? false;
  }

  /** Bring the panel into the visible area; a tall device would leave it below the fold. */
  export function reveal(): void {
    const reduced =
      typeof window !== 'undefined' &&
      Boolean(window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches);
    root?.scrollIntoView?.({ block: 'nearest', behavior: reduced ? 'auto' : 'smooth' });
  }

  function reread(): void {
    epoch += 1;
  }
</script>

<section
  class="panel"
  {@attach (node) => {
    root = node;
    return () => (root = null);
  }}
  data-testid="control-panel"
  aria-label="Auswahl"
>
  <header>
    <h3>{multi ? `${controls.length} Controls` : primary.id} · Bank {store.bank}</h3>
    {#if multi}
      <div class="chips" data-testid="selection-order">
        {#each controls as control, index (control.id)}
          <button type="button" onclick={() => onRemove?.(control.id)}>
            {index + 1}. {control.id} ×
          </button>
        {/each}
      </div>
    {/if}
    {@render actions?.()}
  </header>

  <p class="sentence" data-testid="control-sentence">{sentence}</p>

  <div class="tabs" role="tablist" aria-label="Auswahl-Panel">
    <button
      type="button"
      role="tab"
      id="control-tab-control"
      aria-selected={tab === 'control'}
      aria-controls="control-tabpanel-control"
      onclick={() => (tab = 'control')}
    >
      Control
    </button>
    <button
      type="button"
      role="tab"
      id="control-tab-feedback"
      aria-selected={tab === 'feedback'}
      aria-controls="control-tabpanel-feedback"
      onclick={() => (tab = 'feedback')}
    >
      Feedback
    </button>
  </div>

  <!-- Kept mounted while the other tab shows: switching tabs must not drop the draft. -->
  <div
    role="tabpanel"
    id="control-tabpanel-control"
    aria-labelledby="control-tab-control"
    hidden={tab !== 'control'}
    class="body"
  >
    {#key formKey}
      <AssignmentForm
        bind:this={form}
        {store}
        {controls}
        heading={false}
        cancelLabel="Verwerfen"
        onClose={reread}
      />
    {/key}
    {#if !multi}
      <ControlGroupSettings {store} {status} {controls} />
    {/if}
  </div>

  {#if tab === 'feedback'}
    <div
      role="tabpanel"
      id="control-tabpanel-feedback"
      aria-labelledby="control-tab-feedback"
      class="body"
    >
      {#if multi}
        <p class="muted">Der Reiter zeigt die Rückmeldung von {primary.id}, dem ersten gewählten Control.</p>
      {/if}
      <ControlFeedback {api} {store} {status} {device} control={primary} />
    </div>
  {/if}
</section>

<style>
  .panel {
    display: grid;
    gap: 0.6rem;
    margin-top: 0.75rem;
    padding: 0.75rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--surface);
    scroll-margin-bottom: 1rem;
  }

  header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.6rem;
  }

  h3 {
    margin: 0;
    font-size: 0.95rem;
    font-weight: 500;
  }

  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 0.25rem;
    font-size: 0.8rem;
  }

  .sentence {
    margin: 0;
    font-size: 0.9rem;
  }

  .tabs {
    display: flex;
    gap: 0.3rem;
    border-bottom: 1px solid var(--border);
  }

  .tabs button {
    margin: 0;
    border-bottom-left-radius: 0;
    border-bottom-right-radius: 0;
  }

  .tabs button[aria-selected='true'] {
    border-color: var(--accent);
    color: var(--accent);
  }

  .body {
    display: grid;
    gap: 0.75rem;
  }

  .body[hidden] {
    display: none;
  }
</style>
