<script lang="ts">
  import type { Attachment } from 'svelte/attachments';
  import Check from '@lucide/svelte/icons/check';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';

  import type { Language } from './locale';
  import { language, setLanguage, t } from './locale.svelte';

  const options: readonly { id: Language; label: string }[] = [
    { id: 'de', label: 'Deutsch' },
    { id: 'en', label: 'English' },
  ];

  let open = $state(false);
  const selected = $derived(language());
  const current = $derived(options.find((option) => option.id === selected) ?? options[0]);
  const menuId = 'language-menu';

  function choose(next: Language): void {
    setLanguage(next);
    open = false;
  }

  const dismiss: Attachment<HTMLElement> = (element) => {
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

<div class="language" {@attach dismiss}>
  <button
    type="button"
    class="trigger"
    aria-label={t('Sprache')}
    aria-haspopup="menu"
    aria-expanded={open}
    aria-controls={menuId}
    data-testid="language-select"
    onclick={() => (open = !open)}
  >
    <span>{current.label}</span>
    <ChevronDown size={14} class="chevron" aria-hidden="true" />
  </button>

  {#if open}
    <div id={menuId} class="menu" role="menu" aria-label={t('Sprache')}>
      {#each options as option (option.id)}
        <button
          type="button"
          role="menuitemradio"
          aria-checked={option.id === selected}
          onclick={() => choose(option.id)}
        >
          <Check size={14} aria-hidden="true" />
          {option.label}
        </button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .language {
    position: relative;
    display: inline-flex;
    align-items: center;
  }

  .trigger {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    height: 2.25rem;
    padding: 0 0.65rem;
    font-size: 0.82rem;
    line-height: 1;
    letter-spacing: 0;
    text-transform: none;
  }

  .trigger[aria-expanded='true'] {
    border-color: var(--accent);
    color: var(--accent);
  }

  .trigger :global(.chevron) {
    transition: transform 0.15s ease;
  }

  .trigger[aria-expanded='true'] :global(.chevron) {
    transform: rotate(180deg);
  }

  .menu {
    position: absolute;
    right: 0;
    top: calc(100% + 0.35rem);
    z-index: 46;
    display: grid;
    gap: 0.15rem;
    min-width: 100%;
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
    padding: 0.4rem 0.55rem;
    font-size: 0.82rem;
    line-height: 1.2;
    letter-spacing: 0;
    text-transform: none;
    text-align: left;
    background: transparent;
    border-color: transparent;
    white-space: nowrap;
  }

  .menu button :global(svg) {
    opacity: 0;
  }

  .menu button[aria-checked='true'] {
    color: var(--accent);
  }

  .menu button[aria-checked='true'] :global(svg) {
    opacity: 1;
  }

  .menu button:hover:not(:disabled) {
    background: var(--surface-inset);
    border-color: transparent;
  }
</style>
