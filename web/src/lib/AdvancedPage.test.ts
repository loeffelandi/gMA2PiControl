import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import { ApiError, type ApiClient } from './api';
import AdvancedPage from './AdvancedPage.svelte';

function fakeApi(power: Record<string, unknown> | undefined = undefined) {
  return {
    config: vi.fn(async () => ({
      rate_limit: { messages_per_second: 25, burst: 10 },
      logging: { level: 'INFO' },
      web: { pin_enabled: true, pin_set: true },
      ...(power ? { power } : {}),
    })),
    updateConfig: vi.fn(async () => ({ generation: 1 })),
    shutdown: vi.fn(async () => ({ state: 'shutting_down' })),
  } as unknown as ApiClient;
}

describe('AdvancedPage', () => {
  it('saves rate and logging settings', async () => {
    const api = fakeApi();
    render(AdvancedPage, { props: { api } });

    await waitFor(() => {
      expect((screen.getByLabelText('Frames pro Sekunde') as HTMLInputElement).value).toBe(
        '25',
      );
    });
    await fireEvent.input(screen.getByLabelText('Frames pro Sekunde'), {
      target: { value: '40' },
    });
    await fireEvent.click(screen.getByText('Einstellungen speichern'));

    await waitFor(() => {
      expect(api.updateConfig).toHaveBeenCalledWith({
        rate_limit: { messages_per_second: 40, burst: 10 },
        logging: { level: 'INFO' },
        web: { pin_enabled: true },
      });
    });
  });

  it('shows PIN and rate/logging settings', async () => {
    const api = fakeApi();
    render(AdvancedPage, { props: { api } });

    await waitFor(() => {
      expect(screen.getByText('PIN-Sperre')).toBeTruthy();
    });
    expect(screen.getByText('Rate & Logging')).toBeTruthy();
    expect(screen.queryByText('Konfigurations-Backups')).toBeNull();
  });

  it('exposes rate bounds 5..40, CRITICAL log level and notifies onAuthChange', async () => {
    const api = fakeApi();
    const onAuthChange = vi.fn();
    render(AdvancedPage, { props: { api, onAuthChange } });

    await waitFor(() => {
      expect(screen.getByLabelText('Frames pro Sekunde')).toBeTruthy();
    });

    const rateInput = screen.getByLabelText('Frames pro Sekunde') as HTMLInputElement;
    expect(rateInput.min).toBe('5');
    expect(rateInput.max).toBe('40');

    const levelSelect = screen.getByLabelText('Log-Level') as HTMLSelectElement;
    await fireEvent.change(levelSelect, { target: { value: 'CRITICAL' } });
    await fireEvent.click(screen.getByText('Einstellungen speichern'));

    await waitFor(() => {
      expect(api.updateConfig).toHaveBeenCalledWith(
        expect.objectContaining({ logging: { level: 'CRITICAL' } }),
      );
    });
    expect(onAuthChange).toHaveBeenCalledOnce();
  });

  it('asks twice before shutting the Pi down', async () => {
    const api = fakeApi();
    render(AdvancedPage, { props: { api } });

    await fireEvent.click(await screen.findByText('Pi herunterfahren'));
    expect(api.shutdown).not.toHaveBeenCalled();
    expect(screen.getByText(/Pi wirklich herunterfahren\?/)).toBeTruthy();

    // Backing out keeps the daemon untouched.
    await fireEvent.click(screen.getByText('Abbrechen'));
    expect(screen.getByText('Pi herunterfahren')).toBeTruthy();

    await fireEvent.click(screen.getByText('Pi herunterfahren'));
    await fireEvent.click(screen.getByText('Ja, herunterfahren'));
    await waitFor(() => {
      expect(screen.getByText(/Der Pi fährt herunter/)).toBeTruthy();
    });
    expect(api.shutdown).toHaveBeenCalledOnce();
    expect(screen.queryByText('Pi herunterfahren')).toBeNull();
  });

  it('shows the daemon error when the shutdown is refused', async () => {
    const api = fakeApi();
    (api.shutdown as ReturnType<typeof vi.fn>).mockRejectedValueOnce(
      new ApiError(403, 'power_disabled', 'Herunterfahren ist in [power] abgeschaltet'),
    );
    render(AdvancedPage, { props: { api } });

    await fireEvent.click(await screen.findByText('Pi herunterfahren'));
    await fireEvent.click(screen.getByText('Ja, herunterfahren'));
    await waitFor(() => {
      expect(screen.getByRole('alert').textContent).toContain('abgeschaltet');
    });
  });

  it('describes the Cherry chord from the configuration', async () => {
    const api = fakeApi({
      enabled: true,
      combo: true,
      hold_controls: ['ma', 'off'],
      confirm_control: 'please_big',
      confirm_presses: 2,
    });
    render(AdvancedPage, { props: { api } });

    await waitFor(() => {
      expect(
        screen.getByText(/MA \+ Off gedrückt halten und dabei 2× Please drücken/),
      ).toBeTruthy();
    });
  });

  it('disables the button when [power] is switched off', async () => {
    const api = fakeApi({ enabled: false, combo: false });
    render(AdvancedPage, { props: { api } });

    await waitFor(() => {
      expect(screen.getByText('Herunterfahren ist in [power] abgeschaltet.')).toBeTruthy();
    });
    expect((screen.getByText('Pi herunterfahren') as HTMLButtonElement).disabled).toBe(true);
  });
});

describe('AdvancedPage general settings', () => {
  it('offers the global catalog fields once, folded, and without the PIN switch', async () => {
    const { loadedStore } = await import('./testing');
    const { store, daemon } = await loadedStore();
    render(AdvancedPage, { props: { api: daemon.api, configStore: store } });

    const section = await screen.findByTestId('section-web');
    expect(screen.getAllByTestId('section-web')).toHaveLength(1);
    expect((screen.getByTestId('advanced-web') as HTMLDetailsElement).open).toBe(false);
    expect(section.querySelector('#field-web-pin_enabled')).toBeNull();
    expect(section.querySelector('#field-web-port')).not.toBeNull();
    expect(screen.queryByTestId('section-mcp')).toBeNull();
    expect(screen.queryByTestId('field-mcp.write')).toBeNull();
    expect(screen.queryByTestId('field-mcp.allow_commands')).toBeNull();
    // The PIN form of the page stays the only place for the PIN switch.
    expect(screen.getAllByLabelText('PIN aktiv')).toHaveLength(1);
  });

  it('saves the port and asks for a restart', async () => {
    const { loadedStore } = await import('./testing');
    const { store, daemon } = await loadedStore();
    render(AdvancedPage, { props: { api: daemon.api, configStore: store } });
    await screen.findByTestId('section-web');
    await fireEvent.click(screen.getByLabelText('Alle Details zeigen'));
    await fireEvent.input(document.getElementById('field-web-port') as HTMLInputElement, {
      target: { value: '8081' },
    });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ web: { port: 8081 } }]));
    expect((await screen.findByTestId('restart-general')).textContent).toContain('web.port');
  });

  it('has no section without a shared store', async () => {
    render(AdvancedPage, { props: { api: fakeApi() } });
    await waitFor(() => expect(screen.getByLabelText('Frames pro Sekunde')).toBeTruthy());
    expect(screen.queryByTestId('settings-general')).toBeNull();
  });
});
