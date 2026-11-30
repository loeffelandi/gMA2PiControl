import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import { ApiError, type ApiClient } from './api';
import AdvancedPage from './AdvancedPage.svelte';

function fakeApi(
  power: Record<string, unknown> | undefined = undefined,
  extras: Record<string, unknown> = {},
) {
  return {
    config: vi.fn(async () => ({
      rate_limit: { messages_per_second: 25, burst: 10 },
      logging: { level: 'INFO' },
      web: { pin_enabled: true, pin_set: true },
      mcp: { write: false, allow_commands: false, token_set: false },
      ...(power ? { power } : {}),
      ...extras,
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
    await fireEvent.change(screen.getByLabelText('Frames pro Sekunde'), {
      target: { value: '40' },
    });

    await waitFor(() => {
      expect(api.updateConfig).toHaveBeenCalledWith({
        rate_limit: { messages_per_second: 40, burst: 10 },
      });
    });
    expect(screen.queryByRole('button', { name: 'Einstellungen speichern' })).toBeNull();
    expect(screen.queryByRole('button', { name: 'PIN speichern' })).toBeNull();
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

  it('exposes rate bounds 5..40 and saves the log level on change', async () => {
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

    await waitFor(() => {
      expect(api.updateConfig).toHaveBeenCalledWith({ logging: { level: 'CRITICAL' } });
    });
    expect(onAuthChange).not.toHaveBeenCalled();
  });

  it('saves a new PIN from its own card and refreshes auth', async () => {
    const api = fakeApi();
    const onAuthChange = vi.fn();
    render(AdvancedPage, { props: { api, onAuthChange } });

    await screen.findByLabelText('Neue PIN');
    expect(screen.queryByRole('button', { name: 'PIN speichern' })).toBeNull();
    await fireEvent.input(screen.getByLabelText('Neue PIN'), { target: { value: '1234' } });
    await fireEvent.click(screen.getByRole('button', { name: 'PIN speichern' }));

    await waitFor(() => {
      expect(api.updateConfig).toHaveBeenCalledWith({ web: { pin_enabled: true, pin: '1234' } });
    });
    expect(onAuthChange).toHaveBeenCalledOnce();
    expect((screen.getByLabelText('Neue PIN') as HTMLInputElement).value).toBe('');
    expect(screen.queryByRole('button', { name: 'PIN speichern' })).toBeNull();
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

  it('names who built it, the license, and the repository', async () => {
    render(AdvancedPage, { props: { api: fakeApi() } });

    const about = await screen.findByTestId('about');
    expect(about.textContent).not.toContain('Sustain – Andreas Schäfer');
    expect(about.textContent).toContain(
      'OSC in beide Richtungen: eingehende Nachrichten werden zu MSC oder einer Befehlszeile, MSC der Konsole wird zu OSC.',
    );
    expect(about.textContent).toContain('MIT');

    const site = screen.getByRole('link', { name: 'Sustain – Andreas Schäfer' });
    expect(site.getAttribute('href')).toBe('https://sustain-vt.de');
    expect(site.querySelector('img')?.getAttribute('src')).toBe('/sustain-logo.webp');

    const repo = screen.getByRole('link', { name: 'GitHub, loeffelandi/gMA2PiControl' });
    expect(repo.getAttribute('href')).toBe('https://github.com/loeffelandi/gMA2PiControl');
    expect(repo.querySelector('svg')).not.toBeNull();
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
    expect(screen.getAllByLabelText('KI darf speichern')).toHaveLength(1);
    expect(screen.getAllByLabelText('Freie MA-Befehle')).toHaveLength(1);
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

describe('AdvancedPage MCP', () => {
  it('saves write, allow_commands and a generated token in one patch', async () => {
    const api = fakeApi();
    render(AdvancedPage, { props: { api } });

    await waitFor(() => {
      expect(screen.getByLabelText('KI darf speichern')).toBeTruthy();
    });
    await fireEvent.click(screen.getByLabelText('KI darf speichern'));
    await fireEvent.click(screen.getByLabelText('Freie MA-Befehle'));
    await fireEvent.click(screen.getByRole('button', { name: 'Token erzeugen' }));

    const token = screen.getByTestId('mcp-generated-token').textContent ?? '';
    expect(token.length).toBeGreaterThanOrEqual(32);
    expect(token).toMatch(/^[A-Za-z0-9_-]+$/);
    expect(screen.getByTestId('mcp-client-snippet').textContent).toContain(token);
    expect(screen.getByTestId('mcp-client-snippet').textContent).toContain('/mcp');

    await fireEvent.click(screen.getByRole('button', { name: 'Token speichern' }));
    await waitFor(() => {
      expect(api.updateConfig).toHaveBeenCalledWith({
        mcp: { write: true, allow_commands: true, token },
      });
    });
    expect(screen.queryByTestId('mcp-generated-token')).toBeNull();
    expect(screen.getByTestId('mcp-token-status').textContent).toBe('gesetzt');
    expect(document.body.textContent).not.toContain(token);
    expect((screen.getByLabelText('Neues Token') as HTMLInputElement).value).toBe('');
    expect((screen.getByLabelText('Neues Token') as HTMLInputElement).type).toBe('password');
  });

  it('shows token_set without the plaintext token', async () => {
    const api = fakeApi(undefined, {
      mcp: { write: false, allow_commands: false, token_set: true },
    });
    render(AdvancedPage, { props: { api } });

    await waitFor(() => {
      expect(screen.getByTestId('mcp-token-status').textContent).toBe('gesetzt');
    });
    expect((screen.getByLabelText('Neues Token') as HTMLInputElement).value).toBe('');
    expect((screen.getByLabelText('Neues Token') as HTMLInputElement).type).toBe('password');
    expect(screen.getByTestId('mcp-client-snippet').textContent).toContain('<token>');
    expect(screen.getByTestId('mcp-client-snippet').textContent).toContain('/mcp');
    expect(screen.getByTestId('mcp-client-snippet').textContent).toContain('mcpServers');
    expect(screen.queryByTestId('mcp-generated-token')).toBeNull();
  });

  it('disables allow_commands while write is off', async () => {
    const api = fakeApi();
    render(AdvancedPage, { props: { api } });

    const allow = (await screen.findByLabelText('Freie MA-Befehle')) as HTMLInputElement;
    expect(allow.disabled).toBe(true);
    expect(screen.getByText(/Nur bedienbar, wenn/)).toBeTruthy();

    await fireEvent.click(screen.getByLabelText('KI darf speichern'));
    expect(allow.disabled).toBe(false);
    expect(screen.queryByText(/Nur bedienbar, wenn/)).toBeNull();
  });

  it('offers each MCP switch exactly once', async () => {
    const api = fakeApi();
    render(AdvancedPage, { props: { api } });
    await screen.findByText('KI-Zugriff (MCP)');
    expect(screen.getAllByLabelText('KI darf speichern')).toHaveLength(1);
    expect(screen.getAllByLabelText('Freie MA-Befehle')).toHaveLength(1);
  });

  it('warns when the PIN is on and no token is set', async () => {
    const api = fakeApi();
    render(AdvancedPage, { props: { api } });
    const hint = await screen.findByTestId('mcp-pin-token-hint');
    expect(hint.textContent).toMatch(/401/);
    expect(hint.textContent).toMatch(/Token/);
  });

  it('omits the PIN hint when a token is already set', async () => {
    const api = fakeApi(undefined, {
      mcp: { write: false, allow_commands: false, token_set: true },
    });
    render(AdvancedPage, { props: { api } });
    await screen.findByTestId('mcp-token-status');
    expect(screen.queryByTestId('mcp-pin-token-hint')).toBeNull();
  });

  it('sends an empty token when the user removes it', async () => {
    const api = fakeApi(undefined, {
      mcp: { write: false, allow_commands: false, token_set: true },
    });
    render(AdvancedPage, { props: { api } });
    await screen.findByTestId('mcp-token-status');
    await fireEvent.click(screen.getByRole('button', { name: 'Token entfernen' }));
    await fireEvent.click(screen.getByRole('button', { name: 'Token speichern' }));
    await waitFor(() => {
      expect(api.updateConfig).toHaveBeenCalledWith(
        expect.objectContaining({ mcp: { write: false, allow_commands: false, token: '' } }),
      );
    });
    expect(screen.getByTestId('mcp-token-status').textContent).toBe('nicht gesetzt');
  });
});
