<script lang="ts">
  import Activity from '@lucide/svelte/icons/activity';
  import Archive from '@lucide/svelte/icons/archive';
  import Keyboard from '@lucide/svelte/icons/keyboard';
  import LogOut from '@lucide/svelte/icons/log-out';
  import Network from '@lucide/svelte/icons/network';
  import Plug from '@lucide/svelte/icons/plug';
  import Radio from '@lucide/svelte/icons/radio';
  import Settings from '@lucide/svelte/icons/settings';
  import Workflow from '@lucide/svelte/icons/workflow';
  import { onMount } from 'svelte';

  import { ApiClient, type AuthStatus } from './lib/api';
  import { BRAND_PREFIX, BRAND_SUFFIX } from './lib/brand';
  import LanguageSelect from './lib/LanguageSelect.svelte';
  import { onLanguageChange, t } from './lib/locale.svelte';
  import { ConfigStore } from './lib/configStore.svelte';
  import AdvancedPage from './lib/AdvancedPage.svelte';
  import BackupsPage from './lib/BackupsPage.svelte';
  import DevicesPage from './lib/DevicesPage.svelte';
  import Ma2Page from './lib/Ma2Page.svelte';
  import NetworkPage from './lib/NetworkPage.svelte';
  import OscPage from './lib/OscPage.svelte';
  import PinGate from './lib/PinGate.svelte';
  import StatusPage from './lib/StatusPage.svelte';
  import WiringPage from './lib/WiringPage.svelte';
  import { StatusStore } from './lib/status';
  import NotifyBell from './lib/NotifyBell.svelte';
  import Toasts from './lib/Toasts.svelte';
  import { errorMessage, notify } from './lib/notify.svelte';
  import { provideOpenDevices, type DevicesTarget } from './lib/settings/devicesLink';
  import { provideOpenWiring } from './lib/settings/wiringLink';
  import { provideDevices } from './lib/settings/leds';

  type Page =
    | 'status'
    | 'ma2'
    | 'osc'
    | 'network'
    | 'devices'
    | 'wiring'
    | 'advanced'
    | 'backups';

  const pages: { id: Page; label: string; icon: typeof Activity }[] = [
    { id: 'status', label: 'Status', icon: Activity },
    { id: 'ma2', label: 'MA2', icon: Plug },
    { id: 'osc', label: 'OSC', icon: Radio },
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
    // The inspector of the standard graph; graph drafts live in `ConfigStore.wiring`.
    wiring: ['standard'],
  };

  const statusStore = new StatusStore();

  let page = $state<Page>('status');
  /** Graph shown in the wiring tab; it is part of the address (`#/wiring/<id>`). */
  let wiringGraph = $state<string | null>(null);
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
    return errorMessage(error, fallback);
  }

  function runVersionCheck(): void {
    api
      .checkVersion()
      .then(() => {
        versionError = null;
        notify.clearKey('version');
      })
      .catch((error: unknown) => {
        versionError = formatError(error, t('Versionsprüfung fehlgeschlagen'));
        notify.error({ key: 'version', title: t('Verbindung'), text: versionError });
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
        authError = formatError(error, t('Authentifizierung fehlgeschlagen'));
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

  const WIRING_HASH = /^#\/wiring(?:\/([a-z0-9_-]+))?$/;
  /** The retired mapping tab; old bookmarks land on the devices tab. */
  const RETIRED_MAPPING_HASH = /^#\/mapping\/?$/;
  const TAB_HASH = /^#\/(status|ma2|osc|network|devices|advanced|backups)$/;

  function hashFor(next: Page, graph: string | null): string {
    if (next === 'wiring') return `#/wiring${graph ? `/${graph}` : ''}`;
    return `#/${next}`;
  }

  function parseHash(hash: string): {
    page: Page;
    graph: string | null;
    cleanup: 'mapping' | 'invalid' | null;
  } {
    if (hash === '' || hash === '#' || hash === '#/') {
      return { page: 'status', graph: null, cleanup: null };
    }
    if (RETIRED_MAPPING_HASH.test(hash)) {
      return { page: 'devices', graph: null, cleanup: 'mapping' };
    }
    const wiring = WIRING_HASH.exec(hash);
    if (wiring) {
      return { page: 'wiring', graph: wiring[1] ?? null, cleanup: null };
    }
    const tab = TAB_HASH.exec(hash);
    if (tab) {
      return { page: tab[1] as Page, graph: null, cleanup: null };
    }
    return { page: 'status', graph: null, cleanup: 'invalid' };
  }

  function writeHash(mode: 'push' | 'replace', next: string): void {
    if (window.location.hash === next) return;
    if (mode === 'push') window.history.pushState(null, '', next);
    else window.history.replaceState(null, '', next);
  }

  /** The address follows the tab: `#/status`, `#/ma2`, `#/wiring/<id>`, … */
  function readHash(): void {
    const parsed = parseHash(window.location.hash);
    page = parsed.page;
    if (parsed.page === 'wiring') wiringGraph = parsed.graph;
    if (parsed.cleanup) writeHash('replace', hashFor(parsed.page, null));
  }

  function selectGraph(id: string | null): void {
    wiringGraph = id;
    wiringNode = null;
    if (page === 'wiring') writeHash('replace', hashFor('wiring', id));
  }

  function openWiring(id: string | null = null, node: string | null = null): void {
    wiringGraph = id;
    wiringNode = node;
    page = 'wiring';
    writeHash('push', hashFor('wiring', id));
  }
  provideOpenWiring(openWiring);

  function show(next: Page): void {
    // A node link only counts for the visit it opened.
    if (next !== 'wiring') wiringNode = null;
    page = next;
    writeHash('push', hashFor(next, next === 'wiring' ? wiringGraph : null));
  }

  /** The devices tab on the device and bank a link names. */
  function openDevices(target: DevicesTarget): void {
    if (target.device) configStore.selectDevice(target.device);
    if (target.bank !== null) configStore.selectBank(target.bank);
    devicesControl = target.control;
    page = 'devices';
    writeHash('push', hashFor('devices', null));
  }
  provideOpenDevices(openDevices);

  function unlocked(): void {
    applyAuth({ pin_enabled: true, pin_set: true, authenticated: true });
    readHash();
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
    const stopLanguage = onLanguageChange(() => {
      void configStore.reloadCatalogs();
    });
    window.addEventListener('hashchange', readHash);
    window.addEventListener('popstate', readHash);
    void refreshAuth({ initial: true });
    return () => {
      stopLanguage();
      window.removeEventListener('hashchange', readHash);
      window.removeEventListener('popstate', readHash);
      api.onUnauthorized = null;
      configStore.detach();
      stopLive();
    };
  });
</script>

{#if authLoading}
  <main class="page">
    <p class="muted">{t('Lade Oberfläche …')}</p>
  </main>
{:else if auth === null}
  <main class="gate">
    <section class="gate-card" role="alert">
      <h1>{t('Verbindung zum Dienst fehlgeschlagen')}</h1>
      {#if authError}
        <p class="message error">{authError}</p>
      {/if}
      <LanguageSelect />
      <button type="button" onclick={() => void refreshAuth({ initial: true })}>
        {t('Erneut versuchen')}
      </button>
    </section>
  </main>
{:else if auth.pin_enabled && !auth.authenticated}
  <PinGate {api} onUnlocked={unlocked} />
{:else}
  <header class="topbar">
    <div class="brand">
      <img src="/GrannyPI.jpeg" alt="" width="44" height="44" />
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
          {t(entry.label)}
          {#if hasDraft(entry.id)}
            <span class="unsaved" title={t('Ungespeicherte Änderungen')} role="img" aria-label={t('ungespeicherte Änderungen')}>●</span>
          {/if}
        </button>
      {/each}
    </nav>
    <div class="logout">
      <LanguageSelect />
      <NotifyBell />
      {#if auth.pin_enabled}
        <button type="button" onclick={logout}>
          <LogOut size={15} aria-hidden="true" />
          {t('Abmelden')}
        </button>
      {/if}
    </div>
  </header>
  <Toasts />

  {#if !auth.pin_enabled || !auth.pin_set}
    <p class="banner warn" role="status">
      {t('Keine PIN gesetzt – Oberfläche und API sind im LAN ungeschützt.')}
      <button type="button" onclick={() => show('advanced')}>{t('PIN setzen')}</button>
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
    {:else if page === 'osc'}
      <OscPage {api} />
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
