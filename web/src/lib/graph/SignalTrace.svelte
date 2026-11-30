<script lang="ts">
  import { t } from '../locale.svelte';
  import { portText } from './catalog';
  import type { GraphEditor } from './editor.svelte';
  import type { GraphLive } from './live.svelte';
  import { nodeDetail } from './nodeDetail';
  import { toLine, type TraceLabels } from './signalTrace';

  interface Props {
    live: GraphLive;
    editor: GraphEditor;
  }

  let { live, editor }: Props = $props();

  let open = $state(false);
  let seenId = $state(0);

  const unseen = $derived(open ? 0 : live.log.filter((entry) => entry.id > seenId).length);

  function labelsOf(): TraceLabels {
    return {
      typeLabel: (id) => editor.typeOf(id)?.label ?? editor.model?.nodes[id]?.type ?? id,
      detail: (id) => nodeDetail(editor, id).text,
      portLabel: (id, port) => {
        const found = editor.portsOf(id).find((item) => item.name === port);
        return found ? portText(found) : port;
      },
      portType: (id, port) => editor.portsOf(id).find((item) => item.name === port)?.type,
      kind: (id) => editor.typeOf(id)?.kind,
    };
  }

  const lines = $derived(live.log.map((entry) => toLine(entry, editor.model?.wires ?? {}, labelsOf())));

  function toggle(): void {
    open = !open;
    if (open) seenId = live.log[0]?.id ?? 0;
  }

  function show(id: string): void {
    if (!(id in (editor.model?.nodes ?? {}))) return;
    editor.select([id]);
    editor.centerOn(id);
  }
</script>

<section class="trace" data-testid="signal-trace">
  <header class="bar">
    <button
      type="button"
      class="toggle"
      aria-expanded={open}
      aria-controls="signal-trace-list"
      onclick={toggle}
    >
      {t('Ablauf')}
      {#if unseen > 0}
        <span class="count" data-testid="signal-trace-unseen">{unseen}</span>
      {:else}
        <span class="muted">{live.log.length}</span>
      {/if}
    </button>
    {#if live.paused}<span class="badge" data-testid="trace-paused">{t('angehalten')}</span>{/if}
    <button
      type="button"
      class="icon"
      aria-pressed={live.paused}
      onclick={() => (live.paused ? live.resume() : live.pause())}
    >
      {live.paused ? t('Fortsetzen') : t('Anhalten')}
    </button>
    <button type="button" class="icon" disabled={live.log.length === 0} onclick={() => live.clearLog()}>
      {t('Leeren')}
    </button>
  </header>

  {#if open}
    <ol id="signal-trace-list" class="list" data-testid="signal-trace-list">
      {#each lines as line (line.id)}
        <li data-testid={`trace-row-${line.id}`}>
          <button type="button" class="row" onclick={() => show(line.node)}>
            <time datetime={new Date(line.ts * 1000).toISOString()}>{line.time}</time>
            <span class="text">{line.text}</span>
          </button>
          {#each line.follows as follow, index (`${line.id}-${follow.node}-${index}`)}
            <button
              type="button"
              class="follow"
              data-testid={`trace-follow-${follow.node}`}
              onclick={() => show(follow.node)}
            >
              → {follow.text}
            </button>
          {/each}
        </li>
      {:else}
        <li class="empty muted">{t('Noch keine Ereignisse. Tasten am Gerät lösen Einträge aus.')}</li>
      {/each}
    </ol>
  {/if}
</section>

<style>
  .trace {
    display: grid;
    gap: 0.35rem;
    min-width: 0;
    border: 1px solid var(--border);
    border-radius: var(--radius);
    background: var(--surface);
    padding: 0.35rem 0.5rem;
  }

  .bar {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    align-items: center;
  }

  .toggle {
    display: inline-flex;
    gap: 0.4rem;
    align-items: center;
    font-weight: 600;
    background: transparent;
    border: 0;
    color: inherit;
    padding: 0.15rem 0.2rem;
    cursor: pointer;
  }

  .toggle::before {
    content: '▸';
    font-size: 0.7rem;
    color: var(--text-muted);
  }

  .toggle[aria-expanded='true']::before {
    content: '▾';
  }

  .count {
    min-width: 1.2rem;
    text-align: center;
    font-size: 0.7rem;
    font-weight: 600;
    color: var(--on-accent);
    background: var(--accent);
    border-radius: 999px;
    padding: 0 0.35rem;
  }

  .badge {
    font-size: 0.7rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--warning);
    border: 1px solid var(--warning);
    border-radius: var(--radius);
    padding: 0 0.35rem;
  }

  .icon {
    display: inline-flex;
    align-items: center;
  }

  .list {
    list-style: none;
    margin: 0;
    padding: 0;
    max-height: 11rem;
    overflow: auto;
    font-family: var(--font-mono);
    font-size: 0.78rem;
  }

  .list li {
    display: grid;
    gap: 0.1rem;
    padding: 0.2rem 0;
    border-top: 1px solid var(--border);
  }

  .row,
  .follow {
    display: flex;
    flex-wrap: wrap;
    gap: 0.45rem;
    align-items: baseline;
    width: 100%;
    text-align: left;
    background: transparent;
    border: 0;
    color: inherit;
    padding: 0.1rem 0.15rem;
    cursor: pointer;
    border-radius: var(--radius);
  }

  .row:hover,
  .follow:hover {
    background: var(--surface-raised);
  }

  time {
    color: var(--text-muted);
    font-variant-numeric: tabular-nums;
  }

  .follow {
    color: var(--text-muted);
    padding-left: 4.6rem;
  }

  .empty {
    border: 0;
    padding: 0.35rem 0.15rem;
  }

  .muted {
    color: var(--text-muted);
    font-weight: 400;
  }
</style>
