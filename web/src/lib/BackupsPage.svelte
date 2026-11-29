<script lang="ts">
  import { onMount } from 'svelte';

  import type { ApiClient, BackupEntry } from './api';
  import { errorMessage, notify } from './notify.svelte';

  let {
    api,
    onAuthChange,
  }: {
    api: ApiClient;
    onAuthChange?: () => void;
  } = $props();

  let backups = $state<BackupEntry[]>([]);
  let loading = $state(true);
  let busy = $state(false);
  let confirmId = $state<string | null>(null);

  function errorText(error: unknown): string {
    return errorMessage(error, 'Unbekannter Fehler');
  }

  async function reload(): Promise<void> {
    backups = await api.backups();
  }

  onMount(async () => {
    try {
      await reload();
    } catch (error) {
      notify.error({ title: 'Laden fehlgeschlagen', text: errorText(error) });
    } finally {
      loading = false;
    }
  });

  async function createBackup(): Promise<void> {
    busy = true;
    try {
      const entry = await api.createBackup();
      await reload();
      notify.success({ title: 'Backup angelegt', text: `Backup ${entry.id} angelegt.` });
    } catch (error) {
      notify.error({ title: 'Backup fehlgeschlagen', text: errorText(error) });
    } finally {
      busy = false;
    }
  }

  async function restore(): Promise<void> {
    if (!confirmId) return;
    const id = confirmId;
    busy = true;
    try {
      await api.restoreBackup(id);
      confirmId = null;
      notify.success({ title: 'Wiederhergestellt', text: `Backup ${id} wiederhergestellt.` });
      onAuthChange?.();
    } catch (error) {
      notify.error({ title: 'Wiederherstellen fehlgeschlagen', text: errorText(error) });
    } finally {
      busy = false;
    }
  }
</script>

<section class="page table-page">
  <h1>Backups</h1>

  {#if loading}
    <p class="muted">Lade Backups …</p>
  {:else}
    <h2>Konfigurations-Backups</h2>
    <button type="button" onclick={createBackup} disabled={busy}>Backup anlegen</button>

    {#if backups.length}
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>Zeitpunkt</th>
            <th>Größe</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {#each backups as backup (backup.id)}
            <tr>
              <td>
                {backup.id}
                {#if backup.last_good}<span class="muted"> (last-good)</span>{/if}
              </td>
              <td>{backup.modified}</td>
              <td>{backup.size} B</td>
              <td>
                <button type="button" onclick={() => (confirmId = backup.id)} disabled={busy}>
                  Wiederherstellen
                </button>
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    {:else}
      <p class="muted">Noch keine Backups vorhanden.</p>
    {/if}

    {#if confirmId}
      <div class="confirm" data-testid="restore-confirm">
        <p>Backup <strong>{confirmId}</strong> wirklich wiederherstellen?</p>
        <div class="actions">
          <button type="button" onclick={restore} disabled={busy}>Ja, wiederherstellen</button>
          <button type="button" onclick={() => (confirmId = null)} disabled={busy}>Abbrechen</button>
        </div>
      </div>
    {/if}
  {/if}
</section>
