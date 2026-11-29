<script lang="ts">
  import type { ConfigStore } from './configStore.svelte';
  import SettingsPanel from './settings/SettingsPanel.svelte';
  import WiringLink from './settings/WiringLink.svelte';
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
    searchable?: boolean;
    standalone?: boolean;
  }

  let {
    store,
    status,
    id,
    title = 'Screen-Modus & Encoder',
    groups,
    onOpenLed,
    searchable = true,
    standalone = true,
  }: Props = $props();

  const keys = $derived(toggleKeys(store.config));
  const standardOff = $derived(
    (store.config as { graph?: { standard_scenarios?: string } } | null)?.graph?.standard_scenarios === 'off',
  );
  const showsScreenMode = $derived(groups === undefined || groups.includes('mapping.screen_mode'));
</script>

<SettingsPanel {store} {id} {title} scope="mapping" {groups} {status} {searchable} {standalone}>
  {#snippet intro()}
    {#if showsScreenMode && standardOff}
      <p class="replaced" data-testid="replaced-by-graph">
        Durch Graph ersetzt: Die Standard-Szenarien sind ausgeschaltet. Toggle-Tasten und der momentane
        Modifier wirken nur noch, wenn ein Graph sie verdrahtet.
        <WiringLink config={store.config} />
      </p>
    {/if}
    {#if showsScreenMode}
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
    {/if}
    {#if onOpenLed}
      <p class="led-link" data-testid="led-link">
        Screen-Modus, Fine- und Nipple-LED stehen im Geräte-Tab:
        <a
          href="#settings-devices"
          onclick={(event) => {
            event.preventDefault();
            onOpenLed();
          }}>Zum Geräte-Tab</a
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
