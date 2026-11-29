<script lang="ts">
  import { onMount } from 'svelte';

  import { ApiError, type ApiClient } from './api';
  import type { ConfigStore } from './configStore.svelte';
  import SettingsPanel from './settings/SettingsPanel.svelte';

  let {
    api,
    onAuthChange,
    configStore,
  }: {
    api: ApiClient;
    onAuthChange?: () => void;
    /** Shared state; with it the catalog's global fields are offered here. */
    configStore?: ConfigStore;
  } = $props();

  let loading = $state(true);
  let busy = $state(false);
  let message = $state<{ ok: boolean; text: string } | null>(null);

  let rate = $state(25);
  let burst = $state(10);
  let level = $state('INFO');
  let pinEnabled = $state(false);
  let pin = $state('');
  let pinSet = $state(false);

  let mcpWrite = $state(false);
  let mcpAllowCommands = $state(false);
  let tokenSet = $state(false);
  let tokenDraft = $state('');
  let tokenCleared = $state(false);
  let revealedToken = $state('');
  let copied = $state<'url' | 'snippet' | 'token' | null>(null);

  let powerEnabled = $state(true);
  let powerCombo = $state(true);
  let holdControls = $state<string[]>(['ma', 'off']);
  let confirmControl = $state('please_big');
  let confirmPresses = $state(2);
  let confirming = $state(false);
  let powerBusy = $state(false);
  let shuttingDown = $state(false);
  let powerError = $state<string | null>(null);

  const CONTROL_LABELS: Record<string, string> = {
    ma: 'MA',
    off: 'Off',
    please_big: 'Please',
  };

  function controlLabel(control: string): string {
    return CONTROL_LABELS[control] ?? control;
  }

  let comboHint = $derived(
    !powerEnabled
      ? 'Herunterfahren ist in [power] abgeschaltet.'
      : powerCombo
        ? `Am Cherry: ${holdControls.map(controlLabel).join(' + ')} gedrückt halten und dabei ` +
          `${confirmPresses}× ${controlLabel(confirmControl)} drücken. ` +
          'Die onPC zeigt jeden Schritt im System Monitor.'
        : 'Die Cherry-Tastenkombination ist in [power] abgeschaltet.',
  );

  const mcpUrl = $derived(`${window.location.origin}/mcp`);
  const snippetToken = $derived(tokenDraft.length > 0 ? tokenDraft : '<token>');
  const clientSnippet = $derived(
    JSON.stringify(
      {
        mcpServers: {
          ma2pi: {
            url: mcpUrl,
            headers: { Authorization: `Bearer ${snippetToken}` },
          },
        },
      },
      null,
      2,
    ),
  );
  const tokenWillBeSet = $derived(tokenCleared ? false : tokenSet || tokenDraft.length > 0);
  const showPinTokenHint = $derived(pinEnabled && pinSet && !tokenWillBeSet);

  function generateMcpToken(): void {
    const bytes = new Uint8Array(32);
    crypto.getRandomValues(bytes);
    let binary = '';
    for (const byte of bytes) binary += String.fromCharCode(byte);
    const token = btoa(binary).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '');
    tokenDraft = token;
    revealedToken = token;
    tokenCleared = false;
  }

  function clearMcpToken(): void {
    tokenDraft = '';
    revealedToken = '';
    tokenCleared = true;
  }

  function mcpPatch(): Record<string, unknown> {
    const mcp: Record<string, unknown> = {
      write: mcpWrite,
      allow_commands: mcpAllowCommands,
    };
    if (tokenCleared) mcp.token = '';
    else if (tokenDraft) mcp.token = tokenDraft;
    return mcp;
  }

  async function copyText(text: string, what: 'url' | 'snippet' | 'token'): Promise<void> {
    try {
      await navigator.clipboard.writeText(text);
      copied = what;
    } catch {
      copied = null;
    }
  }

  function errorText(error: unknown): string {
    if (error instanceof ApiError) return error.detail || error.message;
    if (error instanceof Error) return error.message;
    return 'Unbekannter Fehler';
  }

  onMount(async () => {
    void configStore?.load();
    try {
      const config = await api.config();
      const rateLimit = (config.rate_limit ?? {}) as Record<string, unknown>;
      const logging = (config.logging ?? {}) as Record<string, unknown>;
      const web = (config.web ?? {}) as Record<string, unknown>;
      const mcp = (config.mcp ?? {}) as Record<string, unknown>;
      const power = (config.power ?? {}) as Record<string, unknown>;
      rate = Number(rateLimit.messages_per_second ?? 25);
      burst = Number(rateLimit.burst ?? 10);
      level = String(logging.level ?? 'INFO');
      pinEnabled = Boolean(web.pin_enabled ?? false);
      pinSet = Boolean(web.pin_set ?? false);
      mcpWrite = Boolean(mcp.write ?? false);
      mcpAllowCommands = Boolean(mcp.allow_commands ?? false);
      tokenSet = Boolean(mcp.token_set ?? false);
      powerEnabled = Boolean(power.enabled ?? true);
      powerCombo = Boolean(power.combo ?? true);
      if (Array.isArray(power.hold_controls)) {
        holdControls = power.hold_controls.map(String);
      }
      confirmControl = String(power.confirm_control ?? 'please_big');
      confirmPresses = Number(power.confirm_presses ?? 2);
    } catch (error) {
      message = { ok: false, text: errorText(error) };
    } finally {
      loading = false;
    }
  });

  async function saveSettings(): Promise<void> {
    busy = true;
    message = null;
    try {
      await api.updateConfig({
        rate_limit: {
          messages_per_second: Number(rate),
          burst: Number(burst),
        },
        logging: { level },
        web: {
          pin_enabled: pinEnabled,
          ...(pin ? { pin } : {}),
        },
        mcp: mcpPatch(),
      });
      if (pin) {
        pinSet = true;
        pin = '';
      }
      if (tokenCleared) tokenSet = false;
      else if (tokenDraft) tokenSet = true;
      tokenDraft = '';
      revealedToken = '';
      tokenCleared = false;
      message = { ok: true, text: 'Einstellungen gespeichert.' };
      onAuthChange?.();
    } catch (error) {
      message = { ok: false, text: errorText(error) };
    } finally {
      busy = false;
    }
  }

  async function shutdown(): Promise<void> {
    powerBusy = true;
    powerError = null;
    try {
      await api.shutdown();
      shuttingDown = true;
      confirming = false;
    } catch (error) {
      powerError = errorText(error);
    } finally {
      powerBusy = false;
    }
  }
</script>

<section class="page">
  <h1>Einstellungen</h1>

  {#if loading}
    <p class="muted">Lade Einstellungen …</p>
  {:else}
    <h2>PIN-Sperre</h2>
    <form class="form" onsubmit={(event) => event.preventDefault()}>
      <label for="pin-enabled">PIN aktiv</label>
      <input id="pin-enabled" type="checkbox" bind:checked={pinEnabled} />

      <label for="pin">Neue PIN</label>
      <input
        id="pin"
        type="password"
        inputmode="numeric"
        maxlength="12"
        placeholder={pinSet ? '•••••• (unverändert)' : '4–12 Ziffern'}
        bind:value={pin}
      />
      <p class="hint">
        Die PIN schützt Oberfläche und API. Sie wird nur geschrieben und nie
        zurückgegeben. Ohne PIN ist die Oberfläche im LAN offen; die Oberfläche
        warnt oben, solange keine PIN gesetzt ist.
      </p>

      <h2>KI-Zugriff (MCP)</h2>
      <label for="mcp-write">KI darf speichern</label>
      <input id="mcp-write" type="checkbox" bind:checked={mcpWrite} />
      <p class="hint">
        Standard aus. Lesen und Prüfen geht immer; Speichern von Belegungen und
        Verdrahtung nur, wenn dieser Schalter an ist.
      </p>

      <label for="mcp-allow-commands">Freie MA-Befehle</label>
      <input
        id="mcp-allow-commands"
        type="checkbox"
        bind:checked={mcpAllowCommands}
        disabled={!mcpWrite}
      />
      <p class="hint">
        Eine Taste kann eine frei getippte Befehlszeile wie
        <code>Go Exec 1.1</code> an die grandMA2 senden. Das ist mächtiger als
        Hardkeys oder Executoren und bleibt deshalb ein eigener Schalter.
        {#if !mcpWrite}
          Nur bedienbar, wenn „KI darf speichern“ eingeschaltet ist.
        {/if}
      </p>

      <label for="mcp-token">Neues Token</label>
      <input
        id="mcp-token"
        type="password"
        autocomplete="new-password"
        placeholder={tokenSet ? '•••••• (unverändert)' : 'Token (mind. 16 Zeichen)'}
        bind:value={tokenDraft}
        oninput={() => {
          revealedToken = '';
          tokenCleared = false;
        }}
      />
      <p class="hint">
        <span data-testid="mcp-token-status">{tokenSet ? 'gesetzt' : 'nicht gesetzt'}</span>.
        Das Token wird nur geschrieben und nie zurückgegeben.
      </p>
      <div class="mcp-row">
        <button type="button" onclick={generateMcpToken}>Token erzeugen</button>
        <button type="button" onclick={clearMcpToken} disabled={!tokenSet && !tokenDraft && !tokenCleared}>
          Token entfernen
        </button>
      </div>
      {#if revealedToken}
        <div class="mcp-reveal">
          <p>
            Erzeugtes Token (jetzt kopieren, nach dem Speichern nicht mehr sichtbar):
          </p>
          <code data-testid="mcp-generated-token">{revealedToken}</code>
          <button type="button" onclick={() => copyText(revealedToken, 'token')}>
            {copied === 'token' ? 'Kopiert' : 'Token kopieren'}
          </button>
        </div>
      {/if}

      {#if showPinTokenHint}
        <p class="mcp-warn" role="note" data-testid="mcp-pin-token-hint">
          Die PIN der Oberfläche ist aktiv und kein Token gesetzt. Der Server
          lehnt MCP-Zugriffe dann mit 401 ab; ein Token ist nötig, bevor ein
          Agent <code>/mcp</code> erreicht.
        </p>
      {/if}

      <label for="mcp-url">MCP-URL</label>
      <div class="mcp-copy">
        <code id="mcp-url" data-testid="mcp-url">{mcpUrl}</code>
        <button type="button" onclick={() => copyText(mcpUrl, 'url')}>
          {copied === 'url' ? 'Kopiert' : 'URL kopieren'}
        </button>
      </div>

      <label for="mcp-snippet">Client-Konfiguration</label>
      <div class="mcp-copy mcp-snippet-wrap">
        <pre id="mcp-snippet" data-testid="mcp-client-snippet">{clientSnippet}</pre>
        <button type="button" onclick={() => copyText(clientSnippet, 'snippet')}>
          {copied === 'snippet' ? 'Kopiert' : 'Snippet kopieren'}
        </button>
      </div>

      <h2>Rate &amp; Logging</h2>
      <label for="rate">Frames pro Sekunde</label>
      <input id="rate" type="number" min="5" max="40" bind:value={rate} />

      <label for="burst">Burst</label>
      <input id="burst" type="number" min="1" bind:value={burst} />

      <label for="level">Log-Level</label>
      <select id="level" bind:value={level}>
        <option value="DEBUG">DEBUG</option>
        <option value="INFO">INFO</option>
        <option value="WARNING">WARNING</option>
        <option value="ERROR">ERROR</option>
        <option value="CRITICAL">CRITICAL</option>
      </select>

      <div class="actions">
        <button type="button" onclick={saveSettings} disabled={busy}>Einstellungen speichern</button>
      </div>
    </form>

    {#if message}
      <p class={['message', { error: !message.ok }]} role={message.ok ? 'status' : 'alert'}>
        {message.text}
      </p>
    {/if}

    <h2>Raspberry Pi</h2>
    <div class="power">
      {#if shuttingDown}
        <p class="message" role="status">
          Der Pi fährt herunter. Den Strom erst trennen, wenn die grüne LED am Pi
          aus ist (etwa 20 Sekunden).
        </p>
      {:else if confirming}
        <p>
          Pi wirklich herunterfahren? Er startet erst wieder, wenn der Strom
          getrennt und neu verbunden wird.
        </p>
        <div class="power-actions">
          <button type="button" class="danger" onclick={shutdown} disabled={powerBusy}>
            Ja, herunterfahren
          </button>
          <button type="button" onclick={() => (confirming = false)} disabled={powerBusy}>
            Abbrechen
          </button>
        </div>
      {:else}
        <div class="power-actions">
          <button
            type="button"
            class="danger"
            onclick={() => (confirming = true)}
            disabled={!powerEnabled}
          >
            Pi herunterfahren
          </button>
        </div>
      {/if}
      {#if powerError}
        <p class="message error" role="alert">{powerError}</p>
      {/if}
      <p class="muted">{comboHint}</p>
    </div>

    {#if configStore}
      <SettingsPanel store={configStore} id="general" title="Allgemein" scope="global" />
    {/if}
  {/if}
</section>

<style>
  .mcp-row,
  .mcp-copy,
  .mcp-reveal {
    grid-column: 2;
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    align-items: center;
  }

  .mcp-reveal {
    flex-direction: column;
    align-items: stretch;
  }

  .mcp-reveal p {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.9rem;
  }

  .mcp-copy code,
  .mcp-reveal code {
    font-family: var(--font-mono);
    font-size: 0.85rem;
    overflow-wrap: anywhere;
  }

  .mcp-snippet-wrap {
    align-items: flex-start;
  }

  .mcp-snippet-wrap pre {
    margin: 0;
    flex: 1 1 16rem;
    padding: 0.5rem 0.6rem;
    background: var(--surface-inset);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    font-family: var(--font-mono);
    font-size: 0.8rem;
    white-space: pre-wrap;
    overflow-x: auto;
  }

  .mcp-warn {
    grid-column: 1 / -1;
    margin: 0.25rem 0;
    padding: 0.5rem 0.75rem;
    background: var(--warning-bg);
    border: 1px solid var(--warning);
    border-radius: var(--radius);
    color: var(--warning);
    font-size: 0.9rem;
  }

  @media (max-width: 900px) {
    .mcp-row,
    .mcp-copy,
    .mcp-reveal {
      grid-column: 1;
    }
  }
</style>
