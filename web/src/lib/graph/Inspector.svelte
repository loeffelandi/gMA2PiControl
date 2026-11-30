<script lang="ts">
  import type { Snippet } from 'svelte';

  import type { ConfigStore } from '../configStore.svelte';
  import LearnState from '../LearnState.svelte';
  import Field from '../settings/Field.svelte';
  import type { ControlOption } from '../settings/types';
  import { signalLabel, editableParams, paramValue, portText } from './catalog';
  import { t, tFill } from '../locale.svelte';
  import { wireReason } from './check';
  import type { GraphEditor } from './editor.svelte';
  import type { GraphLive } from './live.svelte';
  import { parseRef, refOf, type GraphModel } from './model';

  interface Props {
    editor: GraphEditor;
    /** Needed for learning controls; absent in the read-only view. */
    store?: ConfigStore | null;
    /** The graph as stored, to mark what the draft changed. */
    stored?: GraphModel | null;
    controls?: readonly ControlOption[];
    live?: GraphLive | null;
    /**
     * Content a view adds to the inspector: for the selected node (its id), or
     * for no selection (`null`).
     */
    extra?: Snippet<[string | null]>;
    /** The view shows this node's parameters itself (editable), so the read-only copy goes. */
    ownsParams?: (node: string) => boolean;
  }

  let {
    editor,
    store = null,
    stored = null,
    controls = [],
    live = null,
    extra,
    ownsParams,
  }: Props = $props();

  const id = $derived(editor.focused);
  const node = $derived(id ? (editor.model?.nodes[id] ?? null) : null);
  const type = $derived(id ? editor.typeOf(id) : undefined);
  const ports = $derived(id ? editor.portsOf(id) : []);
  const inputs = $derived(ports.filter((port) => port.direction === 'in'));
  const outputs = $derived(ports.filter((port) => port.direction === 'out'));
  const specs = $derived(type && !(id && ownsParams?.(id)) ? editableParams(type) : []);
  const error = $derived(editor.error);
  const learning = $derived(store?.learn?.status === 'active');

  const wire = $derived(editor.selectedWire ? parseRef(editor.selectedWire) : null);
  const wireSource = $derived(
    editor.selectedWire ? (editor.model?.wires[editor.selectedWire] ?? null) : null,
  );

  /** Where an output goes. */
  function targetsOf(node: string, port: string): string[] {
    const source = refOf(node, port);
    return Object.entries(editor.model?.wires ?? {})
      .filter(([, from]) => from === source)
      .map(([target]) => target);
  }

  function errorFor(param: string): string | null {
    return error?.kind === 'param' && error.node === id && error.param === param
      ? error.message
      : null;
  }

  function wireError(port: string): string | null {
    return error?.kind === 'wire' && error.node === id && error.port === port ? error.message : null;
  }

  function chooseSource(port: string, value: string): void {
    if (!id) return;
    const target = { node: id, port };
    if (value === '') {
      editor.disconnect(target);
      return;
    }
    const source = parseRef(value);
    if (source) editor.connect(source, target, { replace: true });
  }

  function assignDetected(control: string): void {
    if (!id) return;
    editor.setParam(id, 'control', control);
    store?.clearDetectedControl();
  }

  const stateText = $derived.by(() => {
    if (!id || live?.stale !== false) return null;
    const state = live.states[id];
    return state && Object.keys(state).length ? JSON.stringify(state) : null;
  });

  const problems = $derived([
    ...editor.invalidParams.map((item) => ({
      key: `p-${item.node}-${item.param}`,
      node: item.node,
      text: `${item.node}: ${item.label} ${item.message}`,
    })),
    ...editor.missing.map((item) => ({
      key: `m-${item.node}-${item.port}`,
      node: item.node,
      text: tFill('{node}: Pflichteingang {port} ist nicht verdrahtet', {
        node: item.node,
        port: item.port,
      }),
    })),
    ...editor.loops.map((members) => ({
      key: `l-${members.join('-')}`,
      node: members[0],
      text: tFill('Schleife ohne Zustandsknoten: {nodes}', { nodes: members.join(', ') }),
    })),
    ...editor.broken.map((target) => ({
      key: `b-${target}`,
      node: parseRef(target)?.node ?? '',
      text: tFill('Leitung zu {target} passt nicht mehr', { target }),
    })),
  ]);
</script>

<section class="inspector" aria-label={t('Inspektor')} data-testid="inspector">
  {#if wire && wireSource}
    <h2>{t('Leitung')}</h2>
    <p>
      <code>{wireSource}</code> → <code>{editor.selectedWire}</code>
    </p>
    {#if !editor.readOnly}
      <button type="button" onclick={() => editor.removeSelection()}>{t('Leitung löschen')}</button>
    {/if}
  {:else if id && node}
    <h2>{type?.label ?? node.type} <code>{id}</code></h2>
    {#if type?.help}<p class="muted">{type.help}</p>{/if}
    {#if !type}
      <p class="error" role="alert">{tFill('Der Dienst kennt den Knotentyp „{type}“ nicht.', { type: node.type })}</p>
    {/if}
    {#if error?.kind === 'node' && error.node === id}
      <p class="error" role="alert">{error.message}</p>
    {/if}
    {#if stateText}<p class="muted" data-testid="node-state">{t('Zustand:')} <code>{stateText}</code></p>{/if}
    {@render extra?.(id)}

    {#if specs.length}
      <div class="params">
        {#each specs as spec (spec.path)}
          <Field
            {spec}
            path={`graphs.${editor.graphId}.nodes.${id}.${spec.path}`}
            value={paramValue(type!, node.params, spec.path)}
            stored={stored?.nodes[id]?.params[spec.path] ?? undefined}
            error={errorFor(spec.path)}
            disabled={editor.readOnly}
            {controls}
            siblings={node.params}
            devices={store?.devices}
            onchange={(value) => editor.setParam(id, spec.path, value)}
            onreset={() => editor.setParam(id, spec.path, undefined)}
          />
        {/each}
      </div>
    {/if}

    {#if store && !editor.readOnly && node.type === 'input.control'}
      <div class="learn">
        <button type="button" disabled={learning} onclick={() => void store.startLearn('key')}>
          {t('Taste lernen')}
        </button>
        <button type="button" disabled={learning} onclick={() => void store.startLearn('encoder')}>
          {t('Encoder lernen')}
        </button>
        <LearnState {store} onAssign={assignDetected} />
      </div>
    {/if}

    {#if inputs.length}
      <h3>{t('Eingänge')}</h3>
      <ul class="ports">
        {#each inputs as port (port.name)}
          {@const key = refOf(id, port.name)}
          {@const current = editor.model?.wires[key] ?? ''}
          {@const choices = editor.choicesFor({ node: id, port: port.name })}
          {@const message = wireError(port.name)}
          <li>
            <label>
              <span class="port-name">
                <strong>{portText(port)}</strong>
                <span class="muted">
                  {signalLabel(port.type)}{port.required ? ` · ${t('Pflicht')}` : ` · ${t('optional')}`}
                </span>
              </span>
              {#if port.help}<span class="muted port-help">{port.help}</span>{/if}
              <select
                disabled={editor.readOnly}
                aria-invalid={message !== null || (port.required && current === '')}
                onchange={(event) => chooseSource(port.name, event.currentTarget.value)}
              >
                <option value="" selected={current === ''}>{t('nicht verbunden')}</option>
                {#if current !== '' && !choices.some((choice) => refOf(choice.source.node, choice.source.port) === current)}
                  <option value={current} selected>{tFill('{ref} (passt nicht)', { ref: current })}</option>
                {/if}
                {#each choices as choice (refOf(choice.source.node, choice.source.port))}
                  {@const value = refOf(choice.source.node, choice.source.port)}
                  <option
                    {value}
                    selected={value === current}
                    disabled={choice.blocked !== null}
                    title={choice.blocked ? wireReason(choice.blocked) : undefined}
                  >
                    {choice.label}{choice.blocked ? ` ${t('(Schleife)')}` : ''}
                  </option>
                {/each}
              </select>
            </label>
            {#if message}<p class="error" role="alert">{message}</p>{/if}
          </li>
        {/each}
      </ul>
    {/if}

    {#if outputs.length}
      <h3>{t('Ausgänge')}</h3>
      <ul class="ports">
        {#each outputs as port (port.name)}
          {@const targets = targetsOf(id, port.name)}
          <li>
            <span class="port-name">
              <strong>{portText(port)}</strong>
              <span class="muted">{signalLabel(port.type)}</span>
            </span>
            {#if port.help}<span class="muted port-help">{port.help}</span>{/if}
            {#if targets.length}
              <ul class="targets">
                {#each targets as target (target)}
                  <li>
                    → <code>{target}</code>
                    {#if !editor.readOnly}
                      <button
                        type="button"
                        class="link"
                        aria-label={tFill('Leitung zu {target} trennen', { target })}
                        onclick={() => {
                          const ref = parseRef(target);
                          if (ref) editor.disconnect(ref);
                        }}>{t('Trennen')}</button
                      >
                    {/if}
                  </li>
                {/each}
              </ul>
            {:else}
              <span class="muted">{t('keine Leitung')}</span>
            {/if}
          </li>
        {/each}
      </ul>
    {/if}

    {#if !editor.readOnly}
      <div class="node-actions">
        <button type="button" onclick={() => editor.duplicateSelection()}>{t('Duplizieren')}</button>
        <button type="button" class="danger" onclick={() => editor.removeSelection()}>
          {t('Knoten löschen')}
        </button>
      </div>
    {/if}
  {:else if editor.selection.length > 1}
    <h2>{tFill('{count} Knoten ausgewählt', { count: editor.selection.length })}</h2>
    {#if !editor.readOnly}
      <div class="node-actions">
        <button type="button" onclick={() => editor.copy()}>{t('Kopieren')}</button>
        <button type="button" onclick={() => editor.duplicateSelection()}>{t('Duplizieren')}</button>
        <button type="button" class="danger" onclick={() => editor.removeSelection()}>
          {t('Auswahl löschen')}
        </button>
      </div>
    {/if}
  {:else}
    <h2>{t('Graph')}</h2>
    <p class="muted">
      {tFill('{nodes} Knoten, {wires} Leitungen.', {
        nodes: Object.keys(editor.model?.nodes ?? {}).length,
        wires: Object.keys(editor.model?.wires ?? {}).length,
      })}
      {editor.readOnly ? '' : t('Wähle einen Knoten, um seine Parameter und Eingänge zu bearbeiten.')}
    </p>
    {@render extra?.(null)}
    {#if problems.length}
      <h3>{t('Offene Punkte')}</h3>
      <ul class="problems" data-testid="problems">
        {#each problems as problem (problem.key)}
          <li>
            <button type="button" class="link" onclick={() => editor.select([problem.node])}>
              {problem.text}
            </button>
          </li>
        {/each}
      </ul>
    {:else if editor.placed.length}
      <p class="ok" data-testid="no-problems">{t('Keine offenen Punkte.')}</p>
    {/if}
    {#if error?.kind === 'graph'}
      <p class="error" role="alert">{error.message}</p>
    {/if}
  {/if}
</section>

<style>
  .inspector {
    display: grid;
    gap: 0.6rem;
    align-content: start;
    min-width: 0;
    font-size: 0.9rem;
    overflow-x: hidden;
    overflow-wrap: anywhere;
    /* Platz für den Fokusrahmen der Eingabefelder */
    padding: 0.2rem;
  }

  h2,
  h3 {
    margin: 0;
  }

  h2 {
    font-size: 1.05rem;
    display: flex;
    gap: 0.5rem;
    align-items: baseline;
    flex-wrap: wrap;
  }

  h3 {
    font-size: 0.75rem;
    letter-spacing: var(--tracking-label);
    text-transform: uppercase;
    color: var(--text-muted);
    margin-top: 0.4rem;
  }

  code {
    font-family: var(--font-mono);
    font-size: 0.8rem;
    overflow-wrap: anywhere;
  }

  p {
    margin: 0;
    min-width: 0;
    overflow-wrap: anywhere;
  }

  .params {
    display: grid;
    gap: 0.6rem;
  }

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.5rem;
  }

  .ports label {
    display: grid;
    gap: 0.2rem;
  }

  .port-name {
    display: flex;
    gap: 0.5rem;
    align-items: baseline;
    flex-wrap: wrap;
  }

  .port-help {
    font-size: 0.82rem;
  }

  select {
    width: 100%;
    min-height: 2.2rem;
  }

  .targets {
    margin-left: 0.75rem;
    gap: 0.15rem;
  }

  .link {
    background: transparent;
    border: none;
    padding: 0.1rem 0;
    text-align: left;
    text-decoration: underline;
    color: var(--accent);
    max-width: 100%;
    overflow-wrap: anywhere;
  }

  .learn,
  .node-actions {
    display: flex;
    gap: 0.5rem;
    flex-wrap: wrap;
  }

  .error {
    color: var(--danger);
  }

  .ok {
    color: var(--success);
  }

  .danger {
    border-color: var(--danger);
    color: var(--danger);
  }
</style>
