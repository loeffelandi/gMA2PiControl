<script lang="ts">
  import { t } from '../locale.svelte';
  import type { Attachment } from 'svelte/attachments';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import SquareFunction from '@lucide/svelte/icons/square-function';

  import type { ControlOption } from '../settings/types';
  import type { GraphEditor } from './editor.svelte';
  import TemplateMenu from './TemplateMenu.svelte';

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
    /** When set, a Vorlagen button sits behind the function button. */
    editor?: GraphEditor;
    controls?: readonly ControlOption[];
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
    editor,
    controls = [],
  }: Props = $props();

  // Disclosure state of the function picker only; the selection itself comes in as props.
  let open = $state(false);
  let needle = $state('');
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

  /** The unwired collector keeps a German product name; everything else is already localized. */
  function shownName(name: string): string {
    const prefix = 'Nicht verdrahtet';
    if (name === prefix || name.startsWith(`${prefix} #`)) return name.replace(prefix, t(prefix));
    return name;
  }

  const query = $derived(needle.trim().toLowerCase());
  const shown = $derived(
    entries.flatMap((entry): Entry[] => {
      if (!query) return [entry];
      if (entry.kind === 'item') return shownName(entry.fn.name).toLowerCase().includes(query) ? [entry] : [];
      if (entry.title.toLowerCase().includes(query)) return [entry];
      const members = entry.members.filter((member) => member.name.toLowerCase().includes(query));
      return members.length ? [{ ...entry, members }] : [];
    }),
  );

  function closeFunctions(): void {
    open = false;
    needle = '';
  }

  /** Closes the menu on a click outside it and on Escape. */
  const dismissFunctions: Attachment<HTMLElement> = (element) => {
    const onPointer = (event: PointerEvent) => {
      if (!open) return;
      const target = event.target;
      if (target instanceof Node && element.contains(target)) return;
      closeFunctions();
    };
    const onKey = (event: KeyboardEvent) => {
      if (!open || event.key !== 'Escape') return;
      event.stopPropagation();
      closeFunctions();
    };
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  };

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
    {#if devices.length > 0}
      <span class="sep" aria-hidden="true">|</span>
    {/if}
    <div class="host" {@attach dismissFunctions}>
      <button
        type="button"
        class="chip"
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-controls={panelId}
        aria-label={t('Funktionen')}
        onclick={() => (open ? closeFunctions() : (open = true))}
      >
        <SquareFunction size={16} aria-hidden="true" />
        {t('Funktionen')}
        {#if selectedFunctions.length > 0}
          <span class="count">{selectedFunctions.length}</span>
        {/if}
        <ChevronDown size={14} class="chevron" aria-hidden="true" />
      </button>

      {#if open}
        <div id={panelId} class="menu" role="dialog" aria-label={t('Funktionen')} data-testid="wiring-function-filter">
          <input
            class="find"
            type="search"
            placeholder={t('Funktion suchen')}
            aria-label={t('Funktion suchen')}
            bind:value={needle}
            autocomplete="off"
          />
          <button
            type="button"
            class="chip all"
            aria-pressed={selectedFunctions.length === 0}
            onclick={() => onClearFunctions()}
          >
            {t('Alle')}
          </button>

          {#if shown.length === 0}
            <p class="empty">{t('Nichts gefunden')}</p>
          {/if}

          {#each shown as entry (entry.key)}
            {#if entry.kind === 'item'}
              <label class="row">
                <input
                  type="checkbox"
                  checked={selectedFunctions.includes(entry.fn.id)}
                  onchange={() => onToggleFunction(entry.fn.id)}
                />
                <span>{shownName(entry.fn.name)}</span>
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
    </div>
  {/if}

  {#if editor}
    {#if devices.length > 0 || functions.length > 1 || selectedFunctions.length > 0}
      <span class="sep" aria-hidden="true">|</span>
    {/if}
    <TemplateMenu {editor} {controls} />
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

  .host {
    position: relative;
    display: inline-flex;
    align-items: center;
  }

  .chip :global(.chevron) {
    transition: transform 0.15s ease;
  }

  .chip[aria-expanded='true'] :global(.chevron) {
    transform: rotate(180deg);
  }

  .sep {
    color: var(--text-muted);
    line-height: 1;
  }

  .count {
    font-size: 0.7rem;
    color: var(--accent);
    border: 1px solid var(--accent);
    border-radius: var(--radius);
    padding: 0 0.35rem;
  }

  .menu {
    position: absolute;
    left: 0;
    top: calc(100% + 0.35rem);
    z-index: 30;
    display: grid;
    gap: 0.15rem;
    justify-items: start;
    width: min(22rem, calc(100vw - 2rem));
    max-height: min(22rem, 60vh);
    overflow: auto;
    padding: 0.45rem;
    background: var(--surface-raised);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-lg);
    box-shadow: 0 10px 28px rgb(0 0 0 / 0.5);
  }

  .find {
    width: 100%;
    min-height: 0;
    appearance: none;
    box-sizing: border-box;
    height: calc(16px + 0.7rem + 2px);
    padding: 0 0.65rem;
    line-height: 16px;
    margin-bottom: 0.2rem;
  }

  .empty {
    margin: 0;
    padding: 0.2rem 0.15rem;
    color: var(--text-muted);
    font-size: 0.85rem;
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
