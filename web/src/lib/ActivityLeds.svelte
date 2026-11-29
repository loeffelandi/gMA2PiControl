<script lang="ts">
  /** Length of one LED pulse in milliseconds. */
  const PULSE_MS = 400;

  interface Props {
    /** Device name, exposed as `data-device` for tests and styling hooks. */
    name: string;
    /** Received-input counter; `undefined` keeps the LED dark. */
    rx?: number;
    /** Sent-output counter; `undefined` keeps the LED dark. */
    tx?: number;
  }

  let { name, rx, tx }: Props = $props();

  let pulseRx = $state(false);
  let pulseTx = $state(false);

  // Counters seen before the latest change. The first value only sets the
  // baseline, so mounting never pulses; a lower value (counter reset after a
  // reconnect) moves the baseline without pulsing.
  let lastRx: number | undefined;
  let lastTx: number | undefined;
  let rxTimer: ReturnType<typeof setTimeout> | undefined;
  let txTimer: ReturnType<typeof setTimeout> | undefined;

  $effect(() => {
    const value = rx;
    if (lastRx !== undefined && value !== undefined && value > lastRx) {
      pulseRx = true;
      clearTimeout(rxTimer);
      rxTimer = setTimeout(() => {
        pulseRx = false;
      }, PULSE_MS);
    }
    lastRx = value;
  });

  $effect(() => {
    const value = tx;
    if (lastTx !== undefined && value !== undefined && value > lastTx) {
      pulseTx = true;
      clearTimeout(txTimer);
      txTimer = setTimeout(() => {
        pulseTx = false;
      }, PULSE_MS);
    }
    lastTx = value;
  });

  $effect(() => () => {
    clearTimeout(rxTimer);
    clearTimeout(txTimer);
  });
</script>

<span class="activity-leds" data-device={name} aria-hidden="true">
  {#key rx}
    <i class={['activity-led rx', { pulse: pulseRx }]}></i>
  {/key}
  {#key tx}
    <i class={['activity-led tx', { pulse: pulseTx }]}></i>
  {/key}
</span>
