<script lang="ts">
  import { replacingGraphId, useOpenWiring } from './wiringLink';

  interface Props {
    config: unknown;
  }

  let { config }: Props = $props();

  const open = useOpenWiring();
  const id = $derived(replacingGraphId(config));
</script>

{#if open}
  <a
    class="wiring-link"
    data-testid="wiring-link"
    href={id ? `#/wiring/${encodeURIComponent(id)}` : '#/wiring'}
    onclick={(event) => {
      event.preventDefault();
      open(id);
    }}>Zum Verdrahten</a
  >
{/if}
