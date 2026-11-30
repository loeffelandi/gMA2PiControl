<script lang="ts">
  import Field from './Field.svelte';
  import WiringLink from './WiringLink.svelte';
  import { instancesOf, isDetail, OPTIONAL_TABLES, type Instance, type Section } from './layout';
  import { t } from '../locale.svelte';
  import type { SettingsForm } from './form.svelte';

  interface Props {
    form: SettingsForm;
    section: Section;
    /** Open the advanced fields (panel switch or active search). */
    showAdvanced?: boolean;
    /** Replaces the catalog description, e.g. to point to another tab. */
    note?: string;
    selected?: boolean;
    onSelect?: () => void;
  }

  let { form, section, showAdvanced = false, note, selected = false, onSelect }: Props = $props();

  // A group whose table may be absent only shows its fields once it exists.
  const optional = $derived(OPTIONAL_TABLES[section.group] ?? null);
  const tablePath = $derived(
    optional && form.profile ? optional.table.replace('*', form.profile) : null,
  );
  const declared = $derived(tablePath === null || form.declared(tablePath));
  const all = $derived(
    section.fields
      .filter((spec) => !spec.deprecated)
      .flatMap((spec) => instancesOf(spec, form.profile))
      .filter((item) => form.visible(item.spec, item.path)),
  );
  const instances = $derived(declared ? all : []);
  const basic = $derived(instances.filter((item) => !isDetail(item.spec)));
  const advanced = $derived(instances.filter((item) => isDetail(item.spec)));
  // Advanced fields stay folded unless they hold a pending change or an error.
  const advancedOpen = $derived(
    showAdvanced ||
      advanced.some(
        (item) =>
          item.path in form.changes ||
          form.backendError(item.path) !== null ||
          conflictOf(item) !== null,
      ),
  );
  const gate = $derived.by(() => {
    for (const item of instances) {
      const found = form.inactiveGate(item.spec);
      if (found) return found;
    }
    return null;
  });
  // A group of technical values only gets one folded line instead of a card.
  const folded = $derived(basic.length === 0 && advanced.length > 0 && !optional && !gate);
  const conflicts = $derived(form.noteConflicts(form.profile));
  // Profile-bound groups say which profile they edit.
  const heading = $derived(
    form.profile && section.fields.some((spec) => spec.path.startsWith('profiles.*'))
      ? `${t(section.title)}: ${form.profile}`
      : t(section.title),
  );
  const colorNames = $derived(form.schema.color_names);
  const profileNotes = $derived(form.profileNotes(form.profile));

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
    availableNotes={item.spec.type === 'note-list' ? profileNotes : []}
    inactive={form.inactiveGate(item.spec) !== null}
    onchange={(next) => form.set(item.path, next)}
    onreset={() => form.reset(item.path)}
  />
{/snippet}

{#if all.length > 0}
  <section
    class={{ section: true, folded }}
    data-testid={`section-${section.group}`}
    aria-labelledby={`title-${section.group}`}
    aria-current={selected ? 'true' : undefined}
  >
    {#if !folded}
      <h3 id={`title-${section.group}`}>
        <button type="button" class="pick-group" onclick={() => onSelect?.()}>{heading}</button>
      </h3>
    {/if}
    {#if !folded && (note ?? section.description)}<p class="description">{t(note ?? section.description ?? '')}</p>{/if}
    {#if optional && tablePath && !declared}
      <p class="condition" role="note" data-testid={`absent-${section.group}`}>{t(optional.absent)}</p>
      <div class="table-actions">
        <button
          type="button"
          class="primary"
          onclick={() => form.declare(tablePath, optional.activateKey)}
        >
          {t(optional.activate)}
        </button>
      </div>
    {/if}
    {#if gate}
      <p class="condition" role="note" data-testid={`gate-${section.group}`}>
        {t(gate.note)}
        {#if gate.field === 'graphs.standard'}<WiringLink config={form.store.config} />{/if}
      </p>
    {/if}

    {#if basic.length > 0}
      <div class="fields">
        {#each basic as item (item.path)}
          {@render row(item)}
        {/each}
      </div>
    {/if}

    {#if optional && tablePath && declared}
      <div class="table-actions">
        <button type="button" onclick={() => form.removeTable(tablePath)}>{t(optional.remove)}</button>
      </div>
    {/if}

    {#if advanced.length > 0}
      <details class="advanced" open={advancedOpen} data-testid={`advanced-${section.group}`}>
        <summary id={folded ? `title-${section.group}` : undefined}>
          {folded ? `${heading}: Details` : 'Details'} ({advanced.length})
        </summary>
        <div class="fields">
          {#each advanced as item (item.path)}
            {@render row(item)}
          {/each}
        </div>
      </details>
    {/if}
  </section>
{/if}

<style>
  .section {
    display: grid;
    gap: 0.75rem;
    padding: 1rem 1.25rem;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
  }

  .folded {
    padding: 0.5rem 1.25rem;
  }

  h3 {
    margin: 0;
    font-size: 1.1rem;
    font-weight: 500;
  }

  .pick-group {
    all: unset;
    cursor: pointer;
    font: inherit;
  }

  .description {
    margin: -0.4rem 0 0;
    color: var(--text-muted);
    font-size: 0.9rem;
  }

  .fields {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(14rem, 1fr));
    gap: 0.9rem 1.5rem;
    align-items: start;
  }

  /* Not ".gate": app.css uses that for the full-screen login. */
  .condition {
    margin: 0;
    padding: 0.5rem 0.75rem;
    border: 1px solid var(--warning);
    border-radius: var(--radius);
    font-size: 0.9rem;
  }

  .table-actions {
    display: flex;
    gap: 0.5rem;
  }

  .advanced {
    display: grid;
    gap: 0.75rem;
  }

  summary {
    cursor: pointer;
    font-size: 0.9rem;
    color: var(--text-muted);
  }

  .advanced[open] summary {
    margin-bottom: 0.75rem;
  }
</style>
