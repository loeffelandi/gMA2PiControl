<script lang="ts">
  import { SaveError, type ConfigStore } from './configStore.svelte';
  import { controlsOf } from './deviceControls';
  import type { BankSelectRow } from './bankSelect';

  interface Props {
    store: ConfigStore;
  }

  let { store }: Props = $props();

  // Only devices that switch banks in software can be a target.
  const softwareDevices = $derived(
    store.devices
      .map((entry) => entry.name)
      .filter((name) => store.config?.mapping?.device_banks?.[name]?.software_banks === true),
  );
  const controlIds = $derived([
    ...new Set(store.devices.flatMap((entry) => controlsOf(entry).map((control) => control.id))),
  ]);

  const storedModifier = $derived<string>(store.config?.mapping?.bank_select?.modifier ?? '');
  const storedRows = $derived<BankSelectRow[]>(
    (store.config?.mapping?.bank_select?.assign ?? []).map((row: BankSelectRow) => ({ ...row })),
  );
  const modifiers = $derived(Object.keys(store.config?.mapping?.modifiers ?? {}));

  let draft = $state.raw<{ modifier: string; rows: BankSelectRow[] } | null>(null);
  let saving = $state(false);
  let message = $state<string | null>(null);

  const modifier = $derived(draft?.modifier ?? storedModifier);
  const rows = $derived(draft?.rows ?? storedRows);

  function edit(change: Partial<{ modifier: string; rows: BankSelectRow[] }>): void {
    draft = { modifier, rows, ...change };
  }

  function setRow(index: number, change: Partial<BankSelectRow>): void {
    edit({ rows: rows.map((row, at) => (at === index ? { ...row, ...change } : row)) });
  }

  function addRow(): void {
    edit({ rows: [...rows, { control: '', device: softwareDevices[0] ?? '', bank: 1 }] });
  }

  function removeRow(index: number): void {
    edit({ rows: rows.filter((_, at) => at !== index) });
  }

  async function save(): Promise<void> {
    if (saving) return;
    saving = true;
    message = null;
    try {
      await store.saveBankSelect({ modifier, assign: rows });
      draft = null;
    } catch (cause) {
      // The store already holds the message; keep the draft for correction.
      if (!(cause instanceof SaveError)) {
        message = cause instanceof Error ? cause.message : 'Speichern fehlgeschlagen';
      }
    } finally {
      saving = false;
    }
  }
</script>

{#if softwareDevices.length}
  <section class="bank-select" data-testid="bank-select">
    <h3>Bank umschalten</h3>
    <p class="hint">
      Diese Tasten schalten die Bank in der Software um; das Gerät bleibt auf seiner Bank.
    </p>
    <label class="modifier">
      Modifier
      <select
        value={modifier}
        onchange={(event) => edit({ modifier: event.currentTarget.value })}
      >
        <option value="">ohne Modifier</option>
        {#each modifiers as name (name)}
          <option value={name}>{name}</option>
        {/each}
      </select>
    </label>

    <datalist id="bank-select-controls">
      {#each controlIds as id (id)}
        <option value={id}></option>
      {/each}
    </datalist>

    {#each rows as row, index (index)}
      <div class="row" data-testid="bank-select-row">
        <input
          aria-label="Taste"
          list="bank-select-controls"
          value={row.control}
          oninput={(event) => setRow(index, { control: event.currentTarget.value })}
        />
        <select
          aria-label="Gerät"
          value={row.device}
          onchange={(event) => setRow(index, { device: event.currentTarget.value })}
        >
          {#each softwareDevices as name (name)}
            <option value={name}>{name}</option>
          {/each}
        </select>
        <input
          type="number"
          min="1"
          aria-label="Bank"
          value={row.bank}
          oninput={(event) => setRow(index, { bank: event.currentTarget.valueAsNumber })}
        />
        <button type="button" aria-label="Zeile entfernen" onclick={() => removeRow(index)}>
          ×
        </button>
      </div>
    {/each}

    <div class="actions">
      <button type="button" onclick={addRow}>Taste hinzufügen</button>
      <button type="button" disabled={saving || draft === null} onclick={save}>
        Bank-Tasten speichern
      </button>
    </div>
    {#if message}
      <p class="error" role="alert">{message}</p>
    {/if}
  </section>
{/if}

<style>
  .bank-select {
    display: grid;
    gap: 0.5rem;
    margin-top: 1rem;
    font-size: 0.8rem;
  }

  h3,
  .hint {
    margin: 0;
  }

  .hint {
    color: var(--text-muted);
    font-size: 0.75rem;
  }

  .modifier {
    display: grid;
    gap: 0.2rem;
    max-width: 14rem;
    font-size: 0.75rem;
  }

  .row {
    display: grid;
    grid-template-columns: 1fr 1fr 5rem auto;
    gap: 0.4rem;
    max-width: 32rem;
  }

  .actions {
    display: flex;
    gap: 0.5rem;
  }

  .error {
    margin: 0;
    color: var(--danger);
  }

  input,
  select {
    padding: 0.3rem;
    background: var(--surface-inset);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    color: inherit;
  }
</style>
