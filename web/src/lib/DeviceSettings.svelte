<script lang="ts">
  import type { DeviceEntry } from './api';
  import BankSelectSettings from './BankSelectSettings.svelte';
  import BankSettings from './BankSettings.svelte';
  import type { ConfigStore } from './configStore.svelte';
  import { groupsOf } from './settings/layout';
  import SettingsPanel from './settings/SettingsPanel.svelte';
  import { useOpenWiring } from './settings/wiringLink';
  import { t, tFill } from './locale.svelte';
  import type { StatusStore } from './status';

  /**
   * Everything that concerns the whole device and not one control: the banks
   * and, for the device that drives the ASL LEDs, the LED output and its MIDI
   * channels.  The mode, fine and nipple LEDs are settings of their nodes in
   * the wiring.
   */
  interface Props {
    store: ConfigStore;
    status?: StatusStore;
    device: DeviceEntry;
  }

  let { store, status, device }: Props = $props();

  const openWiring = useOpenWiring();
  const LED_GROUPS = groupsOf('device');

  const drivesLeds = $derived(device.led?.output === true);
  const outputOff = $derived(
    (store.config as { led?: { enabled?: boolean } } | null)?.led?.enabled === false,
  );
</script>

<section class="device-settings" id="settings-device" data-testid="device-settings">
  <h3>{tFill('Einstellungen: {name}', { name: device.name })}</h3>

  <BankSettings {store} />
  <BankSelectSettings {store} />

  {#if drivesLeds}
    <div class="led" data-testid="device-led-settings">
      <p class="hint">
        {tFill(
          '{name} bekommt die LEDs des Standard-Graphen. Hier stehen der Schalter für die LED-Ausgabe und die MIDI-Kanäle. Note, Farben und Helligkeit der Modus-, Fine- und Nipple-LED stellst du in der Verdrahtung am jeweiligen Knoten ein.',
          { name: device.name },
        )}
        {#if openWiring}
          <button type="button" class="link" onclick={() => openWiring(null)}>{t('Zur Verdrahtung')}</button>
        {/if}
      </p>
      {#if outputOff}
        <p class="hint off" data-testid="led-output-off">
          {t('Die LED-Ausgabe ist ausgeschaltet: Modus-, Fine- und Nipple-LED bleiben dunkel.')}
        </p>
      {/if}
      <SettingsPanel
        {store}
        {status}
        id="devices"
        title={tFill('LED von {name}', { name: device.name })}
        groups={LED_GROUPS}
        profile={device.profile}
        searchable={false}
        standalone={false}
      />
    </div>
  {/if}
</section>

<style>
  .device-settings {
    display: grid;
    gap: 0.75rem;
    margin-top: 0.75rem;
    padding: 0.75rem;
    border: 1px solid var(--border);
    border-radius: var(--radius);
  }

  h3 {
    margin: 0;
  }

  .hint {
    margin: 0 0 0.5rem;
    font-size: 0.85rem;
    color: var(--text-muted);
  }

  .off {
    color: inherit;
  }

  .link {
    padding: 0;
    border: none;
    background: none;
    color: var(--accent);
    text-decoration: underline;
    cursor: pointer;
  }
</style>
