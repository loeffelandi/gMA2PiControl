<script lang="ts">
  import { onDestroy, onMount, tick, untrack } from 'svelte';

  import LayoutGrid from '@lucide/svelte/icons/layout-grid';
  import List from '@lucide/svelte/icons/list';

  import ActivityLeds from './ActivityLeds.svelte';
  import type { ActivityDevice, ApiClient, BankInfo } from './api';
  import BankBadge from './BankBadge.svelte';
  import { ConfigStore } from './configStore.svelte';
  import ConflictNotice from './ConflictNotice.svelte';
  import ControlList from './ControlList.svelte';
  import ControlPanel from './ControlPanel.svelte';
  import type { ControlInfo } from './deviceControls';
  import DeviceSettings from './DeviceSettings.svelte';
  import DeviceSurface from './DeviceSurface.svelte';
  import { LearnMode } from './learnMode.svelte';
  import LearnState from './LearnState.svelte';
  import OrphanEntries from './OrphanEntries.svelte';
  import SelectionBar from './SelectionBar.svelte';
  import { t, tFill } from './locale.svelte';
  import type { StatusStore } from './status';
  import { loadUiState, patchUiState } from './uiState';

  interface Props {
    api: ApiClient;
    /** Live status (presence, learn events). */
    store?: StatusStore;
    /** Shared configuration state; created here when the tab runs on its own. */
    configStore?: ConfigStore;
    /** Control to select once the tab shows (a link from the wiring tab). */
    focusControl?: string | null;
    /** The link's control was taken over (or does not exist on the device). */
    onFocused?: () => void;
  }

  let { api, store, configStore, focusControl = null, onFocused }: Props = $props();

  // Live RX/TX counters for the activity LEDs. Without a status store (tab used
  // on its own, tests) the map stays empty and the LEDs stay dark.
  let activity = $state.raw<Record<string, ActivityDevice>>({});
  // Active bank of devices with software banks (live, from the daemon).
  let liveBanks = $state.raw<Record<string, BankInfo>>({});

  const cfg = untrack(() => configStore ?? new ConfigStore(api, store));
  const ownsStore = untrack(() => configStore === undefined);

  let panelTab = $state<'control' | 'feedback'>('control');
  let panel = $state<ReturnType<typeof ControlPanel> | null>(null);
  // A draft of the LED output survives a visit to another tab; its panel opens again with it.
  let showSettings = $state(untrack(() => cfg.drafts.dirty('devices')));
  /** Chosen view per device; a device with a layout opens as surface. */
  let viewModes = $state.raw<Record<string, 'surface' | 'list'>>({});
  /** "Ohne Gerät" is open instead of a device; another device chosen elsewhere closes it. */
  let orphansAt = $state.raw<{ device: string | null } | null>(null);
  let uiHydrated = $state(false);

  const device = $derived(cfg.device);
  const controls = $derived(cfg.controls);
  const banks = $derived(cfg.banks);
  const orphans = $derived(cfg.orphans);
  // Without orphans the entry is gone and so is its view.
  const orphansOpen = $derived(
    orphansAt !== null && orphansAt.device === cfg.selectedDevice && orphans.length > 0,
  );
  const shownAs = $derived(device?.layout ? (viewModes[device.name] ?? 'surface') : 'list');

  // The selection belongs to one device and bank: another device or bank (also chosen
  // elsewhere, e.g. by a link) starts empty, and so does a change that waited for an answer.
  const view = $derived(`${cfg.selectedDevice}\u0000${cfg.bank}`);
  let picked = $state.raw<{ view: string; ids: string[] }>({ view: '', ids: [] });
  /** Selected controls of the shown device and bank, in click order. */
  const selection = $derived(picked.view === view ? picked.ids : []);
  let waiting = $state.raw<{ view: string; action: () => void } | null>(null);
  /** A change of selection, device or bank that waits for the user to drop the draft. */
  const pending = $derived(waiting?.view === view ? waiting.action : null);

  function setSelection(ids: string[]): void {
    picked = { view, ids };
  }

  /** Leaving a view forgets its selection for good, also when the user comes back to it. */
  function forgetSelection(): void {
    picked = { view: '', ids: [] };
  }
  const selectedControls = $derived(
    selection
      .map((id) => controls.find((entry) => entry.id === id))
      .filter((entry): entry is ControlInfo => entry !== undefined),
  );
  const learningHere = $derived(
    cfg.deviceLearn?.active === true &&
      cfg.deviceLearn.device === device?.name &&
      cfg.deviceLearn.bank === cfg.bank,
  );
  const activeLearn = $derived(learningHere ? (cfg.deviceLearn?.current ?? null) : null);
  const activeLearnKind = $derived(
    controls.find((item) => item.id === activeLearn)?.kind ?? null,
  );
  const detectedHere = $derived.by(() => {
    const detected = cfg.detectedControl;
    if (!detected) return null;
    return controls.some((entry) => entry.id === detected.control) ? detected.control : null;
  });
  const highlighted = $derived(
    detectedHere && !selection.includes(detectedHere) ? [...selection, detectedHere] : selection,
  );
  // The one learn switch: detection sessions back to back, a guided note run inside it.
  const mode = new LearnMode(cfg, {
    device: () => device,
    bank: () => cfg.bank,
    controls: () => controls,
    onKnown: showLearned,
  });

  // The panel shows the assignment form, which reports errors and conflicts itself.
  const formVisible = $derived(selectedControls.length > 0 && panelTab === 'control');

  // A selection brings the panel into view; a tall device would leave it below the fold.
  let shownKey = '';
  $effect(() => {
    const key = selection.join('\u0000');
    const fresh = key !== '' && key !== shownKey;
    shownKey = key;
    if (fresh) void tick().then(() => panel?.reveal());
  });

  // A link from another tab names the control to show.
  $effect(() => {
    const wanted = focusControl;
    if (!wanted || !cfg.loaded) return;
    untrack(() => {
      if (controls.some((entry) => entry.id === wanted)) {
        setSelection([wanted]);
        panelTab = 'control';
      }
      onFocused?.();
    });
  });

  $effect(() => {
    if (!cfg.loaded || uiHydrated) return;
    untrack(() => {
      if (!focusControl) {
        const saved = loadUiState().devices;
        if (saved) {
          if (saved.device) cfg.selectDevice(saved.device);
          if (typeof saved.bank === 'number') cfg.selectBank(saved.bank);
          cfg.ensureSelection();
          const ids = cfg.controls.map((entry) => entry.id);
          if (saved.control && ids.includes(saved.control)) {
            setSelection([saved.control]);
            panelTab = 'control';
          }
        }
      }
      uiHydrated = true;
    });
  });

  $effect(() => {
    if (!uiHydrated) return;
    const device = cfg.selectedDevice;
    const bank = cfg.bank;
    const control = selection[0] ?? null;
    untrack(() => patchUiState({ devices: { device, bank, control } }));
  });

  onMount(() => {
    void cfg.load();
    // A session that started before this tab is shown; events keep it current.
    void cfg.syncLearn();
    if (!store) return undefined;
    const live = store;
    const readActivity = () => {
      activity = { ...live.state.activity.devices };
      liveBanks = { ...live.state.banks };
    };
    readActivity();
    return live.subscribe(readActivity);
  });

  onDestroy(() => {
    // Leaving the tab ends what the learn mode started.
    mode.dispose();
    if (ownsStore) cfg.detach();
  });

  function learnVerb(kind: string | null): string {
    if (kind === 'encoder' || kind === 'relative-encoder' || kind === 'poti') {
      return t('drehen');
    }
    if (kind === 'fader') return t('bewegen');
    return t('drücken');
  }

  function dirty(): boolean {
    return selection.length > 0 && (panel?.isDirty() ?? false);
  }

  /** Run `action` now, or after the user agreed to drop the unsaved panel input. */
  function guard(action: () => void): boolean {
    if (!dirty()) {
      waiting = null;
      action();
      return true;
    }
    waiting = { view, action };
    return false;
  }

  function confirmPending(): void {
    const action = pending;
    waiting = null;
    action?.();
  }

  function selectDevice(name: string): void {
    if (cfg.selectedDevice === name && !orphansOpen) return;
    guard(() => {
      forgetSelection();
      mode.stop();
      cfg.selectDevice(name);
      orphansAt = null;
    });
  }

  function openOrphans(): void {
    if (orphansOpen) return;
    guard(() => {
      forgetSelection();
      mode.stop();
      orphansAt = { device: cfg.selectedDevice };
    });
  }

  function showAs(mode: 'surface' | 'list'): void {
    if (!device) return;
    // The selection belongs to the device and the bank, not to the way they are shown.
    viewModes = { ...viewModes, [device.name]: mode };
  }

  function selectBank(event: Event & { currentTarget: HTMLSelectElement }): void {
    const field = event.currentTarget;
    const bank = Number(field.value);
    const done = guard(() => {
      forgetSelection();
      cfg.selectBank(bank);
    });
    // Waiting for the answer: the field keeps showing the bank that is still open.
    if (!done) field.value = String(cfg.bank);
  }

  function sameList(left: readonly string[], right: readonly string[]): boolean {
    return left.length === right.length && left.every((entry, index) => entry === right[index]);
  }

  /** Click selects one, Shift/Ctrl-click extends in click order, right-click and long press select. */
  function select(control: string, how: { extend: boolean; context: boolean }): void {
    // A note learned without a control waits for the field it belongs to.
    if (mode.unknown) {
      void mode.bind(control);
      return;
    }
    let next: string[];
    if (how.extend) {
      next = selection.includes(control)
        ? selection.filter((entry) => entry !== control)
        : [...selection, control];
    } else if (how.context && selection.includes(control)) {
      // A right-click inside the selection acts on it instead of narrowing it down.
      next = selection;
    } else {
      next = [control];
    }
    if (sameList(next, selection)) {
      void tick().then(() => panel?.reveal());
      return;
    }
    guard(() => setSelection(next));
  }

  /** The pick checkbox adds a control to the selection (or takes it out) in click order. */
  function toggle(control: string): void {
    // A note learned without a control waits for the field it belongs to.
    if (mode.unknown) {
      void mode.bind(control);
      return;
    }
    const next = selection.includes(control)
      ? selection.filter((entry) => entry !== control)
      : [...selection, control];
    guard(() => setSelection(next));
  }

  /** The list's header checkbox picks the given controls at once (none empties the selection). */
  function pickAll(ids: string[]): void {
    if (mode.unknown || sameList(ids, selection)) return;
    guard(() => setSelection(ids));
  }

  function clearSelection(): void {
    if (selection.length === 0) return;
    guard(() => setSelection([]));
  }

  /** The learn mode found a control (or bound a note to one): select it, open its panel. */
  function showLearned(control: string): void {
    cfg.clearDetectedControl();
    panelTab = 'control';
    select(control, { extend: false, context: false });
  }

  function remove(control: string): void {
    guard(() => setSelection(selection.filter((entry) => entry !== control)));
  }

  function assignDetected(control: string): void {
    const found = controls.find((entry) => entry.id === control);
    if (!found) return;
    cfg.clearDetectedControl();
    guard(() => {
      setSelection([control]);
      panelTab = 'control';
    });
  }

</script>

<section class="page devices-page">
  <h1>{t('Geräte')}</h1>

  {#if !formVisible}
    <ConflictNotice store={cfg} />
  {/if}

  <div class="layout">
    <aside>
      <h2>{t('Geräte')}</h2>
      <ul class="device-list">
        {#each cfg.visibleDevices as entry (entry.name)}
          <li>
            <button
              type="button"
              class={{ active: entry.name === cfg.selectedDevice && !orphansOpen }}
              onclick={() => selectDevice(entry.name)}
            >
              <strong>{entry.name}</strong>
              <div class="bank-slot">
                <BankBadge bank={liveBanks[entry.name]} />
              </div>
              <ActivityLeds
                name={entry.name}
                rx={activity[entry.name]?.rx}
                tx={activity[entry.name]?.tx}
              />
              <span>{entry.vendor_product}</span>
              <span class={{ missing: entry.detected === null }}>
                {entry.detected ? t('verbunden') : t('verbindung verloren')}
              </span>
            </button>
          </li>
        {/each}
        {#if orphans.length}
          <li>
            <button
              type="button"
              class={{ active: orphansOpen }}
              data-testid="orphans-entry"
              onclick={openOrphans}
            >
              <strong>{t('Ohne Gerät')}</strong>
              <div class="bank-slot"></div>
              <span>{orphans.length === 1 ? t('1 Eintrag') : tFill('{count} Einträge', { count: orphans.length })}</span>
            </button>
          </li>
        {/if}
      </ul>
    </aside>

    <div class="surface-area">
      {#if orphansOpen}
        <OrphanEntries store={cfg} title="Ohne Gerät" />
      {:else if device}
        <header class="surface-head">
          <div class="head-row">
            <div>
              <h2>{device.name}</h2>
              <p class="muted">{tFill('Profil {profile} · {product}', { profile: device.profile, product: device.vendor_product })}</p>
              {#if liveBanks[device.name]}
                <p class="live-bank" data-testid="live-bank">
                  {t('Läuft auf')} <BankBadge bank={liveBanks[device.name]} />
                </p>
              {/if}
            </div>
            <div class="head-controls">
              {#if device.layout}
                <div class="view-toggle" role="group" aria-label={t('Ansicht')} data-view={shownAs}>
                  <span class="thumb" aria-hidden="true"></span>
                  <button
                    type="button"
                    aria-pressed={shownAs === 'surface'}
                    onclick={() => showAs('surface')}
                  >
                    <LayoutGrid size={16} aria-hidden="true" />
                    {t('Fläche')}
                  </button>
                  <button
                    type="button"
                    aria-pressed={shownAs === 'list'}
                    onclick={() => showAs('list')}
                  >
                    <List size={16} aria-hidden="true" />
                    {t('Liste')}
                  </button>
                </div>
              {/if}
              <button
                type="button"
                aria-expanded={showSettings}
                aria-controls="settings-device"
                onclick={() => (showSettings = !showSettings)}
              >
                {t('Einstellungen')}
              </button>
              <label>
                {t('Bank')}
                <select
                  value={cfg.bank}
                  onchange={selectBank}
                >
                  {#each banks as entry (entry.number)}
                    <option value={entry.number}>
                      {tFill('Bank {bank} · Kanal {channel}', { bank: entry.number, channel: entry.channel })}
                    </option>
                  {/each}
                </select>
              </label>
            </div>
          </div>
          <LearnState store={cfg} {mode} {device} bank={cfg.bank} onAssign={assignDetected} />
        </header>

        {#if showSettings}
          <DeviceSettings store={cfg} status={store} {device} />
        {/if}

        {#if activeLearn}
          <p class="learn-hint" role="status">
            {t('Jetzt')} <strong>{activeLearn}</strong> {learnVerb(activeLearnKind)} – {t('das markierte Feld auf der Fläche zeigt die Stelle.')}
          </p>
        {/if}

        {#if shownAs === 'surface' && device.layout}
          <DeviceSurface
            layout={device.layout}
            assignments={Object.fromEntries(
              controls.map((item) => [item.id, cfg.labelFor(item) ?? 'frei']),
            )}
            markers={Object.fromEntries(controls.map((item) => [item.id, cfg.markerFor(item)]))}
            selected={highlighted}
            picked={selection}
            activeControl={activeLearn}
            activeKind={activeLearnKind}
            flashControl={mode.flash}
            interactive={!learningHere}
            onSelect={select}
            onToggle={toggle}
          />
        {:else}
          <ControlList
            store={cfg}
            {controls}
            {selection}
            activeControl={activeLearn}
            detectedControl={mode.flash ?? detectedHere}
            enabled={!learningHere}
            onSelect={select}
            onToggle={toggle}
            onPickAll={pickAll}
          />
        {/if}

        {#if selection.length}
          <SelectionBar
            controls={selectedControls}
            enabled={!learningHere}
            onRemove={remove}
            onClear={clearSelection}
          />
        {/if}

        {#if pending}
          <div class="banner warn" role="alertdialog" aria-label={t('Ungespeicherte Änderungen')} data-testid="confirm-switch">
            <p>{t('Das Panel hat ungespeicherte Änderungen. Jetzt wechseln und sie verwerfen?')}</p>
            <button type="button" class="danger" onclick={confirmPending}>{t('Verwerfen und wechseln')}</button>
            <button type="button" onclick={() => (waiting = null)}>{t('Weiter bearbeiten')}</button>
          </div>
        {/if}

        {#if selectedControls.length}
          <ControlPanel
            bind:this={panel}
            bind:tab={panelTab}
            {api}
            store={cfg}
            status={store}
            {device}
            controls={selectedControls}
          >
            {#snippet actions()}
              {#if selectedControls.length === 1 && device.backend === 'midi' && banks.length}
                <button type="button" onclick={() => void mode.guide(selection[0])}>
                  {t('Erneut anlernen')}
                </button>
              {/if}
            {/snippet}
          </ControlPanel>
        {:else}
          <p class="muted panel-hint" data-testid="panel-hint">
            {t('Ein Klick auf ein Control zeigt hier seine Belegung. Der Haken am Control nimmt es zur Auswahl dazu (in Klick-Reihenfolge); Shift- oder Strg-Klick geht als Abkürzung. Rechtsklick oder langes Drücken wählt ebenfalls aus.')}
          </p>
        {/if}
      {:else}
        <p class="muted">{t('Keine Geräte konfiguriert.')}</p>
      {/if}
    </div>
  </div>
</section>

<style>
  .layout {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 1rem;
  }

  .devices-page {
    max-width: none;
  }

  .device-list {
    display: flex;
    flex-wrap: wrap;
    gap: 0.4rem;
    padding: 0;
    list-style: none;
  }

  .device-list button {
    position: relative;
    display: grid;
    grid-template-rows: 1.55rem 1.4rem 1.1rem 1.1rem;
    align-content: start;
    width: 13rem;
    gap: 0.15rem;
    padding: 0.5rem 1.6rem 0.5rem 0.5rem;
    text-align: left;
  }

  .device-list strong,
  .device-list span:not(:global(.bank-badge)) {
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }

  .bank-slot {
    display: flex;
    align-items: center;
    min-width: 0;
  }

  .device-list button.active {
    background: var(--accent);
    border-color: var(--accent);
    color: var(--on-accent);
    outline: 2px solid var(--accent-hover);
  }

  .device-list button.active:hover:not(:disabled) {
    color: var(--on-accent);
  }

  .device-list button.active span:not(:global(.bank-badge)) {
    color: var(--on-accent);
    opacity: 0.72;
  }

  .device-list :global(.activity-leds) {
    position: absolute;
    top: 0.55rem;
    right: 0.5rem;
  }

  .device-list button.active :global(.activity-leds) {
    opacity: 1;
  }

  .device-list span:not(:global(.bank-badge)) {
    font-size: 0.7rem;
    color: var(--text-muted);
  }

  .missing {
    color: var(--danger);
  }

  .surface-area {
    min-width: 0;
  }

  .surface-head {
    margin-bottom: 0.75rem;
  }

  .head-row {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: end;
    gap: 1rem;
    margin-bottom: 0.6rem;
    min-width: 0;
  }

  .head-controls {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 0.6rem;
  }

  .head-controls label {
    display: grid;
    gap: 0.2rem;
    font-size: 0.8rem;
  }

  .view-toggle {
    --pad: 3px;
    position: relative;
    display: grid;
    grid-template-columns: 1fr 1fr;
    align-self: end;
    padding: var(--pad);
    background: var(--surface-inset);
    border: 1px solid var(--border);
    border-radius: 999px;
  }

  .view-toggle .thumb {
    position: absolute;
    z-index: 0;
    top: var(--pad);
    bottom: var(--pad);
    left: var(--pad);
    width: calc(50% - var(--pad));
    border-radius: 999px;
    background: var(--accent);
    transition: transform 0.22s cubic-bezier(0.2, 0.8, 0.2, 1);
  }

  .view-toggle[data-view='list'] .thumb {
    transform: translateX(100%);
  }

  .view-toggle button {
    position: relative;
    z-index: 1;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.4rem;
    margin: 0;
    min-height: 2rem;
    padding: 0.3rem 0.9rem;
    background: transparent;
    border: 0;
    border-radius: 999px;
    color: var(--text-muted);
    font-size: 0.9rem;
    line-height: 1;
    white-space: nowrap;
  }

  .view-toggle button:hover:not(:disabled) {
    background: transparent;
    border-color: transparent;
    color: var(--text);
  }

  .view-toggle button[aria-pressed='true'],
  .view-toggle button[aria-pressed='true']:hover:not(:disabled) {
    background: transparent;
    border-color: transparent;
    color: var(--on-accent);
  }

  @media (prefers-reduced-motion: reduce) {
    .view-toggle .thumb {
      transition: none;
    }
  }

  .surface-head h2,
  .surface-head p {
    margin: 0;
  }

  .live-bank {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    margin-top: 0.3rem;
    font-size: 0.75rem;
  }

  .panel-hint {
    margin: 0.75rem 0 0;
    font-size: 0.85rem;
  }

  select {
    padding: 0.3rem;
    background: var(--surface-inset);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    color: inherit;
  }

  .learn-hint {
    margin: 0 0 0.6rem;
    padding: 0.5rem 0.75rem;
    border: 1px solid #d4a72c;
    border-radius: var(--radius);
    background: rgba(255, 209, 102, 0.12);
    color: #ffe08a;
    font-size: 0.85rem;
  }

  .learn-hint strong {
    color: #fff3c4;
  }
</style>
