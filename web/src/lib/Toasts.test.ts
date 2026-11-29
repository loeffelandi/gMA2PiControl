import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import NotifyBell from './NotifyBell.svelte';
import { notify } from './notify.svelte';

describe('Toasts', () => {
  it('closes a toast with the close button and keeps it in history', async () => {
    notify.error({ title: 'Speichern fehlgeschlagen', text: 'Note 65 belegt' });
    const toast = await screen.findByTestId('toast');
    expect(toast.textContent).toContain('Note 65 belegt');
    await fireEvent.click(screen.getByRole('button', { name: 'Schließen' }));
    await waitFor(() => expect(screen.queryByTestId('toast')).toBeNull());
    expect(notify.history).toHaveLength(1);
    expect(notify.history[0].open).toBe(false);
    expect(notify.history[0].text).toContain('Note 65 belegt');
  });

  it('collapses older toasts behind +N weitere', async () => {
    for (let i = 0; i < 6; i += 1) {
      notify.error({ title: `Fehler ${i}`, text: `detail-${i}` });
    }
    await waitFor(() => expect(screen.getAllByTestId('toast').length).toBe(4));
    const more = screen.getByTestId('toast-overflow');
    expect(more.textContent).toBe('+2 weitere');
    await fireEvent.click(more);
    expect(screen.getAllByTestId('toast').length).toBe(6);
    expect(more.textContent).toBe('Weniger');
  });

  it('runs a toast action', async () => {
    const run = vi.fn();
    notify.warning({
      key: 'stale-config',
      title: 'Konfiguration veraltet',
      text: 'anderswo geändert',
      actions: [{ label: 'Neu laden', run }],
    });
    await fireEvent.click(await screen.findByRole('button', { name: 'Neu laden' }));
    expect(run).toHaveBeenCalledOnce();
  });

  it('copies title and text to the clipboard', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal('navigator', { ...navigator, clipboard: { writeText } });
    notify.error({ title: 'Speichern fehlgeschlagen', text: 'Note 65 belegt' });
    await fireEvent.click(await screen.findByRole('button', { name: 'Kopieren' }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith('Speichern fehlgeschlagen\nNote 65 belegt'));
    vi.unstubAllGlobals();
  });

  it('offers a jump when the field names a graph node', async () => {
    notify.error({
      title: 'Speichern fehlgeschlagen',
      text: 'Note 65 belegt',
      field: 'graphs.enc_rot.nodes.led65.note',
    });
    expect(await screen.findByRole('button', { name: 'Zum Knoten springen' })).toBeTruthy();
  });

  it('shows unread errors on the bell and lists them in history', async () => {
    render(NotifyBell);
    notify.error({ title: 'Speichern fehlgeschlagen', text: 'Note 65 belegt' });
    expect((await screen.findByTestId('notify-badge')).textContent).toBe('1');
    await fireEvent.click(screen.getByTestId('notify-bell'));
    expect(screen.getByTestId('notify-history').textContent).toContain('Note 65 belegt');
    await fireEvent.click(screen.getByText('Alle löschen'));
    expect(notify.history).toHaveLength(0);
    expect(screen.queryByTestId('notify-badge')).toBeNull();
  });
});
