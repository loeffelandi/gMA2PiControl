<script lang="ts">
  import type { ConfigStore } from './configStore.svelte';
  import SettingsPanel from './settings/SettingsPanel.svelte';
  import { toggleKeys } from './settings/toggleKeys';
  import type { StatusStore } from './status';

  interface Props {
    store: ConfigStore;
    status?: StatusStore;
    /** Draft id; one id per place the section appears. */
    id: string;
    title?: string;
    /** Catalog groups to show; all mapping groups when omitted. */
    groups?: readonly string[];
    /** Mapping tab only: the LED values live in the device tab. */
    onOpenLed?: () => void;
    standalone?: boolean;
  }

  let {
    store,
    status,
    id,
    title = 'Screen-Modus & Encoder',
    groups,
    onOpenLed,
    standalone = true,
  }: Props = $props();

  const keys = $derived(toggleKeys(store.config));
</script>

<SettingsPanel {store} {id} {title} scope="mapping" {groups} {status} {standalone}>
  {#snippet intro()}
    <p class="toggles" data-testid="toggle-keys">
      Toggle-Tasten:
      {#if keys.length > 0}
        {#each keys as control, index (control)}{index > 0 ? ', ' : ''}<code>{control}</code>{/each}
      {:else}
        keine
      {/if}
      <span class="muted">
        – eine Taste wird Toggle-Taste, indem ihr im Zuweisungsdialog die Aktion „Screen-Modus“
        gegeben wird.
      </span>
    </p>
    {#if onOpenLed}
      <p class="led-link" data-testid="led-link">
        Die LED-Einstellungen für Modus, Fine und Nipple gibt es nur im Geräte-Tab:
        <a
          href="#settings-devices"
          onclick={(event) => {
            event.preventDefault();
            onOpenLed();
          }}>Zum LED-Abschnitt</a
        >
      </p>
    {/if}
  {/snippet}
</SettingsPanel>

<style>
  p {
    margin: 0;
    font-size: 0.85rem;
  }

  code {
    font-family: var(--font-mono);
  }
</style>
