<script lang="ts">
  import { SIGNAL_STYLES, type SignalType } from './catalog';

  interface Props {
    type: SignalType;
    x: number;
    y: number;
    /** Level is on / the port is highlighted. */
    active?: boolean;
    radius?: number;
  }

  let { type, x, y, active = false, radius = 6 }: Props = $props();

  const style = $derived(SIGNAL_STYLES[type]);
  const fill = $derived(active ? style.color : 'var(--surface-inset)');
  const points = $derived(
    style.shape === 'diamond'
      ? `${x},${y - radius - 1} ${x + radius + 1},${y} ${x},${y + radius + 1} ${x - radius - 1},${y}`
      : `${x - radius},${y - radius} ${x + radius + 1},${y} ${x - radius},${y + radius}`,
  );
</script>

{#if style.shape === 'circle'}
  <circle cx={x} cy={y} r={radius} {fill} stroke={style.color} stroke-width="2" data-shape="circle" />
{:else if style.shape === 'square'}
  <rect
    x={x - radius}
    y={y - radius}
    width={radius * 2}
    height={radius * 2}
    {fill}
    stroke={style.color}
    stroke-width="2"
    data-shape="square"
  />
{:else}
  <polygon {points} {fill} stroke={style.color} stroke-width="2" data-shape={style.shape} />
{/if}
