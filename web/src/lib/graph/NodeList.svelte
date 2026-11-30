<script lang="ts">
  import { t, tFill } from '../locale.svelte';
  import type { GraphEditor } from './editor.svelte';
  import { parseRef } from './model';

  interface Props {
    editor: GraphEditor;
  }

  let { editor }: Props = $props();

  const nodes = $derived(
    Object.entries(editor.model?.nodes ?? {}).filter(([id]) => editor.passesFilter(id)),
  );
  const wires = $derived(
    Object.entries(editor.model?.wires ?? {}).filter(([target, source]) => {
      const to = target.slice(0, target.indexOf('.'));
      const from = source.slice(0, source.indexOf('.'));
      return editor.passesFilter(to) && editor.passesFilter(from);
    }),
  );

  function label(type: string): string {
    return editor.types.get(type)?.label ?? type;
  }

  function missingOf(id: string): string[] {
    return editor.missing.filter((item) => item.node === id).map((item) => item.port);
  }
</script>

<div class="list" data-testid="wiring-list">
  <section aria-labelledby="node-list-title">
    <h3 id="node-list-title">{tFill('Knoten ({count})', { count: nodes.length })}</h3>
    <ul>
      {#each nodes as [id, node] (id)}
        {@const missing = missingOf(id)}
        <li>
          <button
            type="button"
            aria-pressed={editor.selection.includes(id)}
            data-testid={`list-node-${id}`}
            onclick={() => editor.select([id])}
          >
            <span class="name">{label(node.type)}</span>
            <code>{id}</code>
            {#if missing.length}
              <span class="warn">{tFill('Pflichteingang fehlt: {ports}', { ports: missing.join(', ') })}</span>
            {/if}
            {#if editor.loopNodes.has(id)}<span class="warn">{t('Teil einer Schleife')}</span>{/if}
          </button>
        </li>
      {:else}
        <li class="muted">{t('Noch keine Knoten.')}</li>
      {/each}
    </ul>
  </section>

  <section aria-labelledby="wire-list-title">
    <h3 id="wire-list-title">{tFill('Leitungen ({count})', { count: wires.length })}</h3>
    <ul>
      {#each wires as [target, source] (target)}
        <li class="wire">
          <button
            type="button"
            aria-pressed={editor.selectedWire === target}
            onclick={() => editor.selectWire(target)}
          >
            <code>{source}</code> → <code>{target}</code>
          </button>
          {#if !editor.readOnly}
            <button
              type="button"
              aria-label={tFill('Leitung {source} nach {target} löschen', { source, target })}
              onclick={() => {
                const ref = parseRef(target);
                if (ref) editor.disconnect(ref);
              }}>{t('Löschen')}</button
            >
          {/if}
        </li>
      {:else}
        <li class="muted">{t('Noch keine Leitungen. Verbinde Eingänge im Inspektor.')}</li>
      {/each}
    </ul>
  </section>
</div>

<style>
  .list {
    display: grid;
    gap: 1rem;
    align-content: start;
    min-width: 0;
  }

  h3 {
    margin: 0 0 0.4rem;
    font-size: 0.75rem;
    letter-spacing: var(--tracking-label);
    text-transform: uppercase;
    color: var(--text-muted);
  }

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.3rem;
  }

  li > button {
    width: 100%;
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    align-items: baseline;
    text-align: left;
    min-height: 2.4rem;
  }

  li > button[aria-pressed='true'] {
    border-color: var(--accent);
  }

  .wire {
    display: flex;
    gap: 0.3rem;
  }

  .wire > button:first-child {
    flex: 1;
  }

  .name {
    font-weight: 600;
  }

  code {
    font-family: var(--font-mono);
    font-size: 0.8rem;
    overflow-wrap: anywhere;
    min-width: 0;
  }

  .warn {
    color: var(--warning);
    font-size: 0.8rem;
  }
</style>
