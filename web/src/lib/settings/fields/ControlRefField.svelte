<script lang="ts">
  import { t, tFill } from '../../locale.svelte';
  import type { ControlOption, FieldProps } from '../types';

  interface Props extends FieldProps {
    controls?: readonly ControlOption[];
    /**
     * The control `auto` stands for: a name, `null` for none, `undefined` while
     * the daemon has not reported it.
     */
    resolved?: string | null;
  }

  let {
    spec,
    id,
    value,
    invalid = false,
    disabled = false,
    onchange,
    controls = [],
    resolved = undefined,
  }: Props = $props();

  const symbolLabel = (symbol: string): string =>
    symbol === 'auto' ? t('automatisch') : symbol === 'none' ? t('keiner (aus)') : symbol;

  const symbols = $derived(spec.symbols ?? []);
  const current = $derived(typeof value === 'string' ? value : '');
  const known = $derived(
    current === '' ||
      symbols.includes(current) ||
      controls.some((option) => option.id === current),
  );
  const autoText = $derived(
    current !== 'auto' || resolved === undefined
      ? null
      : resolved === null
        ? t('automatisch: aus (kein Control gefunden)')
        : tFill('automatisch: {control}', { control: resolved }),
  );

  function handle(event: Event): void {
    const next = (event.currentTarget as HTMLSelectElement).value;
    onchange(next === '' ? null : next);
  }
</script>

<span class="ref">
  <select {id} {disabled} aria-invalid={invalid || !known} onchange={handle}>
    {#if spec.nullable}
      <option value="" selected={current === ''}>{t('nicht gesetzt')}</option>
    {/if}
    {#each symbols as symbol (symbol)}
      <option value={symbol} selected={symbol === current}>{symbolLabel(symbol)}</option>
    {/each}
    {#if !known}
      <option value={current} selected>{tFill('{name} (unbekannt)', { name: current })}</option>
    {/if}
    {#each controls as option (option.id)}
      <option value={option.id} selected={option.id === current}>{option.label}</option>
    {/each}
  </select>
  {#if autoText}<span class="auto" data-testid="auto-control">{autoText}</span>{/if}
  {#if !known}
    <span class="auto" data-testid="unknown-control">
      {tFill('„{name}“ ist an keinem verbundenen Gerät bekannt; der Dienst prüft es beim Speichern.', { name: current })}
    </span>
  {/if}
</span>

<style>
  .ref {
    display: inline-flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 0.25rem;
    max-width: 100%;
  }

  select {
    max-width: 100%;
  }

  .auto {
    color: var(--text-muted);
    font-size: 0.85rem;
  }
</style>
