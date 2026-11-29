<script lang="ts">
  import type { FieldProps } from '../types';

  let { spec, id, value, invalid = false, disabled = false, onchange }: FieldProps = $props();
</script>

<input
  {id}
  type="text"
  value={typeof value === 'string' ? value : ''}
  placeholder={spec.nullable ? 'nicht gesetzt' : undefined}
  {disabled}
  autocomplete="off"
  spellcheck="false"
  aria-invalid={invalid}
  oninput={(event) => {
    const text = (event.currentTarget as HTMLInputElement).value;
    onchange(text === '' && spec.nullable ? null : text);
  }}
/>
