<script lang="ts">
  import Bell from '@lucide/svelte/icons/bell';

  import { t, tFill } from './locale.svelte';
  import { notify, type NotifyLevel } from './notify.svelte';

  const badge = $derived(notify.badge);
  const items = $derived(notify.history);

  const labels: Record<NotifyLevel, string> = {
    error: 'Fehler',
    warning: 'Warnung',
    success: 'Erfolg',
    info: 'Hinweis',
  };

  function formatTime(stamp: number): string {
    try {
      return new Date(stamp).toLocaleTimeString('de-DE', {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      });
    } catch {
      return '';
    }
  }
</script>

<div class="host">
  <button
    type="button"
    class="bell"
    data-testid="notify-bell"
    aria-label={badge > 0 ? tFill('Meldungen, {count} offen', { count: badge }) : t('Meldungen')}
    aria-expanded={notify.historyOpen}
    aria-controls="notify-history"
    onclick={() => notify.toggleHistory()}
  >
    <Bell size={16} aria-hidden="true" />
    {#if badge > 0}
      <span class="badge" data-testid="notify-badge">{badge > 99 ? '99+' : badge}</span>
    {/if}
  </button>

  {#if notify.historyOpen}
    <div
      id="notify-history"
      class="panel"
      role="dialog"
      aria-label={t('Meldungen')}
      data-testid="notify-history"
    >
      <header>
        <h2>{t('Meldungen')}</h2>
        <button type="button" onclick={() => notify.clearHistory()} disabled={items.length === 0}>
          {t('Alle löschen')}
        </button>
      </header>
      {#if items.length === 0}
        <p class="empty">{t('Keine Meldungen.')}</p>
      {:else}
        <ul>
          {#each items as notice (notice.id)}
            <li class={['row', notice.level, { closed: !notice.open }]}>
              <time datetime={new Date(notice.createdAt).toISOString()}>{formatTime(notice.createdAt)}</time>
              <span class="level">{t(labels[notice.level])}</span>
              <span class="body">
                <strong>{t(notice.title)}</strong>
                {t(notice.text)}
              </span>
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

  .bell {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 2.25rem;
    height: 2.25rem;
    padding: 0;
  }

  .badge {
    position: absolute;
    top: -0.2rem;
    right: -0.2rem;
    min-width: 1.1rem;
    height: 1.1rem;
    padding: 0 0.25rem;
    border-radius: 999px;
    background: var(--danger);
    color: var(--on-accent);
    font-size: 0.65rem;
    font-family: var(--font-mono);
    line-height: 1.1rem;
    text-align: center;
  }

  .panel {
    position: absolute;
    right: 0;
    top: calc(100% + 0.4rem);
    z-index: 45;
    width: min(26rem, calc(100vw - 2rem));
    max-height: min(24rem, 70vh);
    overflow: auto;
    background: var(--surface-raised);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius-lg);
    box-shadow: 0 10px 28px rgb(0 0 0 / 0.5);
    padding: 0.7rem 0.8rem;
    display: grid;
    gap: 0.5rem;
  }

  header {
    display: flex;
    align-items: center;
    gap: 0.5rem;
  }

  h2 {
    margin: 0;
    flex: 1 1 auto;
    font-size: 0.85rem;
    letter-spacing: var(--tracking-label);
    text-transform: uppercase;
    color: var(--text-muted);
  }

  ul {
    list-style: none;
    margin: 0;
    padding: 0;
    display: grid;
    gap: 0.45rem;
  }

  .row {
    display: grid;
    grid-template-columns: auto auto 1fr;
    gap: 0.4rem 0.55rem;
    font-size: 0.8rem;
    padding: 0.35rem 0.4rem;
    border-left: 3px solid var(--border-strong);
  }

  .row.error {
    border-color: var(--danger);
  }

  .row.warning {
    border-color: var(--warning);
  }

  .row.success {
    border-color: var(--success);
  }

  .row.closed {
    opacity: 0.7;
  }

  time,
  .level {
    color: var(--text-muted);
    font-family: var(--font-mono);
    font-size: 0.72rem;
  }

  .body {
    grid-column: 1 / -1;
    overflow-wrap: anywhere;
    user-select: text;
    -webkit-user-select: text;
  }

  .empty {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.85rem;
  }

  @media (prefers-reduced-motion: reduce) {
    .panel {
      transition: none;
    }
  }
</style>
