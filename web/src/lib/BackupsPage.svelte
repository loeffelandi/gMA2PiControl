<script lang="ts">
  import { onMount } from 'svelte';

  import type { ApiClient, BackupEntry } from './api';
  import { t, tFill } from './locale.svelte';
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
      notify.success({
        title: 'Backup angelegt',
        text: tFill('Backup {id} angelegt.', { id: entry.id }),
      });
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
      notify.success({
        title: 'Wiederhergestellt',
        text: tFill('Backup {id} wiederhergestellt.', { id }),
      });
      onAuthChange?.();
    } catch (error) {
      notify.error({ title: 'Wiederherstellen fehlgeschlagen', text: errorText(error) });
    } finally {
      busy = false;
    }
  }
</script>

<section class="page table-page">
  <h1>{t('Backups')}</h1>

  {#if loading}
    <p class="muted">{t('Lade Backups …')}</p>
  {:else}
    <h2>{t('Konfigurations-Backups')}</h2>
    <button type="button" onclick={createBackup} disabled={busy}>{t('Backup anlegen')}</button>

    {#if backups.length}
      <table>
        <thead>
          <tr>
            <th>ID</th>
            <th>{t('Zeitpunkt')}</th>
            <th>{t('Größe')}</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {#each backups as backup (backup.id)}
            <tr>
              <td>
                {backup.id}
                {#if backup.last_good}<span class="muted">{t(' (last-good)')}</span>{/if}
              </td>
              <td>{backup.modified}</td>
              <td>{backup.size} B</td>
              <td>
                <button type="button" onclick={() => (confirmId = backup.id)} disabled={busy}>
                  {t('Wiederherstellen')}
                </button>
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    {:else}
      <p class="muted">{t('Noch keine Backups vorhanden.')}</p>
    {/if}

    {#if confirmId}
      <div class="confirm" data-testid="restore-confirm">
        <p>{tFill('Backup {id} wirklich wiederherstellen?', { id: confirmId })}</p>
        <div class="actions">
          <button type="button" onclick={restore} disabled={busy}>{t('Ja, wiederherstellen')}</button>
          <button type="button" onclick={() => (confirmId = null)} disabled={busy}>{t('Abbrechen')}</button>
        </div>
      </div>
    {/if}
  {/if}
</section>
