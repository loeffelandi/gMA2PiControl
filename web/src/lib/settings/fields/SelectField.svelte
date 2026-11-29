<script lang="ts">
  import type { FieldProps } from '../types';

  let { spec, id, value, invalid = false, disabled = false, onchange }: FieldProps = $props();

  const options = $derived(spec.enum ?? []);
  // A stored value outside the list stays visible instead of silently changing.
  const unknown = $derived(typeof value === 'string' && !options.includes(value) ? value : null);
</script>

<select
  {id}
  {disabled}
  aria-invalid={invalid}
  onchange={(event) => onchange((event.currentTarget as HTMLSelectElement).value)}
>
  {#if unknown !== null}
    <option value={unknown} selected>{unknown} (unbekannt)</option>
  {/if}
  {#each options as option (option)}
    <option value={option} selected={option === value}>{option}</option>
  {/each}
</select>
