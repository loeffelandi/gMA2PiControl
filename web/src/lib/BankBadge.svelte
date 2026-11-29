<script lang="ts">
  import type { BankInfo } from './api';

  interface Props {
    /** Banks of the device; without them (no software banks) nothing is shown. */
    bank?: BankInfo;
  }

  let { bank }: Props = $props();
</script>

{#if bank}
  <span
    class="bank-badge"
    data-testid="bank-badge"
    title={bank.shown === bank.active
      ? 'Aktive Bank'
      : `Aktive Bank (das Gerät steht auf Bank ${bank.shown})`}
  >
    Bank {bank.active}
  </span>
{/if}

<style>
  .bank-badge {
    padding: 0.05rem 0.45rem;
    border-radius: 999px;
    border: 1px solid var(--accent, currentColor);
    color: var(--accent, inherit);
    font-size: 0.7rem;
    font-weight: 600;
    white-space: nowrap;
  }
</style>
