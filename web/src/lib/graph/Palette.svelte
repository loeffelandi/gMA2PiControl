<script lang="ts">
  import type { ControlOption } from '../settings/types';
  import { SIGNAL_STYLES, leadSignal, paletteOf } from './catalog';
  import type { GraphEditor } from './editor.svelte';
  import { iconForGroup, iconForNode, iconForSignal } from './nodeIcons';
  import {
    TEMPLATES,
    defaultValues,
    missingTypes,
    slotError,
    type Template,
  } from './templates';

  interface Props {
    editor: GraphEditor;
    /** Controls of the visible devices, offered when a template asks for one. */
    controls?: readonly ControlOption[];
  }

  let { editor, controls = [] }: Props = $props();

  let filter = $state('');
  let open = $state<string | null>(null);
  let values = $state<Record<string, string | number>>({});

  const groups = $derived(editor.catalog ? paletteOf(editor.catalog, filter) : []);
  const TemplateIcon = iconForGroup('Vorlagen');
  const SignalIcon = iconForGroup('Signaltypen');
  const needle = $derived(filter.trim().toLowerCase());
  const templates = $derived(
    TEMPLATES.filter(
      (template) => !needle || `${template.title} ${template.description}`.toLowerCase().includes(needle),
    ),
  );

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
  }

  function setValue(id: string, kind: string, raw: string): void {
    values = { ...values, [id]: kind === 'integer' ? (raw.trim() === '' ? NaN : Number(raw)) : raw };
  }
</script>

<section class="palette" aria-label="Palette" data-testid="palette">
  <label class="search">
    <span class="visually-hidden">Knoten und Vorlagen suchen</span>
    <input
      type="search"
      placeholder="Knotentyp oder Vorlage suchen"
      bind:value={filter}
      autocomplete="off"
    />
  </label>

  {#if editor.readOnly}
    <p class="muted">Dieser Graph ist schreibgeschützt.</p>
  {/if}

  {#each groups as group (group.category)}
    {@const GroupIcon = iconForGroup(group.category)}
    <details open={needle !== '' || group.category === groups[0]?.category}>
      <summary><GroupIcon size={14} />{group.category}</summary>
      <ul>
        {#each group.types as type (type.id)}
          {@const Icon = iconForNode(type.id)}
          {@const tone = SIGNAL_STYLES[leadSignal(type)].color}
          <li>
            <button
              type="button"
              class="type"
              disabled={editor.readOnly}
              title={type.help}
              data-testid={`add-${type.id}`}
              onclick={() => editor.addNode(type.id)}
            >
              <span class="ports" aria-hidden="true">
                <Icon size={16} color={tone} />
              </span>
              <span class="name">{type.label}</span>
              <span class="id">{type.id}</span>
            </button>
          </li>
        {/each}
      </ul>
    </details>
  {:else}
    {#if editor.catalog && needle}
      <p class="muted">Kein Knotentyp passt zu „{filter}“.</p>
    {/if}
  {/each}

  {#if templates.length}
    <details open={needle !== ''}>
      <summary><TemplateIcon size={14} />Vorlagen</summary>
      <ul>
        {#each templates as template (template.id)}
          {@const missing = missingTypes(template, editor.catalog)}
          <li>
            <button
              type="button"
              class="type template"
              disabled={editor.readOnly || missing.length > 0}
              aria-expanded={open === template.id}
              data-testid={`template-${template.id}`}
              onclick={() => openTemplate(template)}
            >
              <span class="name">{template.title}</span>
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
                      oninput={(event) => setValue(slot.id, slot.kind, event.currentTarget.value)}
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
    </details>
  {/if}

  <details class="legend">
    <summary><SignalIcon size={14} />Signaltypen</summary>
    <ul>
      {#each Object.entries(SIGNAL_STYLES) as [type, style] (type)}
        {@const Icon = iconForSignal(type as keyof typeof SIGNAL_STYLES)}
        <li>
          <span class="signal" style:color={style.color}><Icon size={13} /></span>
          {style.label}
        </li>
      {/each}
    </ul>
  </details>
</section>

<style>
  .palette {
    display: grid;
    gap: 0.5rem;
    align-content: start;
    font-size: 0.9rem;
    min-width: 0;
    overflow-x: hidden;
    /* Platz für den Fokusrahmen, den overflow sonst abschneidet */
    padding: 0.2rem;
  }

  .search {
    position: sticky;
    top: 0;
    z-index: 1;
    background: var(--bg);
    padding-bottom: 0.15rem;
  }

  .search,
  .search input {
    min-width: 0;
    width: 100%;
  }

  details > summary {
    display: flex;
    align-items: center;
    gap: 0.4rem;
    cursor: pointer;
    letter-spacing: var(--tracking-label);
    text-transform: uppercase;
    font-size: 0.75rem;
    color: var(--text-muted);
    padding: 0.2rem 0;
  }

  ul {
    list-style: none;
    margin: 0.25rem 0 0;
    padding: 0;
    display: grid;
    gap: 0.25rem;
    min-width: 0;
  }

  li {
    min-width: 0;
  }

  .type {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    column-gap: 0.5rem;
    row-gap: 0.05rem;
    align-items: center;
    width: 100%;
    min-width: 0;
    max-width: 100%;
    text-align: left;
    padding: 0.3rem 0.5rem;
    min-height: 2.2rem;
  }

  .type.template {
    grid-template-columns: minmax(0, 1fr);
  }

  .ports {
    display: inline-flex;
    align-items: center;
    gap: 0.35rem;
    grid-column: 1;
    grid-row: 1 / span 2;
    align-self: center;
  }

  .type .name {
    grid-column: 2;
    grid-row: 1;
    min-width: 0;
    overflow-wrap: anywhere;
    line-height: 1.25;
  }

  .type .id {
    grid-column: 2;
    grid-row: 2;
    min-width: 0;
    color: var(--text-muted);
    font-family: var(--font-mono);
    font-size: 0.68rem;
    line-height: 1.2;
    overflow-wrap: anywhere;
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
    overflow-wrap: anywhere;
  }

  .muted {
    overflow-wrap: anywhere;
  }

  .legend li {
    display: flex;
    gap: 0.4rem;
    align-items: center;
    min-width: 0;
  }

  .signal {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.35rem;
    height: 1.35rem;
    border-radius: 50%;
    background: var(--surface-inset);
    border: 1.5px solid currentColor;
    flex: none;
  }

  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }
</style>
