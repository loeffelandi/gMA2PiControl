<script lang="ts">
  import { onDestroy, onMount } from 'svelte';
  import type { Attachment } from 'svelte/attachments';
  import Check from '@lucide/svelte/icons/check';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';

  import ActivityLeds from './ActivityLeds.svelte';
  import BankBadge from './BankBadge.svelte';
  import type {
    ActivityDevice,
    ActivityEntry,
    DeviceEntry,
    MidiRemoteSessionState,
    MidiRemoteSessionStatus,
    MidiRemoteSyncStatus,
  } from './api';
  import {
    emptyStatusState,
    LOG_LIMIT,
    type StatusState,
    type StatusStore,
  } from './status';
  import { language, t, tFill } from './locale.svelte';

  let {
    store,
    devicesLoader,
    retriggerMidiSync,
  }: {
    store: StatusStore;
    devicesLoader?: () => Promise<DeviceEntry[]>;
    retriggerMidiSync?: () => Promise<unknown>;
  } = $props();

  let snapshot = $state<StatusState>(emptyStatusState());
  let devices = $state<DeviceEntry[]>([]);
  let detectedDevices = $derived(
    devices.filter((device) => {
      const presence = snapshot.status?.presence?.[device.name];
      return presence ? presence.seen : device.detected !== null;
    }),
  );
  let devicesError = $state<string | null>(null);
  let power = $derived(snapshot.status?.power ?? null);

  let seenActivityDevices: Record<string, true> = Object.create(null);
  let lostSeqByDevice: Record<string, number> = Object.create(null);

  function maxLostSeq(entries: ActivityEntry[]): number {
    let max = -1;
    for (const entry of entries) {
      if (entry.kind === 'device-lost' && entry.seq > max) {
        max = entry.seq;
      }
    }
    return max;
  }

  function lostDeviceEntries(
    entries: ActivityEntry[],
    afterSeq: number,
  ): { name: string; seq: number }[] {
    const out: { name: string; seq: number }[] = [];
    for (const entry of entries) {
      if (entry.kind === 'device-lost' && entry.seq > afterSeq) {
        const colon = entry.summary.indexOf(':');
        const name = (
          colon >= 0 ? entry.summary.slice(0, colon) : entry.summary
        ).trim();
        if (name) out.push({ name, seq: entry.seq });
      }
    }
    return out;
  }

  function collectActivityDevices(state: StatusState): string[] {
    const seen: Record<string, true> = Object.create(null);
    for (const name of Object.keys(state.activity.devices)) {
      if (!(name in lostSeqByDevice)) {
        seen[name] = true;
      }
    }
    for (const entry of state.activity.entries) {
      if (
        entry.device &&
        entry.device !== 'system' &&
        entry.device !== 'ma2' &&
        entry.kind !== 'device-lost'
      ) {
        const lostSeq = lostSeqByDevice[entry.device];
        if (lostSeq === undefined || entry.seq > lostSeq) {
          delete lostSeqByDevice[entry.device];
          seen[entry.device] = true;
        }
      }
    }
    for (const [name, info] of Object.entries(state.status?.presence ?? {})) {
      if (info?.connected && name in lostSeqByDevice) {
        delete lostSeqByDevice[name];
        seen[name] = true;
      }
    }
    return Object.keys(seen);
  }

  let lastConfigGeneration: number | null = null;
  let lastDeviceLostSeq = -1;
  let initialDevicesLoaded = false;
  let pendingUnseenCheck = false;
  let loadingDevices = false;
  let reloadQueued = false;
  let destroyed = false;

  const timeFormat = $derived(
    new Intl.DateTimeFormat(language() === 'en' ? 'en-GB' : 'de-DE', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }),
  );

  const emptyCounts: ActivityDevice = {
    rx: 0,
    tx: 0,
    last_rx: null,
    last_tx: null,
  };

  function refreshDevices(): void {
    if (!devicesLoader || destroyed) return;
    if (loadingDevices) {
      reloadQueued = true;
      return;
    }
    loadingDevices = true;
    devicesLoader()
      .then((list) => {
        if (destroyed) return;
        devices = list;
        devicesError = null;
        if (!initialDevicesLoaded) {
          initialDevicesLoaded = true;
          if (pendingUnseenCheck) {
            pendingUnseenCheck = false;
            for (const name of Object.keys(seenActivityDevices)) {
              if (!list.some((d) => d.name === name && d.detected !== null)) {
                reloadQueued = true;
                break;
              }
            }
          }
        }
      })
      .catch((error: unknown) => {
        if (!destroyed) {
          devicesError =
            error instanceof Error ? error.message : t('Geräte nicht lesbar');
          initialDevicesLoaded = true;
        }
      })
      .finally(() => {
        loadingDevices = false;
        if (reloadQueued && !destroyed) {
          reloadQueued = false;
          refreshDevices();
        }
      });
  }

  function handleStoreUpdate(next: StatusState, initial = false): void {
    snapshot = { ...next };
    if (initial) {
      lastConfigGeneration = next.configGeneration;
      lastDeviceLostSeq = maxLostSeq(next.activity.entries);
      for (const item of lostDeviceEntries(next.activity.entries, -1)) {
        lostSeqByDevice[item.name] = Math.max(
          lostSeqByDevice[item.name] ?? -1,
          item.seq,
        );
      }
      for (const name of collectActivityDevices(next)) {
        seenActivityDevices[name] = true;
      }
      return;
    }

    let shouldReload = false;

    if (next.configGeneration !== lastConfigGeneration) {
      const changedToNumber = next.configGeneration !== null;
      lastConfigGeneration = next.configGeneration;
      if (changedToNumber) shouldReload = true;
    }

    const currentMaxLost = maxLostSeq(next.activity.entries);
    if (currentMaxLost > lastDeviceLostSeq) {
      for (const item of lostDeviceEntries(next.activity.entries, lastDeviceLostSeq)) {
        lostSeqByDevice[item.name] = Math.max(
          lostSeqByDevice[item.name] ?? -1,
          item.seq,
        );
        delete seenActivityDevices[item.name];
      }
      lastDeviceLostSeq = currentMaxLost;
      shouldReload = true;
    } else if (next.status === null && next.activity.entries.length === 0) {
      lastDeviceLostSeq = -1;
      lostSeqByDevice = Object.create(null);
      seenActivityDevices = Object.create(null);
    }

    for (const name of collectActivityDevices(next)) {
      if (!seenActivityDevices[name]) {
        seenActivityDevices[name] = true;
        if (initialDevicesLoaded) {
          if (!devices.some((d) => d.name === name && d.detected !== null)) {
            shouldReload = true;
          }
        } else {
          pendingUnseenCheck = true;
        }
      }
    }

    if (shouldReload) {
      refreshDevices();
    }
  }

  onMount(() => {
    handleStoreUpdate(store.state, true);
    refreshDevices();
    return store.subscribe(() => {
      handleStoreUpdate(store.state, false);
    });
  });

  type LogDirection = '' | 'rx' | 'tx';

  const directionOptions: { value: LogDirection; label: string }[] = [
    { value: '', label: 'Alle' },
    { value: 'rx', label: 'RX' },
    { value: 'tx', label: 'TX' },
  ];

  let deviceFilter = $state('');
  let deviceMenuOpen = $state(false);
  let directionFilter = $state<LogDirection>('');

  const dismissDeviceMenu: Attachment<HTMLElement> = (element) => {
    const onPointer = (event: PointerEvent) => {
      if (!deviceMenuOpen) return;
      const target = event.target;
      if (target instanceof Node && element.contains(target)) return;
      deviceMenuOpen = false;
    };
    const onKey = (event: KeyboardEvent) => {
      if (!deviceMenuOpen || event.key !== 'Escape') return;
      event.stopPropagation();
      deviceMenuOpen = false;
      element.querySelector('button')?.focus();
    };
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  };

  function chooseDevice(name: string): void {
    deviceFilter = name;
    deviceMenuOpen = false;
  }

  // The chosen device stays selectable after its entries left the ring, so
  // the filter never switches on its own.
  const deviceOptions = $derived.by(() => {
    const names: Record<string, true> = Object.create(null);
    for (const entry of snapshot.activity.entries) names[entry.device] = true;
    for (const device of detectedDevices) names[device.name] = true;
    if (deviceFilter) names[deviceFilter] = true;
    return Object.keys(names).sort();
  });

  const visibleEntries = $derived(
    snapshot.activity.entries
      .filter(
        (entry) =>
          (!deviceFilter || entry.device === deviceFilter) &&
          (!directionFilter || entry.direction === directionFilter),
      )
      .slice(-LOG_LIMIT),
  );

  let stickToBottom = true;

  function trackLogScroll(node: HTMLOListElement): () => void {
    stickToBottom = true;
    function onScroll(): void {
      stickToBottom =
        node.scrollHeight - node.scrollTop - node.clientHeight < 32;
    }
    node.addEventListener('scroll', onScroll);
    return () => {
      node.removeEventListener('scroll', onScroll);
    };
  }

  function scrollLogOnCount(count: number) {
    return (node: HTMLOListElement): void => {
      if (count > 0 && stickToBottom) {
        node.scrollTop = node.scrollHeight;
      }
    };
  }

  onDestroy(() => {
    destroyed = true;
  });

  const connectionLabel = $derived(
    snapshot.connection === 'open'
      ? t('verbunden')
      : snapshot.connection === 'connecting'
        ? t('verbinde')
        : t('getrennt'),
  );

  // Effective mode: the fixed screen mode or the momentary modifier (MA key held).
  const screenEncoderActive = $derived(
    snapshot.status === null
      ? null
      : (snapshot.status.screen_encoder_active ?? snapshot.status.screen_mode),
  );

  const encoderModeLabel = $derived(
    screenEncoderActive === null
      ? t('Unbekannt')
      : screenEncoderActive
        ? t('Screen (grün)')
        : t('Attribut (rot)'),
  );

  const midiSessionStateLabels: Record<MidiRemoteSessionState, string> = {
    connected: 'verbunden',
    connecting: 'verbinde',
    disconnected: 'getrennt',
    'dry-run': 'Dry-Run',
  };

  function midiSessionLabel(session: MidiRemoteSessionStatus): string {
    let label = t(midiSessionStateLabels[session.state] ?? session.state);
    if (session.state === 'connected' && typeof session.latency_ms === 'number') {
      label += ` · ${session.latency_ms.toFixed(1)} ms`;
    }
    if (session.state === 'disconnected' && session.detail) {
      label += ` (${session.detail})`;
    }
    return label;
  }

  function midiSyncLabel(sync: MidiRemoteSyncStatus): string {
    if (sync.mode === 'off') return t('aus (alle Ziele aktiv)');
    const parts = [tFill('{done}/{total} abgeglichen', { done: sync.synced, total: sync.targets })];
    if (sync.mode === 'check') parts.push(t('nur prüfen'));
    if (sync.running) {
      parts.push(t('läuft'));
    } else if (sync.at !== null) {
      parts.push(tFill('zuletzt {time}', { time: timeFormat.format(new Date(sync.at * 1000)) }));
    }
    if (sync.created || sync.changed || sync.removed || sync.failed) {
      parts.push(`+${sync.created} ~${sync.changed} −${sync.removed}`);
      if (sync.failed > 0) parts.push(tFill('{count} fehlerhaft', { count: sync.failed }));
    }
    return parts.join(' · ');
  }

  const midiRemote = $derived.by(() => {
    const info = snapshot.status?.midi_remote;
    return info?.enabled ? info : null;
  });

  const canRetriggerMidi = $derived(
    retriggerMidiSync != null &&
      midiRemote != null &&
      midiRemote.sync.mode !== 'off' &&
      midiRemote.session.state !== 'dry-run',
  );

  let retriggering = $state(false);
  let retriggerError = $state<string | null>(null);

  async function retrigger(): Promise<void> {
    if (!retriggerMidiSync || retriggering) return;
    retriggering = true;
    retriggerError = null;
    try {
      await retriggerMidiSync();
    } catch (error) {
      retriggerError =
        error instanceof Error ? error.message : t('Abgleich fehlgeschlagen');
    } finally {
      retriggering = false;
    }
  }

  function countsFor(name: string): ActivityDevice {
    return snapshot.activity.devices[name] ?? emptyCounts;
  }

  function formatTime(ts: number): string {
    const date = new Date(ts * 1000);
    return `${timeFormat.format(date)}.${String(date.getMilliseconds()).padStart(3, '0')}`;
  }
</script>

<section class="status-page">
  <h1>{t('Status')}</h1>

  {#if snapshot.reconnecting || snapshot.connection !== 'open'}
    <p class="banner" role="status">
      {#if snapshot.reconnecting}
        {t('Verbindung unterbrochen – die Oberfläche verbindet sich automatisch neu.')}
      {:else if snapshot.connection === 'connecting'}
        {t('Verbinde mit dem Daemon …')}
      {:else}
        {t('Keine Live-Verbindung zum Daemon.')}
      {/if}
    </p>
  {/if}

  {#if power?.state === 'shutting_down'}
    <p class="banner warn" role="status">{t('Der Pi fährt herunter.')}</p>
  {:else if power?.state === 'holding'}
    <p class="banner warn" role="status">
      {tFill('Ausschalten: noch {n}× Please drücken, MA + Off gehalten.', {
        n: power.confirm_remaining ?? 0,
      })}
    </p>
  {/if}

  <dl class="grid">
    <div>
      <dt>{t('Live-Verbindung')}</dt>
      <dd data-testid="connection">{connectionLabel}</dd>
    </div>
    <div>
      <dt>onPC</dt>
      <dd data-testid="ma2-state">
        {snapshot.status?.connected ? t('verbunden') : t('getrennt')}
        {#if snapshot.status?.session != null}
          ({tFill('Session {n}', { n: snapshot.status.session })})
        {/if}
      </dd>
    </div>
    <div>
      <dt>{t('Generation')}</dt>
      <dd>{snapshot.status?.generation ?? '–'}</dd>
    </div>
    <div>
      <dt>{t('Rate')}</dt>
      <dd>
        {snapshot.status
          ? tFill('{rate} Frames/s', { rate: snapshot.status.rate.toFixed(1) })
          : '–'}
      </dd>
    </div>
    <div>
      <dt>{t('Warteschlange')}</dt>
      <dd>{snapshot.status?.queue_depth ?? '–'}</dd>
    </div>
    <div>
      <dt>{t('Frames gesamt')}</dt>
      <dd>{snapshot.status?.frames_sent ?? '–'}</dd>
    </div>
    <div>
      <dt>{t('Encoder-Modus')}</dt>
      <dd>
        <span
          class={[
            'led',
            {
              green: screenEncoderActive === true,
              red: screenEncoderActive === false,
            },
          ]}
          aria-hidden="true"
        ></span>
        {encoderModeLabel}
      </dd>
    </div>
    <div>
      <dt>{t('Reconnects')}</dt>
      <dd>{snapshot.status?.reconnects ?? '–'}</dd>
    </div>
    {#if midiRemote}
      <div>
        <dt>{t('MIDI-Remote')}</dt>
        <dd data-testid="midi-remote-session">
          {midiSessionLabel(midiRemote.session)}
        </dd>
      </div>
      <div class="midi-sync-cell">
        <dt>{t('Remote-Abgleich')}</dt>
        <dd data-testid="midi-remote-sync">{midiSyncLabel(midiRemote.sync)}</dd>
        {#if canRetriggerMidi}
          <button
            type="button"
            data-testid="midi-remote-retrigger"
            disabled={retriggering || midiRemote.sync.running}
            onclick={retrigger}
          >
            {retriggering || midiRemote.sync.running
              ? t('Abgleich läuft …')
              : t('Remotes ausrollen')}
          </button>
        {/if}
      </div>
    {/if}
  </dl>

  {#if snapshot.status?.last_error}
    <p class="error">{t('Letzter Fehler:')} {snapshot.status.last_error}</p>
  {/if}
  {#if midiRemote?.sync.error}
    <p class="error" data-testid="midi-remote-error">
      {t('MIDI-Remote-Abgleich:')} {midiRemote.sync.error}
    </p>
  {:else if midiRemote && midiRemote.sync.failed > 0 && midiRemote.sync.mode === 'auto'}
    <p class="error" data-testid="midi-remote-incomplete">
      {tFill('MIDI-Remote-Abgleich unvollständig: {failed} von {targets} fehlen', {
        failed: midiRemote.sync.failed,
        targets: midiRemote.sync.targets,
      })}{midiRemote.sync.running
        ? t(' – Abgleich läuft')
        : t(' – „Remotes ausrollen“ wiederholt den Abgleich')}
    </p>
  {/if}
  {#if retriggerError}
    <p class="error" data-testid="midi-remote-retrigger-error">{retriggerError}</p>
  {/if}

  <div class="monitor">
    <div class="monitor-head">
      <span class="monitor-title">{t('Geräte')}</span>
      <span class="monitor-legend">
        <i class="activity-led rx" aria-hidden="true"></i> {t('RX vom Gerät')}
        <i class="activity-led tx" aria-hidden="true"></i> {t('TX zum Gerät')}
      </span>
    </div>

    {#if devicesError}
      <p class="monitor-empty error">{devicesError}</p>
    {:else if detectedDevices.length}
      {#each detectedDevices as device (device.name)}
        {@const counts = countsFor(device.name)}
        {@const presence = snapshot.status?.presence?.[device.name]}
        {@const connected = presence ? presence.connected : device.detected !== null}
        <div class="device-row">
          <ActivityLeds name={device.name} rx={counts.rx} tx={counts.tx} />
          <span class="device-id">{device.name}</span>
          <span class="device-meta">
            {device.backend} · {device.vendor_product} · {device.profile}
            <span class="device-counts">{counts.rx} rx / {counts.tx} tx</span>
          </span>
          <span
            class={['device-state', { ok: connected, lost: !connected }]}
          >
            {connected ? t('verbunden') : t('verbindung verloren')}
          </span>
          {#if snapshot.banks[device.name]}
            <span class="device-bank">
              <BankBadge bank={snapshot.banks[device.name]} />
            </span>
          {/if}
        </div>
      {/each}
    {:else}
      <p class="monitor-empty muted">{t('Keine Geräte verbunden.')}</p>
    {/if}
  </div>

  <section class="terminal">
    <header>
      <span>{t('Log')}</span>
      <div class="log-filters">
        <div class="log-device-filter" {@attach dismissDeviceMenu}>
          <button
            type="button"
            class="trigger"
            aria-label={t('Gerätefilter')}
            aria-haspopup="menu"
            aria-expanded={deviceMenuOpen}
            aria-controls="log-device-menu"
            onclick={() => (deviceMenuOpen = !deviceMenuOpen)}
          >
            <span>{deviceFilter || t('Alle')}</span>
            <ChevronDown size={14} aria-hidden="true" />
          </button>
          {#if deviceMenuOpen}
            <div id="log-device-menu" class="menu" role="menu" aria-label={t('Gerätefilter')}>
              <button
                type="button"
                role="menuitemradio"
                aria-checked={deviceFilter === ''}
                onclick={() => chooseDevice('')}
              >
                <Check size={14} aria-hidden="true" />
                {t('Alle')}
              </button>
              {#each deviceOptions as name (name)}
                <button
                  type="button"
                  role="menuitemradio"
                  aria-checked={deviceFilter === name}
                  onclick={() => chooseDevice(name)}
                >
                  <Check size={14} aria-hidden="true" />
                  {name}
                </button>
              {/each}
            </div>
          {/if}
        </div>
        <div class="log-direction-filter" role="group" aria-label={t('Richtungsfilter')}>
          {#each directionOptions as option (option.value)}
            <button
              type="button"
              class={{ active: directionFilter === option.value }}
              aria-pressed={directionFilter === option.value}
              onclick={() => (directionFilter = option.value)}
            >
              {t(option.label)}
            </button>
          {/each}
        </div>
        <span class="terminal-meta">{tFill('RX/TX · letzte {limit}', { limit: LOG_LIMIT })}</span>
      </div>
    </header>
    {#if visibleEntries.length}
      <ol
        class="log"
        {@attach trackLogScroll}
        {@attach scrollLogOnCount(visibleEntries.at(-1)?.seq ?? 0)}
      >
        {#each visibleEntries as entry (entry.seq)}
          <li
            class={{
              rx: entry.direction === 'rx',
              tx: entry.direction === 'tx',
            }}
          >
            <time datetime={new Date(entry.ts * 1000).toISOString()}>
              {formatTime(entry.ts)}
            </time>
            <span class="log-dir">{entry.direction}</span>
            <span class="log-device">{entry.device}</span>
            <span class="log-summary">{entry.summary}</span>
          </li>
        {/each}
      </ol>
    {:else if snapshot.activity.entries.length}
      <p class="log-empty">{t('Keine Einträge für diesen Filter.')}</p>
    {:else}
      <p class="log-empty">{t('Noch keine Aktivität.')}</p>
    {/if}
  </section>

  {#if snapshot.learn}
    <p class="learn">
      {t('Learn:')} {snapshot.learn.kind} {snapshot.learn.status}
      {#if snapshot.learn.control}
        · {snapshot.learn.control}
      {/if}
      {#if snapshot.learn.raw}
        · {t('roh')} {snapshot.learn.raw}
      {/if}
    </p>
  {/if}
</section>
