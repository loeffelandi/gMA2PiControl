<script lang="ts">
  import Activity from '@lucide/svelte/icons/activity';
  import Archive from '@lucide/svelte/icons/archive';
  import Keyboard from '@lucide/svelte/icons/keyboard';
  import LogOut from '@lucide/svelte/icons/log-out';
  import Network from '@lucide/svelte/icons/network';
  import Plug from '@lucide/svelte/icons/plug';
  import Settings from '@lucide/svelte/icons/settings';
  import Workflow from '@lucide/svelte/icons/workflow';
  import { onMount } from 'svelte';

  import { ApiClient, ApiError, type AuthStatus } from './lib/api';
  import { BRAND_PREFIX, BRAND_SUFFIX } from './lib/brand';
  import { ConfigStore } from './lib/configStore.svelte';
  import AdvancedPage from './lib/AdvancedPage.svelte';
  import BackupsPage from './lib/BackupsPage.svelte';
  import DevicesPage from './lib/DevicesPage.svelte';
  import Ma2Page from './lib/Ma2Page.svelte';
  import NetworkPage from './lib/NetworkPage.svelte';
  import PinGate from './lib/PinGate.svelte';
  import StatusPage from './lib/StatusPage.svelte';
  import WiringPage from './lib/WiringPage.svelte';
  import { StatusStore } from './lib/status';
  import NotifyBell from './lib/NotifyBell.svelte';
  import Toasts from './lib/Toasts.svelte';
  import { notify } from './lib/notify.svelte';
  import { provideOpenDevices, type DevicesTarget } from './lib/settings/devicesLink';
  import { provideOpenWiring } from './lib/settings/wiringLink';
  import { provideDevices } from './lib/settings/leds';

  type Page =
    | 'status'
    | 'ma2'
    | 'network'
    | 'devices'
    | 'wiring'
    | 'advanced'
    | 'backups';

  const pages: { id: Page; label: string; icon: typeof Activity }[] = [
    { id: 'status', label: 'Status', icon: Activity },
    { id: 'ma2', label: 'MA2', icon: Plug },
    { id: 'network', label: 'Netzwerk', icon: Network },
    { id: 'devices', label: 'Geräte', icon: Keyboard },
    { id: 'wiring', label: 'Verdrahtung', icon: Workflow },
    { id: 'advanced', label: 'Einstellungen', icon: Settings },
    { id: 'backups', label: 'Backups', icon: Archive },
  ];

  // Draft ids of the settings sections each tab hosts (see `ConfigStore.drafts`).
  const draftIds: Partial<Record<Page, string[]>> = {
    devices: [
      // The LED output of the device settings.
      'devices',
      // The settings of a control's group and its feedback, in the selection panel.
      'control-encoders',
      'control-value-acceleration',
      'control-feedback',
    ],
    // The inspector of the standard scenarios; graph drafts live in `ConfigStore.wiring`.
    wiring: ['standard'],
  };

  const WIRING_HASH = /^#\/wiring(?:\/([a-z0-9_-]+))?$/;
  /** The other tabs have a plain address (`#/devices`), so a reload stays on the tab. */
  const TAB_HASH = /^#\/(ma2|network|devices|advanced|backups)\/?$/;
  /** The retired mapping tab; old bookmarks land on the devices tab. */
  const RETIRED_MAPPING_HASH = /^#\/mapping\/?$/;

  /** The tab and graph an address names; the start page when it names none. */
  function fromAddress(hash: string): { page: Page; graph: string | null } {
    const tab = TAB_HASH.exec(hash);
    if (tab) return { page: tab[1] as Page, graph: null };
    const wiring = WIRING_HASH.exec(hash);
    if (wiring) return { page: 'wiring', graph: wiring[1] ?? null };
    return { page: 'status', graph: null };
  }
  const start = fromAddress(window.location.hash);

  const statusStore = new StatusStore();

  let page = $state<Page>(start.page);
  /** Graph shown in the wiring tab; it is part of the address (`#/wiring/<id>`). */
  let wiringGraph = $state<string | null>(start.graph);
  /** Node a link selected in the wiring tab; forgotten with the next plain tab visit. */
  let wiringNode = $state<string | null>(null);
  /** Control a link selected in the devices tab until the tab has taken it over. */
  let devicesControl = $state<string | null>(null);
  let versionError = $state<string | null>(null);
  let auth = $state<AuthStatus | null>(null);
  let authError = $state<string | null>(null);
  let authLoading = $state(true);
  let liveStarted = false;
  let handlingUnauthorized = false;

  function formatError(error: unknown, fallback: string): string {
    if (error instanceof ApiError) return error.detail || error.message;
    if (error instanceof Error) return error.message;
    return fallback;
  }

  function runVersionCheck(): void {
    api
      .checkVersion()
      .then(() => {
        versionError = null;
        notify.clearKey('version');
      })
      .catch((error: unknown) => {
        versionError = formatError(error, 'Versionsprüfung fehlgeschlagen');
        notify.error({ key: 'version', title: 'Verbindung', text: versionError });
      });
  }

  function startLive(): void {
    if (liveStarted) {
      if (versionError !== null) {
        runVersionCheck();
      }
      return;
    }
    liveStarted = true;
    statusStore.connect();
    runVersionCheck();
  }

  function stopLive(clear = false): void {
    liveStarted = false;
    if (clear) {
      statusStore.reset();
      configStore.reset();
      notify.reset();
    } else {
      statusStore.disconnect();
    }
  }

  function applyAuth(next: AuthStatus): void {
    auth = next;
    authError = null;
    if (!next.pin_enabled || next.authenticated) {
      startLive();
    } else {
      stopLive(true);
    }
  }

  async function refreshAuth(
    options: { initial?: boolean; fallback?: AuthStatus } = {},
  ): Promise<void> {
    if (options.initial) {
      authLoading = true;
    }
    authError = null;
    try {
      const status = await api.authStatus();
      applyAuth({
        pin_enabled: Boolean(status.pin_enabled),
        pin_set: Boolean(status.pin_set ?? status.pin_enabled),
        authenticated: Boolean(status.authenticated),
      });
    } catch (error: unknown) {
      if (options.fallback) {
        applyAuth(options.fallback);
      } else if (auth === null) {
        authError = formatError(error, 'Authentifizierung fehlgeschlagen');
      } else {
        versionError = formatError(error, 'Authentifizierung fehlgeschlagen');
        notify.error({ key: 'version', title: 'Verbindung', text: versionError });
      }
    } finally {
      if (options.initial) {
        authLoading = false;
      }
    }
  }

  function handleUnauthorized(): void {
    if (handlingUnauthorized) return;
    handlingUnauthorized = true;
    stopLive(true);
    versionError = null;
    void refreshAuth({
      fallback: { pin_enabled: true, pin_set: true, authenticated: false },
    }).finally(() => {
      handlingUnauthorized = false;
    });
  }

  const api = new ApiClient({ onUnauthorized: handleUnauthorized });
  // One configuration state for the tabs that edit the configuration.
  const configStore = new ConfigStore(api, statusStore);
  provideDevices(() => configStore.devices);

  function hasDraft(id: Page): boolean {
    if (id === 'wiring' && configStore.wiring.dirty()) return true;
    return (draftIds[id] ?? []).some((draft) => configStore.drafts.dirty(draft));
  }

  /** An address like `#/wiring/layers` opens that graph; other tabs link to it this way. */
  function readHash(): void {
    if (RETIRED_MAPPING_HASH.test(window.location.hash)) {
      page = 'devices';
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
      return;
    }
    const tab = TAB_HASH.exec(window.location.hash);
    if (tab) {
      page = tab[1] as Page;
      return;
    }
    const match = WIRING_HASH.exec(window.location.hash);
    if (!match) return;
    page = 'wiring';
    wiringGraph = match[1] ?? null;
  }

  function selectGraph(id: string | null): void {
    wiringGraph = id;
    wiringNode = null;
  }

  // The address follows the tab: `#/wiring/<id>` on the wiring tab, `#/<tab>` on the others,
  // none on the status tab (the start page).  A reload therefore stays where the user was.
  function addressOf(current: Page): string | null {
    if (current === 'wiring') return `#/wiring${wiringGraph ? `/${wiringGraph}` : ''}`;
    if (current === 'status') return null;
    return `#/${current}`;
  }

  $effect(() => {
    const wanted = addressOf(page);
    const current = window.location.hash;
    if (wanted !== null && current !== wanted) {
      window.history.replaceState(null, '', wanted);
    } else if (wanted === null && (WIRING_HASH.test(current) || TAB_HASH.test(current))) {
      window.history.replaceState(null, '', window.location.pathname + window.location.search);
    }
  });

  function openWiring(id: string | null = null, node: string | null = null): void {
    wiringGraph = id;
    wiringNode = node;
    page = 'wiring';
  }
  provideOpenWiring(openWiring);

  function show(next: Page): void {
    // A node link only counts for the visit it opened.
    if (next !== 'wiring') wiringNode = null;
    page = next;
  }

  /** The devices tab on the device and bank a link names. */
  function openDevices(target: DevicesTarget): void {
    if (target.device) configStore.selectDevice(target.device);
    if (target.bank !== null) configStore.selectBank(target.bank);
    devicesControl = target.control;
    page = 'devices';
  }
  provideOpenDevices(openDevices);

  function unlocked(): void {
    applyAuth({ pin_enabled: true, pin_set: true, authenticated: true });
  }

  async function logout(): Promise<void> {
    const wasPinEnabled = Boolean(auth?.pin_enabled);
    handlingUnauthorized = true;
    try {
      await api.logout();
    } catch {
      // Ignore network or 401 errors while logging out.
    } finally {
      stopLive(true);
      versionError = null;
      page = 'status';
      try {
        await refreshAuth({
          fallback: wasPinEnabled
            ? { pin_enabled: true, pin_set: true, authenticated: false }
            : { pin_enabled: false, pin_set: false, authenticated: true },
        });
      } finally {
        handlingUnauthorized = false;
      }
    }
  }

  onMount(() => {
    readHash();
    window.addEventListener('hashchange', readHash);
    void refreshAuth({ initial: true });
    return () => {
      window.removeEventListener('hashchange', readHash);
      api.onUnauthorized = null;
      configStore.detach();
      stopLive();
    };
  });
</script>

{#if authLoading}
  <main class="page">
    <p class="muted">Lade Oberfläche …</p>
  </main>
{:else if auth === null}
  <main class="gate">
    <section class="gate-card" role="alert">
      <h1>Verbindung zum Dienst fehlgeschlagen</h1>
      {#if authError}
        <p class="message error">{authError}</p>
      {/if}
      <button type="button" onclick={() => void refreshAuth({ initial: true })}>
        Erneut versuchen
      </button>
    </section>
  </main>
{:else if auth.pin_enabled && !auth.authenticated}
  <PinGate {api} onUnlocked={unlocked} />
{:else}
  <header class="topbar">
    <div class="brand">
      <img src="/favicon.svg" alt="" width="26" height="26" />
      <span class="brand-name"><span class="brand-accent">{BRAND_PREFIX}</span>{BRAND_SUFFIX}</span>
    </div>
    <nav>
      {#each pages as entry (entry.id)}
        <button
          type="button"
          class={{ active: page === entry.id }}
          onclick={() => show(entry.id)}
        >
          <entry.icon size={15} aria-hidden="true" />
          {entry.label}
          {#if hasDraft(entry.id)}
            <span class="unsaved" title="Ungespeicherte Änderungen" role="img" aria-label="ungespeicherte Änderungen">●</span>
          {/if}
        </button>
      {/each}
    </nav>
    <div class="logout">
      <NotifyBell />
      {#if auth.pin_enabled}
        <button type="button" onclick={logout}>
          <LogOut size={15} aria-hidden="true" />
          Abmelden
        </button>
      {/if}
    </div>
  </header>
  <Toasts />

  {#if !auth.pin_enabled || !auth.pin_set}
    <p class="banner warn" role="status">
      Keine PIN gesetzt – Oberfläche und API sind im LAN ungeschützt.
      <button type="button" onclick={() => (page = 'advanced')}>PIN setzen</button>
    </p>
  {/if}

  <main>
    {#if page === 'status'}
      <StatusPage
        store={statusStore}
        devicesLoader={() => api.devices()}
        retriggerMidiSync={() => api.retriggerMidiSync()}
      />
    {:else if page === 'ma2'}
      <Ma2Page {api} />
    {:else if page === 'network'}
      <NetworkPage {api} store={statusStore} />
    {:else if page === 'wiring'}
      <WiringPage
        {api}
        {configStore}
        status={statusStore}
        selected={wiringGraph}
        node={wiringNode}
        onSelect={selectGraph}
      />
    {:else if page === 'devices'}
      <DevicesPage
        {api}
        store={statusStore}
        {configStore}
        focusControl={devicesControl}
        onFocused={() => (devicesControl = null)}
      />
    {:else if page === 'advanced'}
      <AdvancedPage {api} {configStore} onAuthChange={() => void refreshAuth()} />
    {:else if page === 'backups'}
      <BackupsPage {api} onAuthChange={() => void refreshAuth()} />
    {/if}
  </main>
{/if}
