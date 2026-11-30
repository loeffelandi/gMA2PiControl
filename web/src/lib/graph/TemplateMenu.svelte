<script lang="ts">
  import LayoutTemplate from '@lucide/svelte/icons/layout-template';

  import type { ControlOption } from '../settings/types';
  import type { GraphEditor } from './editor.svelte';
  import { TEMPLATES, defaultValues, missingTypes, slotError, type Template } from './templates';

  interface Props {
    editor: GraphEditor;
    controls?: readonly ControlOption[];
  }

  let { editor, controls = [] }: Props = $props();

  let menuOpen = $state(false);
  let open = $state<string | null>(null);
  let values = $state<Record<string, string | number>>({});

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
    open = null;
    menuOpen = false;
  }
</script>

<button
  type="button"
  class="chip"
  aria-expanded={menuOpen}
  aria-controls="wiring-templates"
  onclick={() => (menuOpen = !menuOpen)}
>
  <LayoutTemplate size={16} aria-hidden="true" />
  Vorlagen
</button>

{#if menuOpen}
  <div id="wiring-templates" class="panel" role="group" aria-label="Vorlagen" data-testid="wiring-template-menu">
    <ul>
      {#each TEMPLATES as template (template.id)}
        {@const missing = missingTypes(template, editor.catalog)}
        <li>
          <button
            type="button"
            class="entry"
            disabled={editor.readOnly || missing.length > 0}
            aria-expanded={open === template.id}
            data-testid={`template-${template.id}`}
            onclick={() => openTemplate(template)}
          >
            {template.title}
          </button>
          {#if missing.length}
            <p class="muted small">Nicht verfügbar: Knotentyp {missing.join(', ')} fehlt im Dienst.</p>
          {/if}
          {#if open === template.id}
            <form
              class="template-form"
              data-testid={`template-form-${template.id}`}
              onsubmit={(event) => {
                event.preventDefault();
                insert(template);
              }}
            >
              <p class="small">{template.description}</p>
              {#each template.slots as slot (slot.id)}
                <label>
                  <span>{slot.label}</span>
                  <input
                    type={slot.kind === 'integer' ? 'number' : 'text'}
                    list={slot.kind === 'control' ? `controls-${template.id}` : undefined}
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
              <datalist id={`controls-${template.id}`}>
                {#each controls as option (option.id)}
                  <option value={option.id}>{option.label}</option>
                {/each}
              </datalist>
              {#each errorsOf(template) as message (message)}
                <p class="error small" role="alert">{message}</p>
              {/each}
              <button type="submit" disabled={errorsOf(template).length > 0}>Einfügen</button>
            </form>
          {/if}
        </li>
      {/each}
    </ul>
  </div>
{/if}

<style>
  .chip {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
  }

  .chip[aria-expanded='true'] {
    border-color: var(--accent);
    color: var(--accent);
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

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.35rem;
    width: 100%;
    min-width: 0;
  }

  .entry {
    text-align: left;
  }

  .template-form {
    display: grid;
    gap: 0.4rem;
    padding: 0.5rem;
    border: 1px solid var(--border);
    margin-top: 0.25rem;
    min-width: 0;
  }

  .template-form label {
    display: grid;
    gap: 0.15rem;
    min-width: 0;
  }

  .template-form input {
    width: 100%;
    min-width: 0;
  }

  .small {
    font-size: 0.8rem;
    margin: 0;
    overflow-wrap: anywhere;
  }

  .error {
    color: var(--danger);
  }

  .muted {
    overflow-wrap: anywhere;
  }
</style>
