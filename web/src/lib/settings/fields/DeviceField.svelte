<script lang="ts">
  import type { DeviceEntry } from '../../api';
  import { t, tFill } from '../../locale.svelte';
  import type { FieldProps } from '../types';

  interface Props extends FieldProps {
    devices?: readonly DeviceEntry[];
  }

  let { spec, id, value, invalid = false, disabled = false, onchange, devices = [] }: Props =
    $props();

  const offered = $derived(spec.ref_kind === 'led' ? devices.filter((device) => device.led) : devices);
  // `null` (nullable) means "the default applies", an empty default means "any device".
  const emptyLabel = $derived(
    spec.nullable ? t('automatisch') : spec.default === '' ? t('jedes Gerät') : null,
  );
  const current = $derived(typeof value === 'string' ? value : '');
  const unknown = $derived(current !== '' && !offered.some((device) => device.name === current));

  function choose(event: Event): void {
    const next = (event.currentTarget as HTMLSelectElement).value;
    if (next === '') onchange(spec.nullable ? null : '');
    else onchange(next);
  }
</script>

<select {id} value={current} {disabled} aria-invalid={invalid} onchange={choose}>
  {#if emptyLabel}
    <option value="">{emptyLabel}</option>
  {:else if current === ''}
    <option value="" disabled>{t('Gerät wählen…')}</option>
  {/if}
  {#each offered as device (device.name)}
    <option value={device.name}>{device.name}</option>
  {/each}
  {#if unknown}
    <option value={current}>{tFill('{name} (nicht konfiguriert)', { name: current })}</option>
  {/if}
</select>
