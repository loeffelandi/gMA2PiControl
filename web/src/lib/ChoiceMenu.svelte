<script lang="ts" generics="T extends string">
  import type { Attachment } from 'svelte/attachments';
  import Check from '@lucide/svelte/icons/check';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';

  interface Option {
    value: T;
    label: string;
  }

  interface Props {
    id: string;
    /** Id of the visible field label. It names the closed control together with the value. */
    labelledby: string;
    value: T;
    options: readonly Option[];
  }

  let { id, labelledby, value = $bindable(), options }: Props = $props();

  let open = $state(false);
  const current = $derived(options.find((option) => option.value === value) ?? options[0]);
  const menuId = $derived(`${id}-menu`);
  const valueId = $derived(`${id}-value`);

  function choose(next: T): void {
    value = next;
    open = false;
  }

  const dismiss: Attachment<HTMLDivElement> = (element) => {
    const onPointer = (event: PointerEvent) => {
      if (!open) return;
      const target = event.target;
      if (target instanceof Node && element.contains(target)) return;
      open = false;
    };
    const onKey = (event: KeyboardEvent) => {
      if (!open || event.key !== 'Escape') return;
      event.stopPropagation();
      open = false;
      element.querySelector('button')?.focus();
    };
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  };
</script>

<div class="choice" {@attach dismiss}>
  <button
    type="button"
    {id}
    class="trigger"
    aria-haspopup="listbox"
    aria-expanded={open}
    aria-controls={menuId}
    aria-labelledby="{labelledby} {valueId}"
    onclick={() => (open = !open)}
  >
    <span id={valueId}>{current.label}</span>
    <ChevronDown size={16} class="chevron" aria-hidden="true" />
  </button>

  {#if open}
    <div id={menuId} class="menu" role="listbox" aria-labelledby={labelledby}>
      {#each options as option (option.value)}
        <button
          type="button"
          role="option"
          aria-selected={option.value === value}
          onclick={() => choose(option.value)}
        >
          <Check size={14} aria-hidden="true" />
          {option.label}
        </button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .choice {
    position: relative;
    min-width: 0;
    width: 100%;
  }

  /* The menu hangs into the next form row. The open field has to paint above it. */
  .choice:has(.trigger[aria-expanded='true']) {
    z-index: 40;
  }

  .trigger {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    width: 100%;
    min-height: 2.6rem;
    padding: 0.6rem 0.75rem;
    text-align: left;
    letter-spacing: 0;
    text-transform: none;
    line-height: 1.2;
    background: var(--surface-inset);
    color: inherit;
  }

  .trigger:hover:not(:disabled),
  .trigger[aria-expanded='true'] {
    border-color: var(--accent);
    color: inherit;
    transform: none;
  }

  .trigger :global(.chevron) {
    flex: none;
    margin-left: auto;
    transition: transform 0.15s ease;
  }

  .trigger[aria-expanded='true'] :global(.chevron) {
    transform: rotate(180deg);
  }

  .menu {
    position: absolute;
    left: 0;
    right: 0;
    top: calc(100% + 0.35rem);
    z-index: 30;
    display: grid;
    gap: 0.15rem;
    padding: 0.3rem;
    background: var(--surface-raised);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-lg);
    box-shadow: 0 10px 28px rgb(0 0 0 / 0.5);
  }

  .menu button {
    display: flex;
    align-items: center;
    gap: 0.45rem;
    width: 100%;
    height: auto;
    min-height: 2.25rem;
    padding: 0.4rem 0.55rem;
    font-size: inherit;
    line-height: 1.2;
    letter-spacing: 0;
    text-transform: none;
    text-align: left;
    background: transparent;
    border-color: transparent;
  }

  .menu button :global(svg) {
    flex: none;
    opacity: 0;
  }

  .menu button[aria-selected='true'] {
    color: var(--accent);
  }

  .menu button[aria-selected='true'] :global(svg) {
    opacity: 1;
  }

  .menu button:hover:not(:disabled) {
    background: var(--surface-inset);
    border-color: transparent;
    color: inherit;
    transform: none;
  }

  .menu button[aria-selected='true']:hover:not(:disabled) {
    color: var(--accent);
  }
</style>
