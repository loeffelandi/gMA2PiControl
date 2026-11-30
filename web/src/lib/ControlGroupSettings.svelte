<script lang="ts">
  import type { Assignment } from './assignment';
  import type { ConfigStore } from './configStore.svelte';
  import type { ControlInfo } from './deviceControls';
  import { ENCODER_GROUPS, VALUE_ENCODER_GROUPS } from './settings/layout';
  import SettingsPanel from './settings/SettingsPanel.svelte';
  import { t } from './locale.svelte';
  import type { StatusStore } from './status';

  /**
   * Settings that do not belong to one control but to a whole group of them
   * (all attribute encoders, all accelerated value encoders).  They sit in the
   * "Control" tab of every control they affect, folded, and say so.
   */
  interface Props {
    store: ConfigStore;
    status?: StatusStore;
    controls: readonly ControlInfo[];
  }

  let { store, status, controls }: Props = $props();

  /** Resolved assignment per control, in the viewed bank. */
  const assignments = $derived(controls.map((control) => store.resolve(control).assignment));

  function isAttributeEncoder(control: ControlInfo, assignment: Assignment): boolean {
    return (
      control.kind === 'relative-encoder' &&
      (assignment.kind === 'encoder' || assignment.kind === 'none')
    );
  }

  function isAcceleratedValue(assignment: Assignment): boolean {
    return assignment.kind === 'playback' && assignment.target === 'fader' && assignment.accelerated === true;
  }

  // Only when every selected control is affected, so a mixed selection shows nothing misleading.
  const attributeEncoders = $derived(
    controls.length > 0 && controls.every((control, index) => isAttributeEncoder(control, assignments[index])),
  );
  const acceleratedValues = $derived(
    controls.length > 0 && assignments.every((assignment) => isAcceleratedValue(assignment)),
  );
</script>

{#if attributeEncoders}
  <details class="group" data-testid="group-attribute-encoders">
    <summary>{t('Gilt für alle Attribut-Encoder: Auflösung und Beschleunigung')}</summary>
    <SettingsPanel
      {store}
      {status}
      id="control-encoders"
      title="Alle Attribut-Encoder"
      scope="mapping"
      groups={ENCODER_GROUPS}
      searchable={false}
      standalone={false}
      notes={{
        'mapping.resolution': 'Gilt für alle Attribut-Encoder, nicht nur für dieses Control.',
        'mapping.acceleration': 'Gilt für alle Attribut-Encoder, nicht nur für dieses Control.',
      }}
    />
  </details>
{/if}

{#if acceleratedValues}
  <details class="group" data-testid="group-value-acceleration">
    <summary>{t('Gilt für alle beschleunigten Wert-Encoder: Beschleunigung')}</summary>
    <SettingsPanel
      {store}
      {status}
      id="control-value-acceleration"
      title="Alle beschleunigten Wert-Encoder"
      scope="mapping"
      groups={VALUE_ENCODER_GROUPS}
      searchable={false}
      standalone={false}
      notes={{
        'mapping.value_acceleration':
          'Gilt für alle Wert-Encoder mit eingeschaltetem „Beschleunigt“, nicht nur für dieses Control.',
      }}
    />
  </details>
{/if}

<style>
  .group {
    padding: 0.5rem 0.6rem;
    border: 1px solid var(--border);
    border-radius: var(--radius);
  }

  summary {
    cursor: pointer;
    font-size: 0.85rem;
    color: var(--text-muted);
  }

  .group[open] summary {
    margin-bottom: 0.6rem;
  }
</style>
