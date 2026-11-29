/**
 * Live values of one graph.
 *
 * While a graph is open the daemon is asked to publish its changes (a lease
 * of ten seconds, renewed every five).  The first picture comes from
 * `GET /api/graph/state`; after that `graph_signals` events keep it current.
 * Levels and numbers are values; pulses and encoder steps arrive as `events`
 * (they are gone from the values right after the evaluation) and are kept as
 * a counter per output, so the drawing can flash once per event.  When the
 * event stream or a renewal fails the values are marked stale instead of
 * being shown as if they were current.
 */

import type { ApiClient, GraphSignalsEvent } from '../api';
import type { StatusStore } from '../status';

export type SignalValue = boolean | number;

export interface Flash {
  /** Counts events; a changed count restarts the flash. */
  count: number;
  /** Last value: `true` for a pulse, the (signed) step for a delta. */
  value: SignalValue;
}

export interface LiveOptions {
  /** Lease renewal in milliseconds. */
  renewMs?: number;
}

export class GraphLive {
  /** Output values by `node.port`. */
  values = $state.raw<Readonly<Record<string, SignalValue>>>({});
  /** Pulses and steps by `node.port`. */
  flashes = $state.raw<Readonly<Record<string, Flash>>>({});
  /** Internal state of state nodes by node id. */
  states = $state.raw<Readonly<Record<string, Record<string, unknown>>>>({});
  /** True while the values may be out of date. */
  stale = $state(true);
  running = $state(false);
  error = $state<string | null>(null);

  private graph: string | null = null;
  private timer: ReturnType<typeof setInterval> | null = null;
  private unsubscribe: (() => void) | null = null;
  private seen: GraphSignalsEvent | null = null;
  private wasOpen = false;
  private run = 0;

  constructor(
    private readonly api: ApiClient,
    private readonly status: StatusStore,
    private readonly options: LiveOptions = {},
  ) {}

  /** Start following `graph`; a running session on another graph ends first. */
  async start(graph: string): Promise<void> {
    this.stop();
    this.graph = graph;
    this.running = true;
    this.stale = true;
    this.seen = this.status.state.graphSignals;
    this.wasOpen = this.status.state.connection === 'open';
    const run = this.run;
    this.unsubscribe = this.status.subscribe(() => this.onStatus());
    this.timer = setInterval(() => void this.renew(), this.options.renewMs ?? 5000);
    await this.refresh(run);
  }

  /** End the session: no renewal, so the daemon stops publishing after the lease ran out. */
  stop(): void {
    this.run += 1;
    this.running = false;
    this.graph = null;
    if (this.timer !== null) clearInterval(this.timer);
    this.timer = null;
    this.unsubscribe?.();
    this.unsubscribe = null;
    this.values = {};
    this.flashes = {};
    this.states = {};
    this.stale = true;
    this.error = null;
  }

  /** Read the state and take the lease; the order matters: lease first, so nothing slips between. */
  private async refresh(run: number): Promise<void> {
    const graph = this.graph;
    if (!graph) return;
    try {
      await this.api.graphWatch(graph);
      const live = await this.api.graphState(graph);
      if (run !== this.run) return;
      const nodes = live.graphs[graph]?.nodes ?? {};
      const values: Record<string, SignalValue> = {};
      const states: Record<string, Record<string, unknown>> = {};
      for (const [node, entry] of Object.entries(nodes)) {
        for (const [port, value] of Object.entries(entry.out ?? {})) values[`${node}.${port}`] = value;
        states[node] = entry.state ?? {};
      }
      this.values = values;
      this.states = states;
      this.error = null;
      this.stale = this.status.state.connection !== 'open';
    } catch (cause) {
      if (run !== this.run) return;
      this.stale = true;
      this.error = cause instanceof Error ? cause.message : 'Live-Werte nicht verfügbar';
    }
  }

  private async renew(): Promise<void> {
    const graph = this.graph;
    if (!graph) return;
    const run = this.run;
    try {
      await this.api.graphWatch(graph);
      if (run !== this.run) return;
      this.error = null;
    } catch (cause) {
      if (run !== this.run) return;
      this.stale = true;
      this.error = cause instanceof Error ? cause.message : 'Live-Werte nicht verfügbar';
    }
  }

  private onStatus(): void {
    if (!this.graph) return;
    const open = this.status.state.connection === 'open';
    if (!open) {
      this.stale = true;
    } else if (!this.wasOpen) {
      // The stream is back: events were missed, so take a fresh picture.
      void this.refresh(this.run);
    }
    this.wasOpen = open;
    const event = this.status.state.graphSignals;
    if (event && event !== this.seen) {
      this.seen = event;
      if (event.graph === this.graph) this.apply(event);
    }
  }

  private apply(event: GraphSignalsEvent): void {
    const values = { ...this.values };
    for (const [node, ports] of Object.entries(event.nodes)) {
      for (const [port, value] of Object.entries(ports)) values[`${node}.${port}`] = value;
    }
    this.values = values;
    if (event.events) {
      const flashes = { ...this.flashes };
      for (const [node, ports] of Object.entries(event.events)) {
        for (const [port, value] of Object.entries(ports)) {
          const key = `${node}.${port}`;
          flashes[key] = { count: (flashes[key]?.count ?? 0) + 1, value };
        }
      }
      this.flashes = flashes;
    }
    if (this.status.state.connection === 'open' && this.error === null) this.stale = false;
  }
}
