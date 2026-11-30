import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import type { ApiClient } from './api';
import { english } from './messages';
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
    expect(screen.getByRole('button', { name: 'Hilfe zu MSC-Art' }).dataset.tip).toMatch(
      /5\.1 ist Executor\.Seite/,
    );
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

  it('saves an output target and a free address, and warns when the ports match', async () => {
    const api = fakeApi();
    render(OscPage, { props: { api } });
    await waitFor(() => screen.getByRole('button', { name: 'Speichern' }));

    expect(screen.getByRole('checkbox', { name: 'Eingang aktiv' })).toBeTruthy();
    expect(screen.getByRole('checkbox', { name: 'Ausgang aktiv' })).toBeTruthy();
    expect(screen.getByText('OSC wird in MSC gewandelt')).toBeTruthy();
    expect(screen.getByText('MSC wird in OSC gewandelt')).toBeTruthy();
    expect(screen.getByRole('button', { name: 'Hilfe zu Dialekt' }).dataset.tip).toMatch(
      /Fader gehen zusätzlich/,
    );
    expect(screen.getByRole('button', { name: 'Hilfe zu Art' }).dataset.tip).toMatch(
      /ausschließlich Go/,
    );
    expect(screen.queryByLabelText('Seite')).toBeNull();

    await fireEvent.click(screen.getByRole('button', { name: 'Ziel hinzufügen' }));
    await fireEvent.input(screen.getByLabelText('Ziel-Host'), {
      target: { value: '255.255.255.255' },
    });
    await fireEvent.input(screen.getByLabelText('Ziel-Port'), { target: { value: '53000' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Adresse hinzufügen' }));
    await fireEvent.input(screen.getByLabelText('Executor'), { target: { value: '11.2' } });
    await fireEvent.input(screen.getByLabelText('OSC-Adresse'), { target: { value: '/panic' } });
    await fireEvent.input(screen.getByLabelText('Lauschport'), { target: { value: '6004' } });
    expect(screen.getByRole('status').textContent).toMatch(/Lauschport und MSC-Port/);

    await fireEvent.click(screen.getByLabelText('Art'));
    await fireEvent.click(screen.getByRole('option', { name: 'Nur Adressen' }));
    expect(screen.queryByRole('button', { name: 'Hilfe zu Dialekt' })).toBeNull();
    expect(screen.getByText('Executor Go')).toBeTruthy();

    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(api.updateConfig).toHaveBeenCalled());
    const payload = vi.mocked(api.updateConfig).mock.calls[0][0] as {
      osc: {
        out: {
          port: number;
          targets: { host: string; port: number }[];
          messages: { executor: string; address: string }[];
          mode: string;
        };
      };
    };
    expect(payload.osc.out.port).toBe(6004);
    expect(payload.osc.out.targets).toEqual([{ host: '255.255.255.255', port: 53000 }]);
    expect(payload.osc.out.messages).toEqual([{ executor: '11.2', address: '/panic' }]);
    expect(payload.osc.out.mode).toBe('addresses');
    expect(payload.osc.out).not.toHaveProperty('free_page');

    for (const key of [
      'Ausgang aktiv',
      'Lauschport',
      'Dialekt',
      'OSC wird in MSC gewandelt',
      'MSC wird in OSC gewandelt',
      'Ziel hinzufügen',
      'Speichert Eingang und Ausgang.',
      'Nur Adressen',
      'Nur Adressen schickt ausschließlich Go auf einem Executor mit Zeile. Alles andere von der Konsole wird verworfen.',
      'Alle',
      'Device',
      'Group',
      'All wird angenommen. Eine fremde Device-ID wird verworfen.',
    ]) {
      expect(english[key as keyof typeof english]).toBeTruthy();
    }
  });

  it('saves the MSC address for the console and for the Pi', async () => {
    const api = fakeApi();
    render(OscPage, { props: { api } });
    await waitFor(() => screen.getByRole('button', { name: 'Speichern' }));

    expect(screen.getByRole('button', { name: 'Hilfe zu Device' }).dataset.tip).toMatch(
      /All wird angenommen/,
    );
    expect(screen.getByRole('button', { name: 'Hilfe zu Device' }).dataset.tip).toMatch(
      /fremde Device-ID wird verworfen/,
    );

    await fireEvent.click(screen.getByLabelText('Senden an'));
    await fireEvent.click(screen.getByRole('option', { name: 'Device' }));
    await fireEvent.input(document.getElementById('osc-msc-device')!, { target: { value: '5' } });
    await fireEvent.input(document.getElementById('osc-msc-group')!, { target: { value: '2' } });
    await fireEvent.input(document.getElementById('osc-out-device')!, { target: { value: '2' } });
    await fireEvent.input(document.getElementById('osc-out-group')!, { target: { value: '3' } });

    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(api.updateConfig).toHaveBeenCalled());
    const payload = vi.mocked(api.updateConfig).mock.calls[0][0] as {
      osc: {
        msc: { send: string; device: number; group: number };
        out: { device: number; group: number };
      };
    };
    expect(payload.osc.msc).toMatchObject({ send: 'device', device: 5, group: 2 });
    expect(payload.osc.out).toMatchObject({ device: 2, group: 3 });
  });
});
