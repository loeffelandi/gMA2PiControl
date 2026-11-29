<script lang="ts">
  import { untrack } from 'svelte';

  import type { ConfigStore } from './configStore.svelte';
  import { notify } from './notify.svelte';

  let { store, onDiscard }: { store: ConfigStore; onDiscard?: () => void } = $props();

  let busy = $state(false);

  async function resolve(choice: 'reload' | 'discard'): Promise<void> {
    if (busy) return;
    busy = true;
    try {
      await store.resolveConflict(choice);
      if (choice === 'discard') onDiscard?.();
    } finally {
      busy = false;
    }
  }

  // Keep toast actions bound to this instance (e.g. close an assignment form on discard).
  $effect(() => {
    if (!store.conflict) return;
    untrack(() => {
      notify.warning({
        key: 'stale-config',
        title: 'Konfiguration veraltet',
        text: 'Die Konfiguration wurde inzwischen an anderer Stelle geändert. Nichts wurde überschrieben.',
        testId: 'config-conflict',
        actions: [
          { label: 'Neu laden', run: () => void resolve('reload') },
          { label: 'Verwerfen', run: () => void resolve('discard') },
        ],
      });
    });
  });
</script>
