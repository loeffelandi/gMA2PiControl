<script lang="ts">
  import { t } from '../locale.svelte';
  import type { Attachment } from 'svelte/attachments';
  import SquareFunction from '@lucide/svelte/icons/square-function';

  interface Props {
    /** All devices of the open graph, with their colour. Empty => no device chips at all. */
    devices: { name: string; color: string }[];
    selectedDevices: string[];
    /** Functions the user may currently pick (already restricted by the device filter). */
    functions: { id: string; name: string; group: string | null }[];
    selectedFunctions: string[];
    /** true when any filter narrows the view: shows the hint. */
    active: boolean;
    onToggleDevice: (name: string) => void;
    onClearDevices: () => void;
    onToggleFunction: (id: string) => void;
    /** Header checkbox of a group: select all members (or deselect all when all are selected). */
    onToggleGroup: (title: string) => void;
    onClearFunctions: () => void;
  }

  let {
    devices,
    selectedDevices,
    functions,
    selectedFunctions,
    active,
    onToggleDevice,
    onClearDevices,
    onToggleFunction,
    onToggleGroup,
    onClearFunctions,
  }: Props = $props();

  // Disclosure state of the function picker only; the selection itself comes in as props.
  let open = $state(false);
  const uid = $props.id();
  const panelId = `${uid}-functions`;

  type Entry =
    | { kind: 'item'; key: string; fn: Props['functions'][number] }
    | { kind: 'group'; key: string; title: string; members: Props['functions'] };

  // Ungrouped functions stay where they are; a group sits at the position of its first member.
  const entries = $derived(
    functions.flatMap((fn, index): Entry[] => {
      if (fn.group === null) return [{ kind: 'item', key: `fn:${fn.id}`, fn }];
      // Only the first member of a group emits the group entry.
      if (functions.findIndex((other) => other.group === fn.group) !== index) return [];
      return [
        {
          kind: 'group',
          key: `group:${fn.group}`,
          title: fn.group,
          members: functions.filter((other) => other.group === fn.group),
        },
      ];
    }),
  );

  /** Sets the DOM-only `indeterminate` flag, which has no attribute equivalent. */
  function indeterminate(value: boolean): Attachment<HTMLInputElement> {
    return (element) => {
      element.indeterminate = value;
    };
  }
</script>

<div class="view-filter">
  {#if devices.length > 0}
    <div class="devices" role="group" aria-label={t('Gerätefilter')} data-testid="wiring-device-filter">
      <button
        type="button"
        class="chip"
        aria-pressed={selectedDevices.length === 0}
        onclick={() => onClearDevices()}
      >
        {t('Alle')}
      </button>
      {#each devices as device (device.name)}
        <button
          type="button"
          class="chip"
          aria-pressed={selectedDevices.includes(device.name)}
          onclick={() => onToggleDevice(device.name)}
        >
          <span class="dot" style:background={device.color} aria-hidden="true"></span>
          {device.name}
        </button>
      {/each}
    </div>
  {/if}

  {#if functions.length > 1 || selectedFunctions.length > 0}
    <button
      type="button"
      class="chip"
      aria-expanded={open}
      aria-controls={panelId}
      aria-label={t('Funktionen')}
      data-tip={t('Funktionen')}
      onclick={() => (open = !open)}
    >
      <SquareFunction size={16} aria-hidden="true" />
      {#if selectedFunctions.length > 0}
        <span class="count">{selectedFunctions.length}</span>
      {/if}
    </button>

    {#if open}
      <div
        id={panelId}
        class="panel"
        role="group"
        aria-label={t('Funktionen')}
        data-testid="wiring-function-filter"
      >
        <button
          type="button"
          class="chip all"
          aria-pressed={selectedFunctions.length === 0}
          onclick={() => onClearFunctions()}
        >
          {t('Alle')}
        </button>

        {#each entries as entry (entry.key)}
          {#if entry.kind === 'item'}
            <label class="row">
              <input
                type="checkbox"
                checked={selectedFunctions.includes(entry.fn.id)}
                onchange={() => onToggleFunction(entry.fn.id)}
              />
              <span>{entry.fn.name}</span>
            </label>
          {:else}
            {@const picked = entry.members.filter((member) => selectedFunctions.includes(member.id)).length}
            <label class="row group-head">
              <input
                type="checkbox"
                checked={picked === entry.members.length}
                {@attach indeterminate(picked > 0 && picked < entry.members.length)}
                onchange={() => onToggleGroup(entry.title)}
              />
              <span>{entry.title} ({entry.members.length})</span>
            </label>
            {#each entry.members as member (member.id)}
              <label class="row member">
                <input
                  type="checkbox"
                  checked={selectedFunctions.includes(member.id)}
                  onchange={() => onToggleFunction(member.id)}
                />
                <span>{member.name}</span>
              </label>
            {/each}
          {/if}
        {/each}
      </div>
    {/if}
  {/if}

  {#if active}
    <p class="note" role="status" data-testid="wiring-filter-note">
      {t('Gefilterte Ansicht – Positionen werden hier nicht gespeichert.')}
    </p>
  {/if}
</div>

<style>
  .view-filter {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem 0.75rem;
    align-items: center;
    min-width: 0;
  }

  .devices {
    display: flex;
    flex-wrap: wrap;
    gap: 0.3rem;
    align-items: center;
    min-width: 0;
    max-width: 100%;
  }

  .chip {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    max-width: 100%;
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .chip[aria-pressed='true'],
  .chip[aria-expanded='true'] {
    border-color: var(--accent);
    color: var(--accent);
  }

  .dot {
    width: 0.55rem;
    height: 0.55rem;
    border-radius: 50%;
    flex: none;
  }

  .chip[data-tip] {
    position: relative;
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
  }

  .chip[data-tip]::after {
    content: attr(data-tip);
    position: absolute;
    top: calc(100% + 6px);
    left: 0;
    z-index: 30;
    padding: 0.25rem 0.5rem;
    background: var(--surface-raised, var(--surface));
    color: var(--text);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    font-size: 0.75rem;
    white-space: nowrap;
    pointer-events: none;
    opacity: 0;
    transition: opacity 0.12s 0.25s;
  }

  .chip[data-tip]:hover::after,
  .chip[data-tip]:focus-visible::after {
    opacity: 1;
  }

  .count {
    font-size: 0.7rem;
    color: var(--accent);
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    padding: 0 0.35rem;
  }

  .panel {
    flex-basis: 100%;
    display: grid;
    gap: 0.25rem;
    justify-items: start;
    max-height: 16rem;
    overflow-y: auto;
    padding: 0.5rem 0.6rem;
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    background: var(--surface-inset);
  }

  .row {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    font-size: 0.9rem;
    min-width: 0;
    max-width: 100%;
  }

  .row span {
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .row.member {
    padding-left: 1.4rem;
  }

  .group-head {
    font-weight: 600;
    margin-top: 0.25rem;
  }

  .note {
    flex-basis: 100%;
    margin: 0;
    font-size: 0.85rem;
    color: var(--warning);
    overflow-wrap: anywhere;
  }
</style>
