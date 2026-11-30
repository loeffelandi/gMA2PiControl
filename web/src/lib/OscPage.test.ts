import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import type { ApiClient } from './api';
import OscPage from './OscPage.svelte';

function fakeApi() {
  return {
    config: vi.fn(async () => ({
      ma2: { host: '10.0.0.5' },
      osc: {
        enabled: false,
        bind: '0.0.0.0',
        port: 8000,
        allow_commands: false,
        msc: { host: null, port: 6004 },
        routes: [],
      },
    })),
    updateConfig: vi.fn(async () => ({ generation: 1 })),
  } as unknown as ApiClient;
}

describe('OscPage', () => {
  it('limits the MSC port to the grandMA2 range', async () => {
    render(OscPage, { props: { api: fakeApi() } });

    const port = (await waitFor(() => screen.getByLabelText('MSC-Port'))) as HTMLInputElement;
    expect(port.min).toBe('6000');
    expect(port.max).toBe('6100');
    expect(port.value).toBe('6004');
    expect(screen.queryByLabelText('MSC-Befehl')).toBeNull();
  });

  it('saves QLab as a protocol and keeps command rows separate', async () => {
    const api = fakeApi();
    render(OscPage, { props: { api } });
    await waitFor(() => screen.getByRole('button', { name: 'Speichern' }));

    expect(screen.queryByRole('checkbox', { name: /QLab/ })).toBeNull();
    expect(document.querySelector('select')).toBeNull();
    await fireEvent.click(screen.getByLabelText('MSC-Art'));
    await fireEvent.click(screen.getByRole('option', { name: 'Exec.Page aus der Nachricht' }));
    expect(screen.getByText(/5\.1 ist Executor\.Seite/)).toBeTruthy();
    const msc = screen.getByRole('checkbox', { name: 'MSC aktiv' });
    await fireEvent.click(msc);
    expect(screen.queryByLabelText('Executor')).toBeNull();
    expect(screen.queryByLabelText('Seite')).toBeNull();
    await fireEvent.click(screen.getByRole('button', { name: 'Befehl hinzufügen' }));
    expect(screen.getByText('OSC-Adresse')).toBeTruthy();
    expect(screen.getByText('Konsolenbefehl')).toBeTruthy();
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));

    await waitFor(() => expect(api.updateConfig).toHaveBeenCalled());
    const payload = vi.mocked(api.updateConfig).mock.calls[0][0] as {
      osc: {
        msc: { protocols: string[]; mode: string; enabled: boolean };
        routes: { via: string; match: string }[];
      };
    };
    expect(payload.osc.msc.enabled).toBe(true);
    expect(payload.osc.msc.protocols).toEqual(['qlab']);
    expect(payload.osc.msc.mode).toBe('exec_page');
    expect(payload.osc.msc).not.toHaveProperty('exec');
    expect(payload.osc.msc).not.toHaveProperty('page');
    expect(payload.osc.routes).toEqual([{ match: '/cmd', via: 'command', text: '$1' }]);
  });
});
