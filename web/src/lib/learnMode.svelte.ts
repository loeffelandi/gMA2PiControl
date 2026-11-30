/**
 * The learn mode of the devices tab.
 *
 * One switch runs detection sessions of the kind `any` back to back: the first
 * event decides between key and encoder, the result is shown, and the next
 * session starts - until the switch goes off, the tab is left, the device
 * changes or nothing comes for 15 seconds.  A known control is handed to the
 * tab (select, flash, open the panel); a note no bank binds yet is kept until
 * the user clicks a field to bind it.  "Alle ungebundenen der Reihe nach" runs
 * the guided note session inside the mode and the mode takes over again when
 * it ends; after its last control the mode finishes it by itself.
 *
 * Create it while a component initialises: it follows the store's learn state
 * with effects.
 */

import { untrack } from 'svelte';

import type { DeviceEntry, LearnResult } from './api';
import { tFill } from './locale.svelte';
import type { ConfigStore } from './configStore.svelte';
import type { ControlInfo } from './deviceControls';

/** Without any input for this long the mode ends (the daemon's session timeout). */
export const LEARN_IDLE_MS = 15_000;
/** The key-up lock of the daemon after a captured key ends within two seconds. */
export const LEARN_RETRY_MS = 250;
const LEARN_RETRIES = 12;
/** How long a learned control flashes on the surface. */
export const LEARN_FLASH_MS = 1600;

export interface LearnModeHooks {
  device: () => DeviceEntry | null;
  bank: () => number;
  controls: () => readonly ControlInfo[];
  /** A known control was operated or bound: select it and open its panel. */
  onKnown: (control: string) => void;
}

/** A note no bank binds to a control, waiting for a click on a field. */
export interface UnknownNote {
  device: string;
  note: number;
  channel: number;
}

export type LearnEnd = 'off' | 'idle';

export class LearnMode {
  /** The "Lernen" switch. */
  on = $state(false);
  /** Captured note without control; the next click on a field binds it. */
  unknown = $state.raw<UnknownNote | null>(null);
  /** Why the mode ended on its own, as a sentence. */
  notice = $state<string | null>(null);
  /** The daemon's refusal of the last bind. */
  bindError = $state<string | null>(null);
  binding = $state(false);
  /** The control that was just learned, for a short flash. */
  flash = $state.raw<string | null>(null);

  private readonly store: ConfigStore;
  private readonly hooks: LearnModeHooks;
  private seenLearn: LearnResult | null;
  private seenSession: unknown;
  private run = 0;
  /** The guided session runs; no detection until it ends. */
  private guided = false;
  private guidedStarting = false;
  /** The guided session was started by this mode. */
  private guidedOwned = false;
  private finishing = false;
  private startedFor: string | null = null;
  private idleTimer: ReturnType<typeof setTimeout> | null = null;
  private flashTimer: ReturnType<typeof setTimeout> | null = null;
  private retryTimer: ReturnType<typeof setTimeout> | null = null;

  constructor(store: ConfigStore, hooks: LearnModeHooks) {
    this.store = store;
    this.hooks = hooks;
    // What was there before the mode started is not its business.
    this.seenLearn = untrack(() => store.learn);
    this.seenSession = untrack(() => store.deviceLearn);

    $effect(() => {
      const result = store.learn;
      untrack(() => this.onLearn(result));
    });
    $effect(() => {
      const session = store.deviceLearn;
      untrack(() => this.onSession(session));
    });
    // Another device (chosen elsewhere, or the device is gone) ends the mode.
    $effect(() => {
      const name = hooks.device()?.name ?? null;
      untrack(() => {
        if (this.on && !this.guided && name !== this.startedFor) this.stop();
      });
    });
  }

  /** The device and bank of the guided session, if it is the one shown. */
  private sessionHere(): boolean {
    const session = this.store.deviceLearn;
    const device = this.hooks.device();
    return (
      session?.active === true &&
      device !== null &&
      session.device === device.name &&
      session.bank === this.hooks.bank()
    );
  }

  // -- switch ----------------------------------------------------------------

  async set(next: boolean): Promise<void> {
    if (next) await this.start();
    else this.stop();
  }

  async start(): Promise<void> {
    if (this.on) return;
    const device = this.hooks.device();
    if (!device) return;
    if (this.store.anyLearnActive) {
      this.store.learnError = 'Es läuft bereits eine Lern-Sitzung.';
      return;
    }
    this.store.learnError = null;
    this.notice = null;
    this.bindError = null;
    this.unknown = null;
    this.startedFor = device.name;
    this.on = true;
    await this.begin();
  }

  /** Switch off: detection and a guided session of this mode end, nothing is saved. */
  stop(reason: LearnEnd = 'off'): void {
    this.cancelTimers();
    this.run += 1;
    const wasOn = this.on;
    this.on = false;
    this.unknown = null;
    this.bindError = null;
    this.startedFor = null;
    if (reason === 'idle' && wasOn) this.notice = 'Lernen beendet: 15 s ohne Eingabe.';
    if (!wasOn) return;
    if (this.store.learn?.status === 'active') void this.store.cancelLearn();
    if (this.guidedOwned && this.store.deviceLearn?.active) void this.store.cancelDeviceLearn();
    this.guided = false;
    this.guidedOwned = false;
  }

  /** The tab goes away: whatever this mode started ends with it. */
  dispose(): void {
    const guidedHere = this.sessionHere();
    this.stop();
    if (guidedHere && this.store.deviceLearn?.active) void this.store.cancelDeviceLearn();
    if (this.flashTimer) clearTimeout(this.flashTimer);
    this.flashTimer = null;
  }

  // -- detection loop --------------------------------------------------------

  /** Start the next detection session; retries while the daemon still holds the key-up lock. */
  private async begin(): Promise<void> {
    const token = (this.run += 1);
    for (let attempt = 0; attempt < LEARN_RETRIES; attempt += 1) {
      const name = this.startedFor;
      if (!this.on || this.guided || token !== this.run || !name) return;
      const outcome = await this.store.startAnyLearn(name);
      if (!this.on || this.guided || token !== this.run) {
        // The mode ended while the request was on its way.
        if (outcome === 'started') void this.store.cancelLearn();
        return;
      }
      if (outcome === 'started') {
        this.armIdle();
        return;
      }
      if (outcome === 'failed') {
        this.stop();
        return;
      }
      await new Promise<void>((resolve) => {
        this.retryTimer = setTimeout(resolve, LEARN_RETRY_MS);
      });
      this.retryTimer = null;
    }
    if (this.on && token === this.run) {
      this.store.learnError = 'Es läuft bereits eine Lern-Sitzung.';
      this.stop();
    }
  }

  private armIdle(): void {
    if (this.idleTimer) clearTimeout(this.idleTimer);
    this.idleTimer = setTimeout(() => {
      this.idleTimer = null;
      this.stop('idle');
    }, LEARN_IDLE_MS);
  }

  private cancelTimers(): void {
    if (this.idleTimer) clearTimeout(this.idleTimer);
    this.idleTimer = null;
    if (this.retryTimer) clearTimeout(this.retryTimer);
    this.retryTimer = null;
  }

  private onLearn(result: LearnResult | null): void {
    if (result === this.seenLearn) return;
    this.seenLearn = result;
    if (!this.on || this.guided || !result) return;
    if (result.status === 'timeout') this.stop('idle');
    else if (result.status === 'cancelled') this.stop();
    else if (result.status === 'captured') void this.captured(result);
  }

  private async captured(result: LearnResult): Promise<void> {
    if (this.idleTimer) clearTimeout(this.idleTimer);
    this.idleTimer = null;
    this.notice = null;
    if (result.control) {
      this.store.clearDetectedControl();
      this.unknown = null;
      this.bindError = null;
      if (this.hooks.controls().some((entry) => entry.id === result.control)) {
        this.showLearned(result.control);
      } else {
        this.notice = tFill('Das Control „{control}“ hat dieses Gerät nicht.', {
          control: result.control,
        });
      }
    } else if (typeof result.note === 'number' && typeof result.channel === 'number') {
      this.store.clearDetectedControl();
      this.bindError = null;
      this.unknown = { device: result.device ?? this.startedFor ?? '', note: result.note, channel: result.channel };
    }
    await this.begin();
  }

  private showLearned(control: string): void {
    this.flash = control;
    if (this.flashTimer) clearTimeout(this.flashTimer);
    this.flashTimer = setTimeout(() => {
      this.flashTimer = null;
      this.flash = null;
    }, LEARN_FLASH_MS);
    this.hooks.onKnown(control);
  }

  // -- note binding ----------------------------------------------------------

  /** Bind the waiting note to `control` in the shown bank and save it. */
  async bind(control: string): Promise<void> {
    const pending = this.unknown;
    const device = this.hooks.device();
    if (!pending || !device || this.binding) return;
    this.binding = true;
    this.bindError = null;
    try {
      const message = await this.store.bindDeviceNote({
        device: device.name,
        bank: this.hooks.bank(),
        control,
        channel: pending.channel,
        note: pending.note,
      });
      if (message !== null) {
        this.bindError = message;
        return;
      }
      this.unknown = null;
      this.showLearned(control);
    } finally {
      this.binding = false;
    }
  }

  /** Forget the waiting note without binding it. */
  dropUnknown(): void {
    this.unknown = null;
    this.bindError = null;
  }

  // -- guided run ------------------------------------------------------------

  /** "Alle ungebundenen der Reihe nach", or one control again; the mode goes on afterwards. */
  async guide(control?: string): Promise<void> {
    const device = this.hooks.device();
    if (!device) return;
    this.guidedStarting = true;
    this.guided = true;
    this.cancelTimers();
    this.run += 1;
    this.startedFor = device.name;
    this.on = true;
    this.notice = null;
    this.unknown = null;
    this.bindError = null;
    try {
      // The one session slot is the detection's until it gives way.
      if (this.store.learn?.status === 'active') await this.store.cancelLearn();
      await this.store.startDeviceLearn(device.name, this.hooks.bank(), control);
      this.guidedOwned = this.store.deviceLearn?.active === true;
    } finally {
      this.guidedStarting = false;
    }
    if (!this.store.deviceLearn?.active) this.resume();
  }

  private resume(): void {
    this.guided = false;
    this.guidedOwned = false;
    if (this.on) void this.begin();
  }

  private onSession(session: unknown): void {
    if (session === this.seenSession) return;
    this.seenSession = session;
    const status = this.store.deviceLearn;
    if (status?.active) {
      // The last control is done: the surface closes the session itself.
      if (this.sessionHere() && status.current == null && !this.finishing) {
        this.finishing = true;
        void this.store.finishDeviceLearn().finally(() => {
          this.finishing = false;
        });
      }
      return;
    }
    if (this.guided && !this.guidedStarting) this.resume();
  }
}
