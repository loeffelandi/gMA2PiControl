<script lang="ts">
  import type { FieldProps } from '../types';

  let { spec, id, value, invalid = false, disabled = false, onchange }: FieldProps = $props();
</script>

<input
  {id}
  class="path"
  type="text"
  value={typeof value === 'string' ? value : ''}
  placeholder={spec.nullable ? 'nicht gesetzt' : '/pfad/zur/datei'}
  {disabled}
  autocomplete="off"
  spellcheck="false"
  aria-invalid={invalid}
  oninput={(event) => {
    const text = (event.currentTarget as HTMLInputElement).value;
    onchange(text === '' && spec.nullable ? null : text);
  }}
/>

<style>
  .path {
    font-family: var(--font-mono);
    min-width: 16rem;
  }
</style>
