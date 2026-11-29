<script lang="ts">
  import Field from './Field.svelte';
  import { instancesOf, type Instance, type Section } from './layout';
  import type { SettingsForm } from './form.svelte';

  interface Props {
    form: SettingsForm;
    section: Section;
    /** Open the advanced fields (panel switch or active search). */
    showAdvanced?: boolean;
    /** Replaces the catalog description, e.g. to point to another tab. */
    note?: string;
  }

  let { form, section, showAdvanced = false, note }: Props = $props();

  const instances = $derived(
    section.fields
      .flatMap((spec) => instancesOf(spec, form.profile))
      .filter((item) => form.visible(item.spec, item.path)),
  );
  const basic = $derived(instances.filter((item) => !item.spec.advanced));
  const advanced = $derived(instances.filter((item) => item.spec.advanced));
  // Advanced fields stay folded unless they hold a pending change or an error.
  const advancedOpen = $derived(
    showAdvanced ||
      advanced.some((item) => item.path in form.changes || form.backendError(item.path) !== null),
  );
  const gate = $derived.by(() => {
    for (const item of instances) {
      const found = form.inactiveGate(item.spec);
      if (found) return found;
    }
    return null;
  });
  const conflicts = $derived(form.noteConflicts(form.profile));
  const colorNames = $derived(form.schema.color_names);

  function conflictOf(item: Instance): string | null {
    return conflicts[item.path] ?? null;
  }
</script>

{#snippet row(item: Instance)}
  <Field
    spec={item.spec}
    path={item.path}
    label={item.label}
    value={form.value(item.path)}
    stored={form.stored(item.path)}
    error={form.backendError(item.path)}
    {colorNames}
    controls={item.spec.type === 'control-ref' ? form.controlOptions(item.spec) : []}
    resolved={form.resolved(item.spec)}
    minRefValue={form.minRef(item.spec)}
    noteConflict={conflictOf(item)}
    noteConflicts={conflictOf(item) ? [conflictOf(item) as string] : []}
    inactive={form.inactiveGate(item.spec) !== null}
    onchange={(next) => form.set(item.path, next)}
    onreset={() => form.reset(item.path)}
  />
{/snippet}

{#if instances.length > 0}
  <section class="section" data-testid={`section-${section.group}`} aria-labelledby={`title-${section.group}`}>
    <h3 id={`title-${section.group}`}>{section.title}</h3>
    {#if note ?? section.description}<p class="description">{note ?? section.description}</p>{/if}
    {#if gate}<p class="gate" role="note" data-testid={`gate-${section.group}`}>{gate.note}</p>{/if}

    {#each basic as item (item.path)}
      {@render row(item)}
    {/each}

    {#if advanced.length > 0}
      <details class="advanced" open={advancedOpen} data-testid={`advanced-${section.group}`}>
        <summary>Erweiterte Felder ({advanced.length})</summary>
        {#each advanced as item (item.path)}
          {@render row(item)}
        {/each}
      </details>
    {/if}
  </section>
{/if}

<style>
  .section {
    display: grid;
    gap: 0.1rem;
    padding: 0.5rem 0 0.75rem;
    border-top: 1px solid var(--border);
  }

  h3 {
    margin: 0;
    font-size: 1rem;
  }

  .description {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.8rem;
  }

  .gate {
    margin: 0.3rem 0;
    padding: 0.4rem 0.6rem;
    border: 1px solid var(--warning);
    border-radius: var(--radius);
    font-size: 0.8rem;
  }

  .advanced {
    margin-top: 0.4rem;
  }

  summary {
    cursor: pointer;
    font-size: 0.85rem;
    color: var(--text-muted);
  }
</style>
