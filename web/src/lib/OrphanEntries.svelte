<script lang="ts">
  import type { ConfigStore } from './configStore.svelte';
  import { t, tFill } from './locale.svelte';

  /**
   * Entries that no connected device accounts for: assignments of a control that
   * is not there, and screen-encoder slots without an encoder.  Nothing uses
   * them, so the only thing to do is to remove them.
   */
  interface Props {
    store: ConfigStore;
    /** Heading level text; the devices tab shows it under "Ohne Gerät". */
    title?: string;
  }

  let { store, title = 'Einträge ohne verbundenes Gerät' }: Props = $props();

  const entries = $derived(store.orphans);
</script>

{#if entries.length}
  <section class="orphans" data-testid="orphan-entries">
    <h2>{t(title)}</h2>
    <p class="muted">
      {t('Diese Einträge gehören zu keinem erkannten Gerät und wirken nicht. Du kannst sie entfernen.')}
    </p>
    <table>
      <tbody>
        {#each entries as entry (entry.id)}
          <tr data-orphan={entry.id}>
            <td>{entry.control}</td>
            <td>{entry.text}</td>
            <td>
              <button
                type="button"
                class="danger"
                aria-label={tFill('Entfernen {control}', { control: entry.control })}
                onclick={() => void store.removeOrphanEntry(entry).catch(() => undefined)}
              >
                {t('Entfernen')}
              </button>
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </section>
{/if}

<style>
  .orphans h2,
  .orphans p {
    margin: 0 0 0.5rem;
  }

  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.8rem;
  }

  td {
    padding: 0.3rem 0.4rem;
    border-bottom: 1px solid var(--border);
    text-align: left;
  }
</style>
