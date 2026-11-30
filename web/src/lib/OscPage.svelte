<script lang="ts">
  import { onMount } from 'svelte';

  import type { ApiClient } from './api';
  import ChoiceMenu from './ChoiceMenu.svelte';
  import { t } from './locale.svelte';
  import { errorMessage, notify } from './notify.svelte';
  import { classifyRoutes, type MscProtocolId, type OscRoute } from './oscTemplates';

  let { api }: { api: ApiClient } = $props();

  interface CommandDraft {
    key: number;
    match: string;
    text: string;
  }

  /** The MA2 host from the connection settings; only shown as placeholder. */
  let ma2Host = $state('');
  let loading = $state(true);

  let oscEnabled = $state(false);
  let oscBind = $state('0.0.0.0');
  let oscPort = $state(8000);
  let oscAllowCommands = $state(false);
  let mscHost = $state('');
  let mscPort = $state(6004);
  let mscEnabled = $state(false);
  let mscMode = $state<'cue' | 'exec_page'>('cue');
  let dialect = $state<'qlab' | 'cue' | 'both'>('qlab');
  let commands = $state<CommandDraft[]>([]);
  /** MSC rows that are not a known protocol. Saved back unchanged. */
  let extraMsc = $state<OscRoute[]>([]);
  let oscBusy = $state(false);

  let nextKey = 0;

  const hasCommand = $derived(commands.some((row) => row.text.trim() !== ''));

  function errorText(error: unknown): string {
    return errorMessage(error, 'Unbekannter Fehler');
  }

  function protocolsFor(value: typeof dialect): MscProtocolId[] {
    if (value === 'both') return ['qlab', 'cue'];
    return [value];
  }

  function dialectFor(ids: MscProtocolId[]): typeof dialect {
    const qlab = ids.includes('qlab');
    const cue = ids.includes('cue');
    if (qlab && cue) return 'both';
    if (cue) return 'cue';
    return 'qlab';
  }

  function oscPayload(): Record<string, unknown> {
    return {
      enabled: oscEnabled,
      bind: oscBind,
      port: Number(oscPort),
      allow_commands: oscAllowCommands,
      msc: {
        host: mscHost.trim() || null,
        port: Number(mscPort),
        enabled: mscEnabled,
        mode: mscMode,
        protocols: protocolsFor(dialect),
      },
      routes: [
        ...commands.map((row) => ({
          match: row.match.trim(),
          via: 'command',
          text: row.text,
        })),
        ...extraMsc,
      ],
    };
  }

  function loadOsc(raw: unknown): void {
    const osc = (raw ?? {}) as Record<string, unknown>;
    const msc = (osc.msc ?? {}) as Record<string, unknown>;
    const routes = Array.isArray(osc.routes) ? (osc.routes as OscRoute[]) : [];
    const classified = classifyRoutes(routes, msc);
    oscEnabled = Boolean(osc.enabled);
    oscBind = String(osc.bind ?? '0.0.0.0');
    oscPort = Number(osc.port ?? 8000);
    oscAllowCommands = Boolean(osc.allow_commands);
    mscHost = String(msc.host ?? '');
    mscPort = Number(msc.port ?? 6004);
    mscEnabled = typeof msc.enabled === 'boolean' ? msc.enabled : classified.protocols.length > 0;
    mscMode = msc.mode === 'exec_page' ? 'exec_page' : 'cue';
    dialect = dialectFor(classified.protocols);
    commands = classified.commands.map((route) => ({
      key: nextKey++,
      match: route.match,
      text: route.text ?? '',
    }));
    extraMsc = classified.extraMsc;
  }

  onMount(async () => {
    try {
      const config = await api.config();
      const ma2 = (config.ma2 ?? {}) as Record<string, unknown>;
      ma2Host = String(ma2.host ?? '');
      loadOsc(config.osc);
    } catch (error) {
      notify.error({ title: 'Laden fehlgeschlagen', text: errorText(error) });
    } finally {
      loading = false;
    }
  });

  async function saveOsc(): Promise<void> {
    oscBusy = true;
    try {
      await api.updateConfig({ osc: oscPayload() });
      notify.success({ title: 'Gespeichert', text: t('OSC-Einstellungen gespeichert.') });
    } catch (error) {
      notify.error({ title: 'Speichern fehlgeschlagen', text: errorText(error) });
    } finally {
      oscBusy = false;
    }
  }

  function addCommand(): void {
    commands = [...commands, { key: nextKey++, match: '/cmd', text: '$1' }];
  }

  function removeCommand(key: number): void {
    commands = commands.filter((row) => row.key !== key);
  }
</script>

<section class="page">
  <h1>{t('OSC-Empfänger')}</h1>

  {#if loading}
    <p class="muted">{t('Lade Konfiguration …')}</p>
  {:else}
    <form onsubmit={(event) => event.preventDefault()}>
      <div class="form">
        <label for="osc-enabled">{t('OSC aktiv')}</label>
        <input id="osc-enabled" bind:checked={oscEnabled} type="checkbox" />

        <label for="osc-port">{t('OSC-Port (UDP)')}</label>
        <input id="osc-port" bind:value={oscPort} type="number" min="1" max="65535" />
        <p class="hint osc-wide">
          {t('Auf diesem Port hört der Pi auf OSC-Nachrichten, zum Beispiel von QLab.')}
        </p>
      </div>

      <details class="osc-fold" open>
        <summary>
          <span>{t('MSC')}</span>
          <span class="fold-state">{mscEnabled ? t('aktiv') : t('aus')}</span>
        </summary>
        <div class="form">
      <label for="osc-msc-enabled">{t('MSC aktiv')}</label>
      <input id="osc-msc-enabled" bind:checked={mscEnabled} type="checkbox" />

      <label id="osc-msc-mode-label" for="osc-msc-mode">{t('MSC-Art')}</label>
      <ChoiceMenu
        id="osc-msc-mode"
        labelledby="osc-msc-mode-label"
        bind:value={mscMode}
        options={[
          { value: 'cue', label: t('Nur Cue') },
          { value: 'exec_page', label: t('Exec.Page aus der Nachricht') },
        ]}
      />
      <p class="hint osc-wide">
        {#if mscMode === 'exec_page'}
          {t(
            'In QLab schickst du /exec/5.1/cue/12/start. 5.1 ist Executor.Seite und wird so ins MSC-Paket geschrieben. Die Konsole steht auf Exec.Page.',
          )}
        {:else}
          {t(
            'In QLab schickst du /cue/12/start, ohne Executor. Dafür steht die Konsole auf MSC In, Exec, Default Only.',
          )}
        {/if}
      </p>

      <label for="osc-msc-host">{t('MSC-Host')}</label>
      <input
        id="osc-msc-host"
        bind:value={mscHost}
        autocomplete="off"
        placeholder={ma2Host || t('Host der MA2')}
      />
      <p class="hint osc-wide">{t('Leer lassen, um den Host der MA2-Verbindung zu verwenden.')}</p>

      <label for="osc-msc-port">{t('MSC-Port')}</label>
      <input
        id="osc-msc-port"
        bind:value={mscPort}
        type="number"
        min="6000"
        max="6100"
      />
      <p class="hint osc-wide">
        {t('MSC geht an die Konsole auf diesem Port. grandMA2 nimmt 6000 bis 6100.')}
      </p>

      <label id="osc-dialect-label" for="osc-dialect">{t('OSC-Befehle')}</label>
      <ChoiceMenu
        id="osc-dialect"
        labelledby="osc-dialect-label"
        bind:value={dialect}
        options={[
          { value: 'qlab', label: t('QLab') },
          { value: 'cue', label: t('Cue-Nummer') },
          { value: 'both', label: t('QLab und Cue-Nummer') },
        ]}
      />
      <p class="hint osc-wide">
        {#if dialect === 'cue'}
          {t(
            mscMode === 'exec_page'
              ? 'Cue-Nummer liest /exec/5.1/cue/12/go, /stop und /off.'
              : 'Cue-Nummer liest /cue/12/go, /stop und /off.',
          )}
        {:else if dialect === 'both'}
          {t(
            'QLab liest /start, /stop, /pause, /resume und /panic. Cue-Nummer liest /go, /stop und /off.',
          )}
        {:else}
          {t(
            mscMode === 'exec_page'
              ? 'QLab liest /exec/5.1/cue/12/start, /stop, /pause, /resume und /panic.'
              : 'QLab liest /cue/12/start, /stop, /pause, /resume und /panic.',
          )}
        {/if}
      </p>
        </div>
      </details>

      <details class="osc-fold" open>
        <summary>
          <span>{t('Befehlszeile')}</span>
          <span class="fold-state">{oscAllowCommands ? t('aktiv') : t('aus')}</span>
        </summary>
        <div class="form">
      <label for="osc-allow-commands">{t('Befehlszeilen erlauben')}</label>
      <input id="osc-allow-commands" bind:checked={oscAllowCommands} type="checkbox" />
      <p class="hint osc-wide">
        {t(
          'Links steht die OSC-Adresse, die ankommt. Rechts steht der Befehl, den die Konsole ausführt. {name} stammt aus der Adresse, $1 ist das erste OSC-Argument. Ohne den Schalter werden die Zeilen abgelehnt.',
        )}
      </p>
      {#if hasCommand && !oscAllowCommands}
        <p class="hint osc-warn osc-wide" role="status">
          {t('Mindestens eine Befehlszeile ist eingetragen, aber „Befehlszeilen erlauben“ ist aus.')}
        </p>
      {/if}

      {#if commands.length === 0}
        <p class="hint osc-wide">{t('Keine Befehlszeilen.')}</p>
      {/if}

      {#each commands as row (row.key)}
        <div class="osc-command">
          <label class="osc-field osc-match">
            <span>{t('OSC-Adresse')}</span>
            <input bind:value={row.match} autocomplete="off" placeholder="/cmd" />
          </label>
          <label class="osc-field osc-match">
            <span>{t('Konsolenbefehl')}</span>
            <input bind:value={row.text} autocomplete="off" placeholder="Go Executor 1.5" />
          </label>
          <button type="button" class="osc-remove" onclick={() => removeCommand(row.key)}>
            {t('Entfernen')}
          </button>
        </div>
      {/each}

      {#if extraMsc.length > 0}
        <p class="hint osc-wide">
          {t('Zusätzliche MSC-Zeilen aus der Konfiguration bleiben beim Speichern erhalten.')}
        </p>
      {/if}

      <div class="actions">
        <button type="button" onclick={addCommand}>{t('Befehl hinzufügen')}</button>
      </div>
        </div>
      </details>

      <div class="osc-save">
        <p>{t('Speichert Empfänger, MSC und Befehlszeilen.')}</p>
        <button type="button" class="primary" onclick={saveOsc} disabled={oscBusy}>
          {t('Speichern')}
        </button>
      </div>
    </form>
  {/if}
</section>

<style>
  .osc-fold {
    margin-top: 1rem;
    padding: 0.85rem 1rem 1rem;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
  }

  .osc-fold summary {
    cursor: pointer;
    font-size: 1.15rem;
    font-weight: 500;
  }

  .osc-fold[open] summary {
    margin-bottom: 0.85rem;
  }

  .fold-state {
    float: right;
    color: var(--text-muted);
    font-size: 0.85rem;
    font-weight: 400;
  }

  .osc-save {
    position: sticky;
    bottom: 0;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    margin-top: 1rem;
    padding: 0.5rem 0.75rem;
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    background: var(--surface);
  }

  .osc-save p {
    margin: 0;
    color: var(--text-muted);
  }

  .primary:not(:disabled) {
    background: var(--accent);
    color: var(--on-accent);
  }

  .osc-wide {
    grid-column: 1 / -1;
  }

  .osc-warn {
    color: var(--warning, inherit);
    font-weight: 600;
  }

  .osc-command {
    grid-column: 1 / -1;
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 0.5rem 0.75rem;
    padding: 0.75rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    min-width: 0;
  }

  .osc-field {
    display: flex;
    flex-direction: column;
    gap: 0.25rem;
    min-width: 0;
    font-size: 0.85rem;
  }

  .osc-field.osc-match {
    flex: 1 1 12rem;
  }

  .osc-field.osc-match input {
    width: 100%;
  }
</style>
