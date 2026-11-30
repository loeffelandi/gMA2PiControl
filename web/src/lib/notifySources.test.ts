import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import { ApiError, type ApiClient } from './api';
import { ConfigStore } from './configStore.svelte';
import Ma2Page from './Ma2Page.svelte';
import { notify } from './notify.svelte';
import WiringPage from './WiringPage.svelte';
import { baseConfig, fakeDaemon, fakeStatus, midicraft } from './testing';

describe('converted error sources', () => {
  it('shows a rejected config save as a toast with a jump action', async () => {
    const daemon = fakeDaemon(baseConfig(), [midicraft]);
    vi.mocked(daemon.api.updateConfig).mockRejectedValueOnce(
      new ApiError(
        422,
        'validation_error',
        'Note 65 an midicraft-enc ist schon von mapping.playbacks.mc_row1_1 belegt',
        'graphs.enc_rot.nodes.led65.note',
      ),
    );
    const store = new ConfigStore(daemon.api);
    await store.load();
    await expect(store.save({ graphs: { enc_rot: { enabled: true } } })).rejects.toMatchObject({
      field: 'graphs.enc_rot.nodes.led65.note',
    });
    const toast = await screen.findByRole('alert');
    expect(toast.textContent).toContain('Speichern fehlgeschlagen');
    expect(toast.textContent).toContain('Note 65 an midicraft-enc');
    expect(screen.getByRole('button', { name: 'Zum Knoten springen' })).toBeTruthy();
  });

  it('shows a live-read failure as a toast while the live line stays compact', async () => {
    const status = fakeStatus();
    const live = {
      title: 'Verdrahtung',
      nodes: { key: { type: 'input.control', control: 'mc_click_1', x: 0, y: 0 } },
      wires: {},
    };
    const daemon = fakeDaemon({ ...baseConfig(), graphs: { w: live }, graph: { active: 'w' } }, [midicraft]);
    (daemon.api.graphState as unknown as { mockRejectedValue(e: unknown): void }).mockRejectedValue(
      new Error('offline'),
    );
    const configStore = new ConfigStore(daemon.api, status.status);
    render(WiringPage, {
      props: {
        api: daemon.api,
        configStore,
        status: status.status,
        selected: 'w',
        onSelect: () => undefined,
      },
    });
    await waitFor(() => expect(screen.getByTestId('live-state').textContent).toContain('veraltet'));
    expect(screen.getByTestId('live-state').textContent).not.toContain('offline');
    await waitFor(() => expect(notify.open.some((notice) => notice.text === 'offline')).toBe(true));
    expect(screen.getByText('offline')).toBeTruthy();
  });

  it('shows a refused MA2 save as a toast', async () => {
    const api = {
      config: vi.fn(async () => ({
        ma2: { host: '10.0.0.5', port: 80, path: '/?ma=1', username: 'svt', password_set: true },
      })),
      testConnection: vi.fn(),
      updateConfig: vi.fn().mockRejectedValue(
        new ApiError(422, 'validation_error', 'ma2.port: muss zwischen 1 und 65535 liegen'),
      ),
    };
    render(Ma2Page, { props: { api: api as unknown as ApiClient } });
    await waitFor(() => expect((screen.getByLabelText('Host') as HTMLInputElement).value).toBe('10.0.0.5'));
    await fireEvent.click(screen.getByText('Speichern'));
    await waitFor(() => expect(screen.getByRole('alert').textContent).toContain('ma2.port'));
  });
});
