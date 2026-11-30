<script lang="ts">
  import type { Attachment } from 'svelte/attachments';
  import ChevronDown from '@lucide/svelte/icons/chevron-down';
  import ChevronLeft from '@lucide/svelte/icons/chevron-left';
  import LayoutTemplate from '@lucide/svelte/icons/layout-template';

  import type { ControlOption } from '../settings/types';
  import { t, tFill } from '../locale.svelte';
  import type { GraphEditor } from './editor.svelte';
  import { TEMPLATES, defaultValues, missingTypes, slotError, type Template } from './templates';

  interface Props {
    editor: GraphEditor;
    controls?: readonly ControlOption[];
  }

  let { editor, controls = [] }: Props = $props();

  let menuOpen = $state(false);
  let open = $state<string | null>(null);
  let needle = $state('');
  let values = $state<Record<string, string | number>>({});

  const uid = $props.id();
  const menuId = `${uid}-templates`;
  const picked = $derived(TEMPLATES.find((template) => template.id === open) ?? null);
  const query = $derived(needle.trim().toLowerCase());
  const visible = $derived(
    TEMPLATES.filter((template) => {
      if (!query) return true;
      return `${t(template.title)} ${t(template.description)}`.toLowerCase().includes(query);
    }),
  );

  function close(): void {
    menuOpen = false;
    open = null;
    needle = '';
  }

  function toggle(): void {
    if (menuOpen) close();
    else menuOpen = true;
  }

  function openTemplate(template: Template): void {
    if (open === template.id) {
      open = null;
      return;
    }
    open = template.id;
    values = defaultValues(template);
  }

  function errorsOf(template: Template): string[] {
    return template.slots
      .map((slot) => slotError(slot, values[slot.id]))
      .filter((message): message is string => message !== null);
  }

  function insert(template: Template): void {
    if (errorsOf(template).length) return;
    editor.insert(template.build(values));
    close();
  }

  /** Closes the menu on a click outside it and on Escape. */
  const dismissOutside: Attachment<HTMLElement> = (element) => {
    const onPointer = (event: PointerEvent) => {
      if (!menuOpen) return;
      const target = event.target;
      if (target instanceof Node && element.contains(target)) return;
      close();
    };
    const onKey = (event: KeyboardEvent) => {
      if (!menuOpen || event.key !== 'Escape') return;
      event.stopPropagation();
      close();
    };
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  };
</script>

<div class="host" {@attach dismissOutside}>
  <button
    type="button"
    class="chip"
    aria-expanded={menuOpen}
    aria-haspopup="dialog"
    aria-controls={menuId}
    onclick={toggle}
  >
    <LayoutTemplate size={16} aria-hidden="true" />
    {t('Vorlagen')}
    <ChevronDown size={14} class="chevron" aria-hidden="true" />
  </button>

  {#if menuOpen}
    <div id={menuId} class="menu" role="dialog" aria-label={t('Vorlagen')} data-testid="wiring-template-menu">
      {#if picked}
        <button type="button" class="back" onclick={() => (open = null)}>
          <ChevronLeft size={14} aria-hidden="true" />
          {t(picked.title)}
        </button>
        <form
          class="template-form"
          data-testid={`template-form-${picked.id}`}
          onsubmit={(event) => {
            event.preventDefault();
            insert(picked);
          }}
        >
          <p class="small">{t(picked.description)}</p>
          {#each picked.slots as slot (slot.id)}
            <label>
              <span>{t(slot.label)}</span>
              <input
                type={slot.kind === 'integer' ? 'number' : 'text'}
                list={slot.kind === 'control' ? `controls-${picked.id}` : undefined}
                value={values[slot.id] ?? ''}
                autocomplete="off"
                spellcheck="false"
                oninput={(event) => {
                  const raw = event.currentTarget.value;
                  values = {
                    ...values,
                    [slot.id]: slot.kind === 'integer' ? (raw.trim() === '' ? NaN : Number(raw)) : raw,
                  };
                }}
              />
            </label>
          {/each}
          <datalist id={`controls-${picked.id}`}>
            {#each controls as option (option.id)}
              <option value={option.id}>{option.label}</option>
            {/each}
          </datalist>
          {#each errorsOf(picked) as message (message)}
            <p class="error small" role="alert">{message}</p>
          {/each}
          <button type="submit" disabled={errorsOf(picked).length > 0}>{t('Einfügen')}</button>
        </form>
      {:else}
        <input
          class="find"
          type="search"
          placeholder={t('Vorlage suchen')}
          aria-label={t('Vorlage suchen')}
          bind:value={needle}
          autocomplete="off"
        />
        {#if visible.length === 0}
          <p class="muted small">{t('Nichts gefunden')}</p>
        {/if}
        <ul>
          {#each visible as template (template.id)}
            {@const missing = missingTypes(template, editor.catalog)}
            <li>
              <button
                type="button"
                class="item"
                disabled={editor.readOnly || missing.length > 0}
                data-testid={`template-${template.id}`}
                onclick={() => openTemplate(template)}
              >
                {t(template.title)}
              </button>
              {#if missing.length}
                <p class="muted small">{tFill('Nicht verfügbar: Knotentyp {types} fehlt im Dienst.', { types: missing.join(', ') })}</p>
              {/if}
            </li>
          {/each}
        </ul>
      {/if}
    </div>
  {/if}
</div>

<style>
  .host {
    position: relative;
    display: inline-flex;
    align-items: center;
  }

  .chip {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
  }

  .chip[aria-expanded='true'] {
    border-color: var(--accent);
    color: var(--accent);
  }

  .chip :global(.chevron) {
    transition: transform 0.15s ease;
  }

  .chip[aria-expanded='true'] :global(.chevron) {
    transform: rotate(180deg);
  }

  .find {
    width: 100%;
    min-height: 0;
    appearance: none;
    box-sizing: border-box;
    height: calc(16px + 0.7rem + 2px);
    padding: 0 0.65rem;
    line-height: 16px;
    margin-bottom: 0.25rem;
  }

  .menu {
    position: absolute;
    left: 0;
    top: calc(100% + 0.35rem);
    z-index: 30;
    width: min(22rem, calc(100vw - 2rem));
    max-height: min(28rem, 70vh);
    overflow: auto;
    padding: 0.35rem;
    background: var(--surface-raised);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-lg);
    box-shadow: 0 10px 28px rgb(0 0 0 / 0.5);
  }

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.15rem;
  }

  .item {
    display: block;
    width: 100%;
    text-align: left;
    background: transparent;
    border-color: transparent;
    padding: 0.4rem 0.55rem;
  }

  .item:hover:not(:disabled) {
    background: var(--surface);
    border-color: transparent;
    color: var(--text);
  }

  .back {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    width: 100%;
    text-align: left;
    background: transparent;
    border-color: transparent;
    color: var(--text-muted);
    padding: 0.35rem 0.45rem;
  }

  .back:hover:not(:disabled) {
    background: var(--surface);
    border-color: transparent;
    color: var(--text);
  }

  .template-form {
    display: grid;
    gap: 0.4rem;
    margin: 0.15rem 0.2rem 0.35rem;
    padding: 0.55rem;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    min-width: 0;
  }

  .template-form label {
    display: grid;
    gap: 0.15rem;
    min-width: 0;
    font-size: 0.8rem;
  }

  .template-form input {
    width: 100%;
    min-width: 0;
  }

  .small {
    font-size: 0.8rem;
    margin: 0;
    overflow-wrap: anywhere;
    color: var(--text-muted);
  }

  .error {
    color: var(--danger);
  }

  .muted {
    margin: 0;
    padding: 0 0.55rem 0.3rem;
    overflow-wrap: anywhere;
    color: var(--text-muted);
  }
</style>
