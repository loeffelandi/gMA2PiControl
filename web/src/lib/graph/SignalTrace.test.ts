import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

import type { ApiClient } from '../api';
import { fakeStatus } from '../testing';
import { GraphEditor } from './editor.svelte';
import { catalog } from './fixtures';
import { GraphLive } from './live.svelte';
import { fromRaw } from './model';
import SignalTrace from './SignalTrace.svelte';

const ts = new Date(2026, 0, 2, 12, 3, 41, 200).getTime() / 1000;

function editorOf() {
  const model = fromRaw({
    nodes: {
      key: { type: 'input.control', control: 'mc_row1_1', x: 0, y: 0 },
      exec: { type: 'playback.button', executor: 1, x: 300, y: 0 },
    },
    wires: { 'exec.in': 'key.held' },
  });
  return new GraphEditor({
    graphId: () => 'g',
    model: () => model,
    catalog: () => catalog,
    edit: null,
  });
}

async function mount() {
  const editor = editorOf();
  const { status, push } = fakeStatus();
  const api = {
    graphWatch: vi.fn().mockResolvedValue({ graph: 'g', expires_in: 10 }),
    graphState: vi.fn().mockResolvedValue({
      signals: {},
      graphs: { g: { active: true, fault: null, nodes: {} } },
    }),
  } as unknown as ApiClient;
  const live = new GraphLive(api, status);
  await live.start('g');
  const view = render(SignalTrace, { props: { live, editor } });
  return { editor, live, push, view };
}

let session: Awaited<ReturnType<typeof mount>> | undefined;

afterEach(() => {
  session?.live.stop();
  session = undefined;
});

describe('SignalTrace', () => {
  it('lists the newest event first, infers the output node, and selects on click', async () => {
    session = await mount();
    const { editor, push } = session;
    const select = vi.spyOn(editor, 'select');
    const center = vi.spyOn(editor, 'centerOn');
    expect(screen.queryByTestId('signal-trace-list')).toBeNull();

    push('graph_signals', {
      graph: 'g',
      nodes: { key: { held: true } },
      signals: {},
      events: { key: { pressed: true } },
      ts,
    });
    await waitFor(() => expect(screen.getByTestId('signal-trace-unseen').textContent).toBe('1'));
    await fireEvent.click(screen.getByRole('button', { name: /Ablauf/ }));
    const row = await screen.findByTestId('trace-row-1');
    expect(row.textContent).toContain('12:03:41.200');
    expect(row.textContent).toMatch(/Control/);
    expect(row.textContent).toMatch(/gedrückt/);
    expect(row.textContent).toMatch(/Playback-Taste/);
    expect(row.textContent).toMatch(/→/);

    await fireEvent.click(row.querySelector('.row')!);
    expect(select).toHaveBeenCalledWith(['key']);
    expect(center).toHaveBeenCalledWith('key');

    await fireEvent.click(screen.getByTestId('trace-follow-exec'));
    expect(select).toHaveBeenCalledWith(['exec']);
    expect(center).toHaveBeenCalledWith('exec');
  });

  it('pauses the log, clears it, and folds the list away', async () => {
    session = await mount();
    const { live, push } = session;
    await fireEvent.click(screen.getByRole('button', { name: /Ablauf/ }));
    push('graph_signals', {
      graph: 'g',
      nodes: { key: { held: true } },
      signals: {},
      events: { key: { pressed: true } },
      ts,
    });
    await screen.findByTestId('trace-row-1');

    await fireEvent.click(screen.getByRole('button', { name: 'Anhalten' }));
    expect(live.paused).toBe(true);
    expect(screen.getByTestId('trace-paused')).toBeTruthy();
    push('graph_signals', { graph: 'g', nodes: { key: { held: false } }, signals: {} });
    expect(screen.queryByTestId('trace-row-2')).toBeNull();

    await fireEvent.click(screen.getByRole('button', { name: 'Fortsetzen' }));
    expect(live.paused).toBe(false);

    await fireEvent.click(screen.getByRole('button', { name: 'Leeren' }));
    expect(live.log).toEqual([]);
    await waitFor(() => expect(screen.queryByTestId('trace-row-1')).toBeNull());

    await fireEvent.click(screen.getByRole('button', { name: /Ablauf/ }));
    expect(screen.getByRole('button', { name: /Ablauf/ }).getAttribute('aria-expanded')).toBe('false');
    expect(screen.queryByTestId('signal-trace-list')).toBeNull();
  });
});
