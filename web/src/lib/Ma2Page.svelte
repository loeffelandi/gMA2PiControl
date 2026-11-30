<script lang="ts">
  import { onMount } from 'svelte';

  import type { ApiClient } from './api';
  import { t, tFill } from './locale.svelte';
  import { errorMessage, notify } from './notify.svelte';

  let { api }: { api: ApiClient } = $props();

  let host = $state('');
  let port = $state(80);
  let path = $state('/?ma=1');
  let username = $state('');
  let password = $state('');
  let passwordSet = $state(false);
  let loading = $state(true);
  let busy = $state(false);

  function errorText(error: unknown): string {
    return errorMessage(error, 'Unbekannter Fehler');
  }

  function credentials(): Record<string, unknown> {
    return {
      host,
      port: Number(port),
      path,
      username,
      ...(password ? { password } : {}),
    };
  }

  onMount(async () => {
    try {
      const config = await api.config();
      const ma2 = (config.ma2 ?? {}) as Record<string, unknown>;
      host = String(ma2.host ?? '');
      port = Number(ma2.port ?? 80);
      path = String(ma2.path ?? '/?ma=1');
      username = String(ma2.username ?? '');
      passwordSet = Boolean(ma2.password_set);
    } catch (error) {
      notify.error({ title: 'Laden fehlgeschlagen', text: errorText(error) });
    } finally {
      loading = false;
    }
  });

  async function test(): Promise<void> {
    busy = true;
    try {
      const result = await api.testConnection(credentials());
      notify.success({
        title: t('Verbindung erfolgreich'),
        text: tFill('{user} (Session {session})', {
          user: String(result.username),
          session: String(result.session),
        }),
      });
    } catch (error) {
      notify.error({ title: 'Verbindung fehlgeschlagen', text: errorText(error) });
    } finally {
      busy = false;
    }
  }

  async function save(): Promise<void> {
    busy = true;
    try {
      await api.updateConfig({ ma2: credentials() });
      password = '';
      passwordSet = true;
      notify.success({ title: 'Gespeichert', text: t('Zugangsdaten gespeichert.') });
    } catch (error) {
      notify.error({ title: 'Speichern fehlgeschlagen', text: errorText(error) });
    } finally {
      busy = false;
    }
  }
</script>

<section class="page">
  <h1>{t('MA2-Zugangsdaten')}</h1>

  {#if loading}
    <p class="muted">{t('Lade Konfiguration …')}</p>
  {:else}
    <form class="form" onsubmit={(event) => event.preventDefault()}>
      <label for="ma2-host">{t('Host')}</label>
      <input id="ma2-host" bind:value={host} autocomplete="off" />

      <label for="ma2-port">{t('Port')}</label>
      <input id="ma2-port" bind:value={port} type="number" min="1" max="65535" />

      <label for="ma2-path">{t('Pfad')}</label>
      <input id="ma2-path" bind:value={path} autocomplete="off" />

      <label for="ma2-user">{t('Benutzer')}</label>
      <input id="ma2-user" bind:value={username} autocomplete="username" />

      <label for="ma2-password">{t('Passwort')}</label>
      <input
        id="ma2-password"
        bind:value={password}
        type="password"
        autocomplete="new-password"
        placeholder={passwordSet ? t('•••••• (unverändert)') : t('Passwort')}
      />
      <p class="hint">
        {t('Das Passwort wird nur geschrieben und nie zurückgegeben.')}
        {passwordSet ? t('Aktuell ist ein Passwort gesetzt.') : t('Noch kein Passwort gesetzt.')}
      </p>

      <div class="actions">
        <button type="button" onclick={test} disabled={busy}>{t('Testen')}</button>
        <button type="button" onclick={save} disabled={busy}>{t('Speichern')}</button>
      </div>
    </form>
  {/if}
</section>
