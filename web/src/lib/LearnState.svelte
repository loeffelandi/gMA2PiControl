<script lang="ts">
  import type { DeviceEntry } from './api';
  import type { ConfigStore } from './configStore.svelte';
  import type { LearnMode } from './learnMode.svelte';
  import { t, tFill } from './locale.svelte';

  /**
   * The learn state in one place: the "Lernen" switch of the devices tab with
   * what the mode found (a control, a note waiting for a field) and the guided
   * note run, plus the plain status of a detection or note session started
   * anywhere - the inspector of the wiring shows only the latter.
   */
  interface Props {
    store: ConfigStore;
    /** The learn mode of the devices tab; without it the component only reports. */
    mode?: LearnMode;
    /** Shown device and bank of the devices tab. */
    device?: DeviceEntry | null;
    bank?: number;
    /** Open the assignment panel for the control the detection captured. */
    onAssign?: (control: string) => void;
    /** Switch to the devices tab, where the note session can be operated. */
    onOpenDevices?: () => void;
  }

  let { store, mode, device = null, bank = 1, onAssign, onOpenDevices }: Props = $props();

  const learn = $derived(store.learn);
  const session = $derived(store.deviceLearn);
  const detected = $derived(store.detectedControl);
  const ended = $derived(learn?.status === 'timeout' || learn?.status === 'cancelled');
  const sessionHere = $derived(
    mode !== undefined &&
      session?.active === true &&
      session.device === device?.name &&
      session.bank === bank,
  );
  const canGuide = $derived(
    mode !== undefined && device !== null && device.backend === 'midi' && !session?.active,
  );
  const lockText = $derived.by(() => {
    if (!mode || mode.on) return null;
    if (learn?.status === 'active') {
      return learn.device
        ? tFill('Es läuft bereits eine Control-Erkennung ({device}).', { device: learn.device })
        : t('Es läuft bereits eine Control-Erkennung.');
    }
    if (session?.active) {
      return tFill('Es läuft bereits eine Noten-Sitzung für {device}, Bank {bank}.', {
        device: session.device ?? '',
        bank: session.bank ?? '',
      });
    }
    return null;
  });

  let busy = $state(false);

  function expecting(kind: string | undefined): string {
    if (kind === 'key') return t('eine Taste drücken');
    if (kind === 'encoder') return t('einen Encoder drehen');
    return t('eine Taste drücken oder einen Encoder drehen');
  }

  async function run(action: () => Promise<void>): Promise<void> {
    busy = true;
    try {
      await action();
    } finally {
      busy = false;
    }
  }

  function toggle(event: Event & { currentTarget: HTMLInputElement }): void {
    const field = event.currentTarget;
    void mode?.set(field.checked).finally(() => {
      // A refused start leaves the switch where the mode really is.
      field.checked = mode?.on ?? false;
    });
  }

  function cancelDetection(): Promise<void> {
    return run(async () => {
      if (mode?.on) mode.stop();
      else await store.cancelLearn();
    });
  }
</script>

{#if mode && device}
  <div class="learn-head">
    <label class="learn-switch">
      <input
        type="checkbox"
        role="switch"
        checked={mode.on}
        disabled={lockText !== null}
        onchange={toggle}
      />
      {t('Lernen')}
    </label>
    {#if lockText}
      <span class="muted" data-testid="learn-locked">{lockText}</span>
    {/if}
  </div>
{/if}

{#if learn?.status === 'active'}
  <p class="learn-bar" role="status" data-testid="learn-active">
    {#if mode?.on}
      {t('Lernen aktiv')}{learn.device ? ` (${learn.device})` : ''} – {t('bitte')} {expecting(learn.kind)}.
    {:else}
      {t('Control-Erkennung läuft')}{learn.device ? ` (${learn.device})` : ''} – {t('bitte')} {expecting(learn.kind)}.
    {/if}
    <button type="button" disabled={busy} onclick={cancelDetection}>{t('Abbrechen')}</button>
  </p>
{:else if learn?.status === 'timeout' && !mode}
  <p class="learn-bar muted" role="status" data-testid="learn-ended">
    {t('Learn abgelaufen – keine Eingabe erkannt.')}
  </p>
{/if}

{#if mode?.notice}
  <p class="learn-bar muted" role="status" data-testid="learn-notice">{t(mode.notice)}</p>
{/if}

{#if detected && !ended && !mode?.on}
  <p class="learn-bar" role="status" data-testid="learn-detected">
    {t('Erkannt:')} <strong>{detected.control}</strong>
    {#if onAssign}
      <button type="button" onclick={() => onAssign(detected.control)}>{t('Zuweisen')}</button>
    {/if}
    <button type="button" onclick={() => store.clearDetectedControl()}>{t('Schließen')}</button>
  </p>
{/if}

{#if mode?.unknown}
  <p class="learn-bar" role="status" data-testid="learn-unknown">
    {tFill('Note {note} auf Kanal {channel} – Feld anklicken', {
      note: mode.unknown.note,
      channel: mode.unknown.channel,
    })}
    <button type="button" disabled={mode.binding} onclick={() => mode.dropUnknown()}>{t('Verwerfen')}</button>
  </p>
{/if}

{#if mode?.bindError}
  <p class="learn-bar error" role="alert" data-testid="learn-bind-error">{t(mode.bindError)}</p>
{/if}

{#if mode && sessionHere}
  <section class="learn-session" data-testid="learn-session">
    <h3>{tFill('Anlernen · {device} · Bank {bank}', { device: session?.device ?? '', bank: session?.bank ?? '' })}</h3>
    <p>
      {session?.index ?? 0} / {session?.total ?? 0}
      {#if session?.current}
        · {t('aktiv:')} <strong>{session.current}</strong>
      {/if}
      · {tFill('Kanal {channel}', { channel: session?.channel ?? '' })}
    </p>
    {#if session?.error}
      <p class="error" role="alert">{session.error}</p>
    {/if}
    {#if session?.paused}
      <p class="muted">{t('Pausiert – Control erneut bedienen oder überspringen.')}</p>
    {/if}
    <div class="row">
      <button
        type="button"
        disabled={busy || !session?.current}
        onclick={() => run(() => store.skipDeviceLearn())}
      >
        {t('Überspringen')}
      </button>
      <button type="button" disabled={busy} onclick={() => run(() => store.cancelDeviceLearn())}>
        {t('Abbrechen')}
      </button>
      <button type="button" disabled={busy} onclick={() => run(() => store.finishDeviceLearn())}>
        {t('Fertig')}
      </button>
    </div>
  </section>
{:else if session?.active}
  <p class="learn-bar" role="status" data-testid="note-learn-active">
    {tFill('Noten-Anlernen läuft für {device}, Bank {bank}', {
      device: session.device ?? '',
      bank: session.bank ?? '',
    })}
    {#if session.current}
      · {t('aktiv:')} <strong>{session.current}</strong>
    {/if}
    {#if mode}
      – {t('bitte dort abschließen oder hier')}
      <button type="button" disabled={busy} onclick={() => run(() => store.cancelDeviceLearn())}>
        {t('Abbrechen')}
      </button>
    {:else if onOpenDevices}
      <button type="button" onclick={onOpenDevices}>{t('Zum Geräte-Tab')}</button>
    {/if}
  </p>
{:else if mode && canGuide && mode.on}
  <div class="learn-guide">
    <button type="button" disabled={busy || mode.binding} onclick={() => run(() => mode.guide())}>
      {t('Alle ungebundenen der Reihe nach')}
    </button>
  </div>
{/if}

{#if store.learnError}
  <p class="learn-bar error" role="alert">{t(store.learnError)}</p>
{/if}

<style>
  .learn-head {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.6rem;
    margin: 0 0 0.6rem;
    font-size: 0.85rem;
  }

  .learn-switch {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    font-weight: 500;
  }

  .learn-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 0.5rem;
    margin: 0 0 0.6rem;
    padding: 0.5rem 0.75rem;
    border: 1px solid #d4a72c;
    border-radius: var(--radius);
    background: rgba(255, 209, 102, 0.12);
    font-size: 0.85rem;
  }

  .learn-session {
    display: grid;
    gap: 0.5rem;
    margin: 0 0 0.6rem;
    padding: 0.75rem;
    background: var(--surface);
    border: 1px solid var(--accent-dim);
    border-radius: var(--radius);
  }

  .learn-session h3 {
    margin: 0;
    font-size: 0.9rem;
    font-weight: 500;
  }

  .learn-session p {
    margin: 0;
    font-size: 0.8rem;
  }

  .row {
    display: flex;
    gap: 0.5rem;
  }

  .learn-guide {
    margin: 0 0 0.6rem;
  }

  .muted {
    color: var(--text-muted);
  }

  .learn-bar.muted {
    border-color: var(--border);
    background: transparent;
  }

  .error {
    color: var(--danger);
  }

  .learn-bar.error {
    border-color: var(--danger);
    background: transparent;
  }
</style>
