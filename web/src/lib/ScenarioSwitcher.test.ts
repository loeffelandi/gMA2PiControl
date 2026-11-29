import { fireEvent, render, screen, waitFor } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from './api';
import { ConfigStore } from './configStore.svelte';
import { notify, SUCCESS_MS } from './notify.svelte';
import ScenarioSwitcher from './ScenarioSwitcher.svelte';
import { baseConfig, fakeDaemon, fakeStatus, midicraft } from './testing';

const two = [
  { id: 'standard', title: 'Standard' },
  { id: 'show', title: 'Show' },
];

async function open(options: { drafts?: boolean } = {}) {
  const status = fakeStatus();
  const daemon = fakeDaemon(
    { ...baseConfig(), scenarios_dir: 'scenarios.d', scenario: { active: 'standard' } },
    [midicraft],
  );
  daemon.setScenarios({ managed: true, active: 'standard', scenarios: two });
  const store = new ConfigStore(daemon.api, status.status);
  await store.load();
  if (options.drafts) store.wiring.create('Entwurf');
  render(ScenarioSwitcher, { props: { store } });
  await screen.findByTestId('scenario-switcher');
  return { store, daemon, status };
}

describe('ScenarioSwitcher', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it('hides when scenarios are not managed', async () => {
    const daemon = fakeDaemon(baseConfig(), [midicraft]);
    const store = new ConfigStore(daemon.api);
    await store.load();
    render(ScenarioSwitcher, { props: { store } });
    expect(screen.queryByTestId('scenario-switcher')).toBeNull();
  });

  it('hides when only one scenario exists', async () => {
    const daemon = fakeDaemon(
      { ...baseConfig(), scenarios_dir: 'scenarios.d', scenario: { active: 'standard' } },
      [midicraft],
    );
    daemon.setScenarios({
      managed: true,
      active: 'standard',
      scenarios: [{ id: 'standard', title: 'Standard' }],
    });
    const store = new ConfigStore(daemon.api);
    await store.load();
    render(ScenarioSwitcher, { props: { store } });
    expect(screen.queryByTestId('scenario-switcher')).toBeNull();
  });

  it('switches without a draft and sends If-Match', async () => {
    const { store, daemon } = await open();
    await fireEvent.change(screen.getByTestId('scenario-select'), { target: { value: 'show' } });
    await waitFor(() => expect(store.activeScenarioId).toBe('show'));
    expect(daemon.patches()).toEqual([{ scenario: { active: 'show' } }]);
    expect(daemon.api.updateConfig).toHaveBeenCalledWith(
      { scenario: { active: 'show' } },
      { generation: 1 },
    );
    expect(screen.queryByTestId('scenario-confirm')).toBeNull();
  });

  it('asks before switching with a draft, and cancel keeps everything', async () => {
    const { store, daemon } = await open({ drafts: true });
    expect(store.hasUnsavedDrafts).toBe(true);
    await fireEvent.change(screen.getByTestId('scenario-select'), { target: { value: 'show' } });
    expect(await screen.findByTestId('scenario-confirm')).toBeTruthy();
    expect(daemon.patches()).toEqual([]);
    await fireEvent.click(screen.getByRole('button', { name: 'Weiter bearbeiten' }));
    expect(screen.queryByTestId('scenario-confirm')).toBeNull();
    expect(store.activeScenarioId).toBe('standard');
    expect(store.hasUnsavedDrafts).toBe(true);
    expect((screen.getByTestId('scenario-select') as HTMLSelectElement).value).toBe('standard');
  });

  it('discards the draft after a confirmed switch', async () => {
    const { store } = await open({ drafts: true });
    await fireEvent.change(screen.getByTestId('scenario-select'), { target: { value: 'show' } });
    await fireEvent.click(await screen.findByRole('button', { name: 'Verwerfen und wechseln' }));
    await waitFor(() => expect(store.activeScenarioId).toBe('show'));
    expect(store.hasUnsavedDrafts).toBe(false);
  });

  it('locks the selector while the switch runs', async () => {
    const { store, daemon } = await open();
    let finish!: (value: { generation: number; config: Record<string, unknown> }) => void;
    const delayed = new Promise<{ generation: number; config: Record<string, unknown> }>((resolve) => {
      finish = resolve;
    });
    vi.mocked(daemon.api.updateConfig).mockReturnValueOnce(delayed);
    void fireEvent.change(screen.getByTestId('scenario-select'), { target: { value: 'show' } });
    await waitFor(() => expect(store.switching).toBe(true));
    expect(screen.getByText('Wechsel läuft…')).toBeTruthy();
    expect((screen.getByTestId('scenario-select') as HTMLSelectElement).disabled).toBe(true);
    finish({ generation: 2, config: { ...daemon.config(), scenario: { active: 'show' } } });
    await waitFor(() => expect(store.switching).toBe(false));
  });

  it('reloads and drops drafts when another client switches', async () => {
    const { store, daemon, status } = await open({ drafts: true });
    daemon.externalWrite({ scenario: { active: 'show' } });
    status.push('config', { generation: daemon.generation() });
    await waitFor(() => expect(store.activeScenarioId).toBe('show'));
    expect(store.hasUnsavedDrafts).toBe(false);
    expect(await screen.findByTestId('scenario-switched')).toBeTruthy();
  });

  it('keeps a failed switch as a sticky toast', async () => {
    const { daemon } = await open();
    vi.mocked(daemon.api.updateConfig).mockRejectedValueOnce(
      new ApiError(503, 'unavailable', 'Dienst beschäftigt'),
    );
    await fireEvent.change(screen.getByTestId('scenario-select'), { target: { value: 'show' } });
    expect((await screen.findByTestId('scenario-switch-error')).textContent).toContain('beschäftigt');
    vi.useFakeTimers();
    await vi.advanceTimersByTimeAsync(SUCCESS_MS * 4);
    expect(notify.open.some((notice) => notice.testId === 'scenario-switch-error' && notice.open)).toBe(
      true,
    );
  });
});
