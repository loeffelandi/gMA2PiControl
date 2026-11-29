<script lang="ts">
  import type { FieldProps } from '../types';

  let { id, value, invalid = false, disabled = false, onchange }: FieldProps = $props();
</script>

<input
  {id}
  type="checkbox"
  role="switch"
  checked={value === true}
  {disabled}
  aria-invalid={invalid}
  onchange={(event) => onchange((event.currentTarget as HTMLInputElement).checked)}
/>
