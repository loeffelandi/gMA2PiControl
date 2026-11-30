<script module lang="ts">
  let notifyHost = false;
</script>

<script lang="ts">
  import { onMount } from 'svelte';
  import Copy from '@lucide/svelte/icons/copy';
  import X from '@lucide/svelte/icons/x';

  import { nodeJump, notify, type Notice } from './notify.svelte';
  import { t, tFill } from './locale.svelte';
  import { useOpenWiring } from './settings/wiringLink';

  const openWiring = useOpenWiring();

  // Tests mount Toasts globally and App mounts it too; only one stack may paint.
  let host = $state(false);
  onMount(() => {
    if (notifyHost) return;
    notifyHost = true;
    host = true;
    return () => {
      if (host) notifyHost = false;
    };
  });

  let focusedId = $state<string | null>(null);
  let copiedId = $state<string | null>(null);

  const visible = $derived(notify.overflowOpen ? notify.open : notify.visible);
  const hiddenCount = $derived(notify.hiddenCount);

  function testIdOf(notice: Notice): string {
    if (notice.testId) return notice.testId;
    if (notice.key === 'stale-config') return 'config-conflict';
    return 'toast';
  }

  function jump(notice: Notice): void {
    const target = nodeJump(notice.field);
    if (!target || !openWiring) return;
    openWiring(target.graph, target.node || null);
  }

  async function copy(notice: Notice): Promise<void> {
    const payload = `${t(notice.title)}\n${t(notice.text)}`;
    try {
      await navigator.clipboard.writeText(payload);
    } catch {
      const area = document.createElement('textarea');
      area.value = payload;
      area.setAttribute('readonly', '');
      area.style.position = 'fixed';
      area.style.left = '-9999px';
      document.body.appendChild(area);
      area.select();
      document.execCommand('copy');
      document.body.removeChild(area);
    }
    copiedId = notice.id;
  }

  function onKeydown(event: KeyboardEvent): void {
    if (event.key !== 'Escape') return;
    if (notify.historyOpen) {
      notify.historyOpen = false;
      event.preventDefault();
      return;
    }
    if (focusedId) {
      notify.dismiss(focusedId);
      focusedId = null;
      event.preventDefault();
    }
  }

  function hold(notice: Notice): void {
    notify.pause(notice.id);
  }

  function release(notice: Notice): void {
    notify.resume(notice.id);
  }
</script>

<svelte:window onkeydown={onKeydown} />

{#if host}
<div class="stack" data-testid="toasts" aria-live="polite">
  {#each visible as notice (notice.id)}
    {@const jumpable = nodeJump(notice.field) !== null}
    <article
      class={['toast', notice.level]}
      role={notice.level === 'error' || notice.level === 'warning' ? 'alert' : 'status'}
      data-testid={testIdOf(notice)}
      data-toast-id={notice.id}
      onfocusin={() => {
        focusedId = notice.id;
        hold(notice);
      }}
      onfocusout={(event) => {
        const next = event.relatedTarget;
        if (next instanceof Node && event.currentTarget.contains(next)) return;
        if (focusedId === notice.id) focusedId = null;
        release(notice);
      }}
      onmouseenter={() => hold(notice)}
      onmouseleave={() => release(notice)}
    >
      <header class="head">
        <strong class="title">{t(notice.title)}</strong>
        {#if notice.count > 1}
          <span class="count" aria-label={tFill('{count} mal', { count: notice.count })}>×{notice.count}</span>
        {/if}
        <button
          type="button"
          class="icon close"
          aria-label={t('Schließen')}
          onclick={() => notify.dismiss(notice.id)}
        >
          <X size={16} aria-hidden="true" />
        </button>
      </header>
      <p class="text">{t(notice.text)}</p>
      <div class="actions">
        <button type="button" class="ghost" onclick={() => void copy(notice)}>
          <Copy size={14} aria-hidden="true" />
          {copiedId === notice.id ? t('Kopiert') : t('Kopieren')}
        </button>
        {#if jumpable}
          <button type="button" class="ghost" onclick={() => jump(notice)}>{t('Zum Knoten springen')}</button>
        {/if}
        {#each notice.actions as action (action.label)}
          <button
            type="button"
            class="ghost"
            onclick={() => {
              action.run();
            }}
          >
            {t(action.label)}
          </button>
        {/each}
      </div>
    </article>
  {/each}

  {#if hiddenCount > 0}
    <button
      type="button"
      class="more"
      data-testid="toast-overflow"
      aria-expanded={notify.overflowOpen}
      onclick={() => (notify.overflowOpen = !notify.overflowOpen)}
    >
      {notify.overflowOpen ? 'Weniger' : `+${hiddenCount} weitere`}
    </button>
  {/if}
</div>
{/if}

<style>
  .stack {
    position: fixed;
    right: 1rem;
    bottom: 1rem;
    z-index: 40;
    display: grid;
    gap: 0.5rem;
    width: min(24rem, calc(100vw - 2rem));
    pointer-events: none;
  }

  .stack > :global(*) {
    pointer-events: auto;
  }

  .toast {
    display: grid;
    gap: 0.4rem;
    padding: 0.7rem 0.8rem 0.65rem;
    background: var(--surface-raised);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-lg);
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.45);
    color: var(--text);
  }

  .toast.error {
    background: var(--danger-bg);
    border-color: var(--danger);
  }

  .toast.warning {
    background: var(--warning-bg);
    border-color: var(--warning);
  }

  .toast.success {
    background: var(--success-bg);
    border-color: var(--success);
  }

  .head {
    display: flex;
    align-items: center;
    gap: 0.4rem;
  }

  .title {
    flex: 1 1 auto;
    font-size: 0.9rem;
    min-width: 0;
  }

  .count {
    font-family: var(--font-mono);
    font-size: 0.75rem;
    color: var(--text-muted);
  }

  .icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 1.75rem;
    height: 1.75rem;
    padding: 0;
    margin-left: auto;
    background: transparent;
    border: none;
    color: inherit;
  }

  .text {
    margin: 0;
    font-size: 0.85rem;
    overflow-wrap: anywhere;
    user-select: text;
    -webkit-user-select: text;
    color: var(--text);
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
  }

  .ghost {
    display: inline-flex;
    align-items: center;
    gap: 0.3rem;
    padding: 0.15rem 0.5rem;
    font-size: 0.8rem;
  }

  .more {
    justify-self: end;
    font-size: 0.8rem;
  }

  @media (prefers-reduced-motion: reduce) {
    .toast,
    .more {
      transition: none;
    }
  }
</style>
