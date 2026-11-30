<script lang="ts">
  import CircleHelp from '@lucide/svelte/icons/circle-help';
  import Power from '@lucide/svelte/icons/power';
  import PowerOff from '@lucide/svelte/icons/power-off';
  import { onMount } from 'svelte';

  import type { ApiClient } from './api';
  import ChoiceMenu from './ChoiceMenu.svelte';
  import { t, tFill } from './locale.svelte';
  import { errorMessage, notify } from './notify.svelte';
  import { classifyRoutes, type MscProtocolId, type OscRoute } from './oscTemplates';

  let { api }: { api: ApiClient } = $props();

  interface CommandDraft {
    key: number;
    match: string;
    text: string;
  }

  interface TargetDraft {
    key: number;
    host: string;
    port: number;
  }

  interface MessageDraft {
    key: number;
    executor: string;
    address: string;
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
  let mscSend = $state<'all' | 'device' | 'group'>('all');
  let mscDevice = $state(0);
  let mscGroup = $state(1);
  let dialect = $state<'qlab' | 'cue' | 'both'>('qlab');
  let commands = $state<CommandDraft[]>([]);
  /** MSC rows that are not a known protocol. Saved back unchanged. */
  let extraMsc = $state<OscRoute[]>([]);
  let outEnabled = $state(false);
  let outPort = $state(6005);
  let outMode = $state<'cue' | 'exec_page' | 'addresses'>('cue');
  let outDevice = $state(0);
  let outGroup = $state(1);
  let outDialect = $state<'qlab' | 'cue' | 'both'>('qlab');
  let targets = $state<TargetDraft[]>([]);
  let messages = $state<MessageDraft[]>([]);
  let oscBusy = $state(false);

  let nextKey = 0;

  const hasCommand = $derived(commands.some((row) => row.text.trim() !== ''));
  const portsCollide = $derived(Number(outPort) === Number(mscPort));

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
        send: mscSend,
        device: Number(mscDevice),
        group: Number(mscGroup),
      },
      routes: [
        ...commands.map((row) => ({
          match: row.match.trim(),
          via: 'command',
          text: row.text,
        })),
        ...extraMsc,
      ],
      out: {
        enabled: outEnabled,
        port: Number(outPort),
        mode: outMode,
        protocols: protocolsFor(outDialect),
        targets: targets.map((row) => ({
          host: row.host.trim(),
          port: Number(row.port),
        })),
        messages: messages.map((row) => ({
          executor: row.executor.trim(),
          address: row.address.trim(),
        })),
        device: Number(outDevice),
        group: Number(outGroup),
      },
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
    mscSend = msc.send === 'device' || msc.send === 'group' ? msc.send : 'all';
    mscDevice = Number(msc.device ?? 0);
    mscGroup = Number(msc.group ?? 1);
    dialect = dialectFor(classified.protocols);
    commands = classified.commands.map((route) => ({
      key: nextKey++,
      match: route.match,
      text: route.text ?? '',
    }));
    extraMsc = classified.extraMsc;
    loadOut(osc.out);
  }

  function loadOut(raw: unknown): void {
    const out = (raw ?? {}) as Record<string, unknown>;
    const protocols = Array.isArray(out.protocols) ? (out.protocols as MscProtocolId[]) : [];
    outEnabled = Boolean(out.enabled);
    outPort = Number(out.port ?? 6005);
    outMode = out.mode === 'exec_page' || out.mode === 'addresses' ? out.mode : 'cue';
    outDevice = Number(out.device ?? 0);
    outGroup = Number(out.group ?? 1);
    outDialect = dialectFor(protocols);
    targets = (Array.isArray(out.targets) ? out.targets : []).map((item) => {
      const row = item as Record<string, unknown>;
      return { key: nextKey++, host: String(row.host ?? ''), port: Number(row.port ?? 53000) };
    });
    messages = (Array.isArray(out.messages) ? out.messages : []).map((item) => {
      const row = item as Record<string, unknown>;
      return {
        key: nextKey++,
        executor: String(row.executor ?? ''),
        address: String(row.address ?? ''),
      };
    });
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

  function addTarget(): void {
    targets = [...targets, { key: nextKey++, host: '', port: 53000 }];
  }

  function removeTarget(key: number): void {
    targets = targets.filter((row) => row.key !== key);
  }

  function addMessage(): void {
    messages = [...messages, { key: nextKey++, executor: '', address: '/' }];
  }

  function removeMessage(key: number): void {
    messages = messages.filter((row) => row.key !== key);
  }
</script>

<section class="page">
  <h1>{t('OSC')}</h1>

  {#if loading}
    <p class="muted">{t('Lade Konfiguration …')}</p>
  {:else}
    <form onsubmit={(event) => event.preventDefault()}>
      {#snippet foldStatus(active: boolean)}
        <span class={['fold-state', { on: active }]} role="img" aria-label={active ? t('aktiv') : t('aus')}>
          {#if active}
            <Power size={18} aria-hidden="true" />
          {:else}
            <PowerOff size={18} aria-hidden="true" />
          {/if}
        </span>
      {/snippet}
      {#snippet helpTip(label: string, text: string)}
        <button type="button" class="help-tip" aria-label={tFill('Hilfe zu {label}', { label })} data-tip={text}>
          <CircleHelp size={15} aria-hidden="true" />
        </button>
      {/snippet}
      <section class="osc-panel">
      <h2>{t('Eingang')}</h2>
      <p class="osc-sub">{t('OSC wird in MSC gewandelt')}</p>
      <div class="form">
        <label for="osc-enabled">{t('Eingang aktiv')}</label>
        <input id="osc-enabled" bind:checked={oscEnabled} type="checkbox" />

        <span class="label-with-help">
          <label for="osc-port">{t('OSC-Port (UDP)')}</label>
          {@render helpTip(
            t('OSC-Port (UDP)'),
            t('Auf diesem Port hört der Pi auf OSC-Nachrichten, zum Beispiel von QLab.'),
          )}
        </span>
        <input id="osc-port" bind:value={oscPort} type="number" min="1" max="65535" />
      </div>

      <details class="osc-fold" open>
        <summary>
          <span class="fold-title">{t('MSC')} {@render foldStatus(mscEnabled)}</span>
        </summary>
        <div class="form">
      <label for="osc-msc-enabled">{t('MSC aktiv')}</label>
      <input id="osc-msc-enabled" bind:checked={mscEnabled} type="checkbox" />

      <span class="label-with-help">
        <label id="osc-msc-mode-label" for="osc-msc-mode">{t('MSC-Art')}</label>
        {@render helpTip(
          t('MSC-Art'),
          mscMode === 'exec_page'
            ? t(
                'In QLab schickst du /exec/5.1/cue/12/start. 5.1 ist Executor.Seite und wird so ins MSC-Paket geschrieben. Die Konsole steht auf Exec.Page.',
              )
            : t(
                'In QLab schickst du /cue/12/start, ohne Executor. Dafür steht die Konsole auf MSC In, Exec, Default Only.',
              ),
        )}
      </span>
      <ChoiceMenu
        id="osc-msc-mode"
        labelledby="osc-msc-mode-label"
        bind:value={mscMode}
        options={[
          { value: 'cue', label: t('Nur Cue') },
          { value: 'exec_page', label: t('Exec.Page aus der Nachricht') },
        ]}
      />

      <span class="label-with-help">
        <label for="osc-msc-host">{t('MSC-Host')}</label>
        {@render helpTip(t('MSC-Host'), t('Leer lassen, um den Host der MA2-Verbindung zu verwenden.'))}
      </span>
      <input
        id="osc-msc-host"
        bind:value={mscHost}
        autocomplete="off"
        placeholder={ma2Host || t('Host der MA2')}
      />

      <span class="label-with-help">
        <label for="osc-msc-port">{t('MSC-Port')}</label>
        {@render helpTip(
          t('MSC-Port'),
          t('MSC geht an die Konsole auf diesem Port. grandMA2 nimmt 6000 bis 6100.'),
        )}
      </span>
      <input
        id="osc-msc-port"
        bind:value={mscPort}
        type="number"
        min="6000"
        max="6100"
      />

      <label id="osc-msc-send-label" for="osc-msc-send">{t('Senden an')}</label>
      <ChoiceMenu
        id="osc-msc-send"
        labelledby="osc-msc-send-label"
        bind:value={mscSend}
        options={[
          { value: 'all', label: t('Alle') },
          { value: 'device', label: t('Device') },
          { value: 'group', label: t('Group') },
        ]}
      />

      <label for="osc-msc-device">{t('Device')}</label>
      <input id="osc-msc-device" bind:value={mscDevice} type="number" min="0" max="111" />

      <label for="osc-msc-group">{t('Group')}</label>
      <input id="osc-msc-group" bind:value={mscGroup} type="number" min="1" max="15" />

      <span class="label-with-help">
        <label id="osc-dialect-label" for="osc-dialect">{t('OSC-Befehle')}</label>
        {@render helpTip(
          t('OSC-Befehle'),
          dialect === 'cue'
            ? t(
                mscMode === 'exec_page'
                  ? 'Cue-Nummer liest /exec/5.1/cue/12/go, /stop und /off.'
                  : 'Cue-Nummer liest /cue/12/go, /stop und /off.',
              )
            : dialect === 'both'
              ? t(
                  'QLab liest /start, /stop, /pause, /resume und /panic. Cue-Nummer liest /go, /stop und /off.',
                )
              : t(
                  mscMode === 'exec_page'
                    ? 'QLab liest /exec/5.1/cue/12/start, /stop, /pause, /resume und /panic.'
                    : 'QLab liest /cue/12/start, /stop, /pause, /resume und /panic.',
                ),
        )}
      </span>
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
        </div>
      </details>

      <details class="osc-fold" open>
        <summary>
          <span class="fold-title">{t('Befehlszeile')} {@render foldStatus(oscAllowCommands)}</span>
        </summary>
        <div class="form">
      <span class="label-with-help">
        <label for="osc-allow-commands">{t('Befehlszeilen erlauben')}</label>
        {@render helpTip(
          t('Befehlszeilen erlauben'),
          t(
            'Links steht die OSC-Adresse, die ankommt. Rechts steht der Befehl, den die Konsole ausführt. {name} stammt aus der Adresse, $1 ist das erste OSC-Argument. Ohne den Schalter werden die Zeilen abgelehnt.',
          ),
        )}
      </span>
      <input id="osc-allow-commands" bind:checked={oscAllowCommands} type="checkbox" />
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
      </section>

      <section class="osc-panel">
      <h2>{t('Ausgang')}</h2>
      <p class="osc-sub">{t('MSC wird in OSC gewandelt')}</p>
      <details class="osc-fold" open>
        <summary>
          <span class="fold-title">{t('MSC')} {@render foldStatus(outEnabled)}</span>
        </summary>
      <div class="form">
        <label for="osc-out-enabled">{t('Ausgang aktiv')}</label>
        <input id="osc-out-enabled" bind:checked={outEnabled} type="checkbox" />

        <span class="label-with-help">
          <label for="osc-out-port">{t('Lauschport')}</label>
          {@render helpTip(
            t('Lauschport'),
            t('Hier kommt MSC Out der Konsole an. grandMA2 schickt das nur auf 6000 bis 6100.'),
          )}
        </span>
        <input id="osc-out-port" bind:value={outPort} type="number" min="6000" max="6100" />

        <span class="label-with-help">
          <label for="osc-out-device">{t('Device')}</label>
          {@render helpTip(
            t('Device'),
            t('All wird angenommen. Eine fremde Device-ID wird verworfen.'),
          )}
        </span>
        <input id="osc-out-device" bind:value={outDevice} type="number" min="0" max="111" />

        <label for="osc-out-group">{t('Group')}</label>
        <input id="osc-out-group" bind:value={outGroup} type="number" min="1" max="15" />
        {#if portsCollide}
          <p class="hint osc-warn osc-wide" role="status">
            {t(
              'Lauschport und MSC-Port sind gleich. Die Konfiguration bleibt gültig, aber die Konsole sollte MSC Out nicht auf den Port legen, an den der Pi MSC schickt.',
            )}
          </p>
        {/if}

        <span class="label-with-help">
          <label id="osc-out-mode-label" for="osc-out-mode">{t('Art')}</label>
          {@render helpTip(
            t('Art'),
            t(
              'Nur Adressen schickt ausschließlich Go auf einem Executor mit Zeile. Alles andere von der Konsole wird verworfen.',
            ),
          )}
        </span>
        <ChoiceMenu
          id="osc-out-mode"
          labelledby="osc-out-mode-label"
          bind:value={outMode}
          options={[
            { value: 'cue', label: t('Nur Cue') },
            { value: 'exec_page', label: t('Exec.Page aus der Nachricht') },
            { value: 'addresses', label: t('Nur Adressen') },
          ]}
        />

        {#if outMode !== 'addresses'}
        <span class="label-with-help">
          <label id="osc-out-dialect-label" for="osc-out-dialect">{t('Dialekt')}</label>
          {@render helpTip(
            t('Dialekt'),
            t(
              'Go, Stop und Off gehen in den Dialekt. Fader gehen zusätzlich als /exec/Executor.Seite/fader raus. Eine Zeile ersetzt nur das Go: Executor 11.2 schickt nur diese Adresse. Dafür steht MSC Out auf Exec.Page.',
            ),
          )}
        </span>
        <ChoiceMenu
          id="osc-out-dialect"
          labelledby="osc-out-dialect-label"
          bind:value={outDialect}
          options={[
            { value: 'qlab', label: t('QLab') },
            { value: 'cue', label: t('Cue-Nummer') },
            { value: 'both', label: t('QLab und Cue-Nummer') },
          ]}
        />
        {/if}
      </div>

      {#each targets as row (row.key)}
        <div class="osc-command">
          <label class="osc-field osc-match">
            <span>{t('Ziel-Host')}</span>
            <input bind:value={row.host} autocomplete="off" placeholder="192.168.178.20" />
          </label>
          <label class="osc-field osc-match">
            <span>{t('Ziel-Port')}</span>
            <input bind:value={row.port} type="number" min="1" max="65535" />
          </label>
          <button type="button" class="osc-remove" onclick={() => removeTarget(row.key)}>
            {t('Entfernen')}
          </button>
        </div>
      {/each}
      <div class="actions">
        <button type="button" onclick={addTarget}>{t('Ziel hinzufügen')}</button>
      </div>

      {#each messages as row (row.key)}
        <div class="osc-command">
          <label class="osc-field osc-match">
            <span>{t(outMode === 'addresses' ? 'Executor Go' : 'Executor')}</span>
            <input bind:value={row.executor} autocomplete="off" placeholder="11.2" />
          </label>
          <label class="osc-field osc-match">
            <span>{t('OSC-Adresse')}</span>
            <input bind:value={row.address} autocomplete="off" placeholder="/panic" />
          </label>
          <button type="button" class="osc-remove" onclick={() => removeMessage(row.key)}>
            {t('Entfernen')}
          </button>
        </div>
      {/each}
      <div class="actions">
        <button type="button" onclick={addMessage}>{t('Adresse hinzufügen')}</button>
      </div>
      </details>
      </section>

      <div class="osc-save">
        <p>{t('Speichert Eingang und Ausgang.')}</p>
        <button type="button" class="primary" onclick={saveOsc} disabled={oscBusy}>
          {t('Speichern')}
        </button>
      </div>
    </form>
  {/if}
</section>

<style>
  .osc-panel {
    margin-top: 1.4rem;
    padding: 0.85rem 1rem 1rem;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
  }

  .osc-panel > h2 {
    margin: 0;
    font-size: 1.2rem;
  }

  .osc-sub {
    margin: 0.15rem 0 0.85rem;
    padding-bottom: 0.7rem;
    border-bottom: 1px solid var(--border);
    color: var(--text-muted);
    font-size: 0.85rem;
  }

  .osc-panel .osc-fold {
    margin-top: 1rem;
    padding: 0.85rem 0 0;
    border: none;
    border-top: 1px solid var(--border);
    border-radius: 0;
    background: transparent;
  }

  .osc-sub + .osc-fold {
    margin-top: 0;
    padding-top: 0;
    border-top: none;
  }

  .osc-panel .osc-fold summary {
    font-size: 0.95rem;
  }

  .fold-title {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
  }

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
    display: inline-flex;
    color: #8a8a84;
    line-height: 0;
  }

  .fold-state.on {
    color: #3dce6e;
  }

  .label-with-help {
    display: flex;
    align-items: center;
    gap: 0.3rem;
    min-width: 0;
  }

  .help-tip {
    position: relative;
    display: inline-flex;
    flex: none;
    align-items: center;
    justify-content: center;
    width: 1.15rem;
    height: 1.15rem;
    padding: 0;
    border: none;
    background: transparent;
    color: var(--text-muted);
  }

  .help-tip::after {
    content: attr(data-tip);
    position: absolute;
    z-index: 40;
    top: calc(100% + 0.35rem);
    left: 0;
    width: max-content;
    max-width: 22rem;
    padding: 0.45rem 0.6rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--surface-raised);
    color: var(--text);
    font-size: 0.8rem;
    font-weight: 400;
    line-height: 1.4;
    letter-spacing: 0;
    text-align: left;
    text-transform: none;
    white-space: normal;
    pointer-events: none;
    opacity: 0;
    transition: opacity 0.12s 0.15s;
  }

  .help-tip:hover::after,
  .help-tip:focus-visible::after {
    opacity: 1;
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

  .form + .osc-command,
  .actions + .osc-command {
    margin-top: 1.25rem;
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
