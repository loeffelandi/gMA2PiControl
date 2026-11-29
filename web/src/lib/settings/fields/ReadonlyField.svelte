<script lang="ts">
  import type { FieldProps } from '../types';

  let { spec, id, value }: FieldProps = $props();
</script>

<span class="readonly" {id} data-testid="readonly-field">
  <code>{value === undefined || value === null ? '–' : JSON.stringify(value)}</code>
  <span class="note">Typ „{spec.type}“ ist nur lesbar.</span>
</span>

<style>
  code {
    font-family: var(--font-mono);
  }

  .note {
    color: var(--text-muted);
    font-size: 0.8rem;
    margin-left: 0.5rem;
  }
</style>
