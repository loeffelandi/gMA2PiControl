<script lang="ts">
  import type { DeviceEntry } from '../api';
  import Field from '../settings/Field.svelte';
  import type { SettingsForm } from '../settings/form.svelte';
  import { specForPath } from '../settings/layout';

  interface Props {
    form: SettingsForm;
    /** Catalog paths of the selected node; none shows only the save bar. */
    paths?: readonly string[];
    devices?: readonly DeviceEntry[];
  }

  let { form, paths = [], devices }: Props = $props();

  let saving = $state(false);

  const items = $derived(
    paths.flatMap((path) => {
      const spec = specForPath(form.schema, path);
      return spec && !spec.deprecated && form.visible(spec, path) ? [{ spec, path }] : [];
    }),
  );
  const conflicts = $derived(form.noteConflicts(null));
  const count = $derived(Object.keys(form.changes).length);
  const failure = $derived.by(() => {
    const error = form.store.error;
    if (!form.failed || !error) return null;
    const field = form.store.fieldError?.field;
    return field && items.some((item) => item.path === field) ? null : error;
  });

  async function save(): Promise<void> {
    saving = true;
    try {
      await form.save();
    } finally {
      saving = false;
    }
  }
</script>

{#if items.length}
  <div class="fields" data-testid="standard-fields">
    {#each items as { spec, path } (path)}
      <Field
        {spec}
        {path}
        value={form.value(path)}
        stored={form.stored(path)}
        error={form.backendError(path)}
        colorNames={form.schema.color_names}
        noteConflict={conflicts[path] ?? null}
        noteConflicts={conflicts[path] ? [conflicts[path]] : []}
        inactive={form.inactiveGate(spec) !== null}
        {devices}
        onchange={(next) => form.set(path, next)}
        onreset={() => form.reset(path)}
      />
    {/each}
  </div>
{/if}

{#if failure}<p class="error" role="alert">{failure}</p>{/if}

{#if form.dirty}
  <div class="bar" role="status" data-testid="unsaved-standard">
    <span>
      {count === 1 ? '1 ungespeicherte Änderung' : `${count} ungespeicherte Änderungen`}
    </span>
    {#if form.blocked}
      <span class="error" role="alert">Bitte die markierten Felder korrigieren.</span>
    {/if}
    <span class="actions">
      <button type="button" class="primary" disabled={saving || form.store.saving} onclick={() => void save()}>
        Speichern
      </button>
      <button type="button" disabled={saving || form.store.saving} onclick={() => form.discard()}>
        Verwerfen
      </button>
    </span>
  </div>
{/if}

<style>
  .fields {
    display: grid;
    gap: 0.75rem;
  }

  .fields :global(input:not([type='checkbox'])),
  .fields :global(select) {
    font: inherit;
    color: inherit;
    background: var(--surface-inset);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    padding: 0.35rem 0.5rem;
  }

  .fields :global(input[aria-invalid='true']),
  .fields :global(select[aria-invalid='true']) {
    border-color: var(--danger);
  }

  .bar {
    display: grid;
    gap: 0.4rem;
    padding: 0.5rem 0.6rem;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--surface);
  }

  .actions {
    display: flex;
    gap: 0.5rem;
  }

  .error {
    margin: 0;
    color: var(--danger);
  }

  .primary:not(:disabled) {
    background: var(--accent);
    color: var(--on-accent);
  }
</style>
