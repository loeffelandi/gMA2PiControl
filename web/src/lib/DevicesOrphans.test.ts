import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

import DevicesPage from './DevicesPage.svelte';
import { baseConfig, loadedStore } from './testing';

function config(mapping: Record<string, any> = {}): Record<string, any> {
  return baseConfig(mapping);
}

async function open(initial: Record<string, any> = config()) {
  const loaded = await loadedStore(initial);
  render(DevicesPage, { props: { api: loaded.daemon.api, configStore: loaded.store } });
  await screen.findByRole('button', { name: 'Einstellungen' });
  return loaded;
}

const entry = () => screen.queryByTestId('orphans-entry');

describe('"Ohne Gerät" in the device list', () => {
  it('has no entry while every assignment belongs to a connected device', async () => {
    await open(config({ keys: { mc_click_1: { hardkey: 'GO' } } }));
    expect(entry()).toBeNull();
    expect(screen.queryByTestId('orphan-entries')).toBeNull();
  });

  it('shows the entry with the number of orphaned entries', async () => {
    await open(
      config({
        keys: { ghost_key: { hardkey: 'GO' } },
        playbacks: { ghost_fader: { page: 1, executor: 3, kind: 'fader' } },
      }),
    );
    expect(entry()?.textContent).toContain('Ohne Gerät');
    expect(entry()?.textContent).toContain('2 Einträge');
  });

  it('says "1 Eintrag" for a single one', async () => {
    await open(config({ keys: { ghost_key: { hardkey: 'GO' } } }));
    expect(entry()?.textContent).toContain('1 Eintrag');
    expect(entry()?.textContent).not.toContain('1 Einträge');
  });

  it('opens the list of orphaned entries instead of the device, and a device brings the surface back', async () => {
    await open(config({ keys: { ghost_key: { hardkey: 'GO' } } }));
    expect(screen.getByLabelText('Bank')).toBeTruthy();

    await fireEvent.click(entry() as HTMLElement);
    const list = screen.getByTestId('orphan-entries');
    expect(within(list).getByText('ghost_key')).toBeTruthy();
    expect(screen.queryByLabelText('Bank')).toBeNull();
    expect(entry()?.classList.contains('active')).toBe(true);

    await fireEvent.click(screen.getByText('midicraft'));
    expect(screen.queryByTestId('orphan-entries')).toBeNull();
    expect(screen.getByLabelText('Bank')).toBeTruthy();
  });

  it('removes an entry from the configuration, and the entry of the list goes with the last one', async () => {
    const { daemon } = await open(config({ keys: { ghost_key: { hardkey: 'GO' } } }));
    await fireEvent.click(entry() as HTMLElement);
    await fireEvent.click(screen.getByRole('button', { name: 'Entfernen ghost_key' }));

    await waitFor(() => expect(daemon.patches().length).toBe(1));
    expect(daemon.patches()[0].mapping.keys).toEqual({ ghost_key: null });
    expect(daemon.config().mapping.keys.ghost_key).toBeUndefined();
    await waitFor(() => expect(entry()).toBeNull());
    // The device is shown again: there is nothing left to list.
    expect(screen.queryByTestId('orphan-entries')).toBeNull();
    expect(screen.getByLabelText('Bank')).toBeTruthy();
  });

  it('keeps the others when one is removed', async () => {
    const { daemon } = await open(
      config({ keys: { ghost_key: { hardkey: 'GO' }, other_ghost: { hardkey: 'GOTO' } } }),
    );
    await fireEvent.click(entry() as HTMLElement);
    await fireEvent.click(screen.getByRole('button', { name: 'Entfernen ghost_key' }));
    await waitFor(() => expect(daemon.patches().length).toBe(1));
    await waitFor(() => expect(entry()?.textContent).toContain('1 Eintrag'));
    expect(within(screen.getByTestId('orphan-entries')).getByText('other_ghost')).toBeTruthy();
  });
});

describe('screen-encoder slots without an encoder', () => {
  it('count as entries without a device', async () => {
    await open(config({ screen_encoders: { '3': 7 } }));
    expect(entry()?.textContent).toContain('1 Eintrag');
    await fireEvent.click(entry() as HTMLElement);
    const row = document.querySelector('[data-orphan="screen_encoders.3"]') as HTMLElement;
    expect(row.textContent).toContain('Encoder-Slot 3');
    expect(row.textContent).toContain('Screen-Encoder 7');
  });

  it('do not count while an encoder drives the slot', async () => {
    await open(config({ encoders: [{ id: 1, slot: 2 }], screen_encoders: { '2': 6 } }));
    expect(entry()).toBeNull();
  });

  it('do not count while an encoder of a bank layer drives the slot', async () => {
    await open(
      config({
        screen_encoders: { '2': 6 },
        device_banks: { midicraft: { bank_size: 5, '2': { encoders: [{ id: 1, slot: 2 }] } } },
      }),
    );
    expect(entry()).toBeNull();
  });

  it('are removed with a null patch of the slot', async () => {
    const { daemon } = await open(config({ screen_encoders: { '3': 7, '4': 8 } }));
    await fireEvent.click(entry() as HTMLElement);
    await fireEvent.click(screen.getByRole('button', { name: 'Entfernen Encoder-Slot 3' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ mapping: { screen_encoders: { '3': null } } }]));
    expect(daemon.config().mapping.screen_encoders).toEqual({ '4': 8 });
    await waitFor(() => expect(entry()?.textContent).toContain('1 Eintrag'));
  });

  it('come together with orphaned assignments in one count', async () => {
    await open(config({ keys: { ghost_key: { hardkey: 'GO' } }, screen_encoders: { '1': 5 } }));
    expect(entry()?.textContent).toContain('2 Einträge');
  });
});
