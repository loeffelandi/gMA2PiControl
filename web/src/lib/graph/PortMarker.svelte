<script lang="ts">
  import { SIGNAL_STYLES, type SignalType } from './catalog';
  import { iconForSignal } from './nodeIcons';

  interface Props {
    type: SignalType;
    x: number;
    y: number;
    /** Level is on / the port is highlighted. */
    active?: boolean;
    /** Live values are stale: keep the icon, lose the colour. */
    stale?: boolean;
    radius?: number;
  }

  let { type, x, y, active = false, stale = false, radius = 6 }: Props = $props();

  const style = $derived(SIGNAL_STYLES[type]);
  const Icon = $derived(iconForSignal(type));
  const size = $derived(radius * 2 + 2);
  const on = $derived(active && !stale);
  const color = $derived(stale ? 'var(--text-muted)' : on ? 'var(--surface)' : style.color);
</script>

{#if on}
  <circle data-on="true" cx={x} cy={y} r={radius + 3} fill={style.color} />
{/if}
<Icon
  x={x - size / 2}
  y={y - size / 2}
  width={size}
  height={size}
  {color}
  data-signal={type}
/>
