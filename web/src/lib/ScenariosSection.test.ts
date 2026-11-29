import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ApiError } from './api';
import { ConfigStore } from './configStore.svelte';
import { notify, SUCCESS_MS } from './notify.svelte';
import ScenariosSection from './ScenariosSection.svelte';
import { baseConfig, fakeDaemon, midicraft } from './testing';

const two = [
  { id: 'standard', title: 'Standard' },
  { id: 'show', title: 'Show' },
];

async function openManaged() {
  const daemon = fakeDaemon(
    { ...baseConfig(), scenarios_dir: 'scenarios.d', scenario: { active: 'standard' } },
    [midicraft],
  );
  daemon.setScenarios({ managed: true, active: 'standard', scenarios: two });
  const store = new ConfigStore(daemon.api);
  await store.load();
  render(ScenariosSection, { props: { store } });
  await screen.findByTestId('scenarios-section');
  return { store, daemon };
}

async function openUnmanaged() {
  const daemon = fakeDaemon(baseConfig(), [midicraft]);
  const store = new ConfigStore(daemon.api);
  await store.load();
  render(ScenariosSection, { props: { store } });
  await screen.findByTestId('scenarios-section');
  return { store, daemon };
}

describe('ScenariosSection', () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it('copies a scenario with a new id and title', async () => {
    const { store, daemon } = await openManaged();
    await fireEvent.click(within(screen.getByTestId('scenario-standard')).getByRole('button', { name: 'Kopieren' }));
    const form = await screen.findByTestId('scenario-copy');
    await fireEvent.input(within(form).getByLabelText('Kennung'), { target: { value: 'abend' } });
    await fireEvent.input(within(form).getByLabelText('Titel'), { target: { value: 'Abend' } });
    await fireEvent.click(within(form).getByRole('button', { name: 'Kopieren' }));
    await waitFor(() => expect(store.scenarios.map((entry) => entry.id)).toEqual(['standard', 'show', 'abend']));
    expect(daemon.api.createScenario).toHaveBeenCalledWith({
      id: 'abend',
      title: 'Abend',
      copy_from: 'standard',
    });
    expect(store.activeScenarioId).toBe('standard');
  });

  it('renames a scenario title', async () => {
    const { store } = await openManaged();
    await fireEvent.click(within(screen.getByTestId('scenario-show')).getByRole('button', { name: 'Titel ändern' }));
    const form = await screen.findByTestId('scenario-rename');
    await fireEvent.input(within(form).getByLabelText('Titel'), { target: { value: 'Abendshow' } });
    await fireEvent.click(within(form).getByRole('button', { name: 'Speichern' }));
    await waitFor(() =>
      expect(store.scenarios.find((entry) => entry.id === 'show')?.title).toBe('Abendshow'),
    );
  });

  it('does not delete the active scenario and explains why', async () => {
    await openManaged();
    const button = screen.getByTestId('scenario-delete-standard') as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(button.title).toContain('aktive Szenario');
    expect(screen.getByTestId('scenario-standard').textContent).toContain(
      'Das aktive Szenario kann nicht gelöscht werden',
    );
  });

  it('deletes a non-active scenario after confirmation', async () => {
    const { store } = await openManaged();
    await fireEvent.click(screen.getByTestId('scenario-delete-show'));
    const confirm = await screen.findByTestId('scenario-delete-confirm');
    await fireEvent.click(within(confirm).getByRole('button', { name: 'Ja, löschen' }));
    await waitFor(() => expect(store.scenarios.map((entry) => entry.id)).toEqual(['standard']));
  });

  it('restores the standard scenario after explaining it leaves others alone', async () => {
    const { daemon } = await openManaged();
    await fireEvent.click(screen.getByTestId('scenario-restore'));
    const confirm = await screen.findByTestId('scenario-restore-confirm');
    expect(confirm.textContent).toContain('nur das Szenario');
    expect(confirm.textContent).toContain('Andere Szenarien bleiben');
    await fireEvent.click(within(confirm).getByRole('button', { name: 'Ja, Standard zurücksetzen' }));
    await waitFor(() => expect(daemon.api.restoreStandardScenario).toHaveBeenCalledOnce());
  });

  it('keeps a convert error as a sticky toast', async () => {
    const { daemon } = await openUnmanaged();
    vi.mocked(daemon.api.convertScenarios).mockRejectedValueOnce(
      new ApiError(409, 'scenarios_managed', 'Szenarien sind schon eingerichtet'),
    );
    await fireEvent.click(screen.getByTestId('scenario-convert'));
    await waitFor(() =>
      expect(notify.open.some((notice) => notice.title === 'Umwandeln fehlgeschlagen')).toBe(true),
    );
    vi.useFakeTimers();
    await vi.advanceTimersByTimeAsync(SUCCESS_MS * 4);
    expect(notify.open.some((notice) => notice.title === 'Umwandeln fehlgeschlagen' && notice.open)).toBe(
      true,
    );
  });

  it('offers conversion only without a scenarios directory', async () => {
    const { store, daemon } = await openUnmanaged();
    expect(screen.getByTestId('scenario-convert')).toBeTruthy();
    expect(screen.queryByTestId('scenario-restore')).toBeNull();
    expect(screen.getByTestId('scenarios-section').textContent).toContain('Sicherung');
    await fireEvent.click(screen.getByTestId('scenario-convert'));
    await waitFor(() => expect(store.scenariosManaged).toBe(true));
    expect(daemon.api.convertScenarios).toHaveBeenCalledOnce();
  });

  it('hides conversion once scenarios are managed', async () => {
    await openManaged();
    expect(screen.queryByTestId('scenario-convert')).toBeNull();
    expect(screen.getByTestId('scenario-restore')).toBeTruthy();
  });

  it('keeps copy, delete and restore errors as sticky toasts', async () => {
    const { daemon } = await openManaged();
    vi.mocked(daemon.api.createScenario).mockRejectedValueOnce(
      new ApiError(409, 'scenario_exists', 'Szenario existiert bereits'),
    );
    vi.mocked(daemon.api.deleteScenario).mockRejectedValueOnce(
      new ApiError(409, 'scenario_active', 'Das aktive Szenario kann nicht gelöscht werden'),
    );
    vi.mocked(daemon.api.restoreStandardScenario).mockRejectedValueOnce(
      new ApiError(422, 'validation_error', 'Unbekanntes Control'),
    );

    await fireEvent.click(within(screen.getByTestId('scenario-show')).getByRole('button', { name: 'Kopieren' }));
    const copy = await screen.findByTestId('scenario-copy');
    await fireEvent.input(within(copy).getByLabelText('Kennung'), { target: { value: 'show' } });
    await fireEvent.click(within(copy).getByRole('button', { name: 'Kopieren' }));
    await waitFor(() => expect(notify.open.some((notice) => notice.title === 'Kopieren fehlgeschlagen')).toBe(true));

    await fireEvent.click(screen.getByRole('button', { name: 'Abbrechen' }));
    await fireEvent.click(screen.getByTestId('scenario-delete-show'));
    await fireEvent.click(within(await screen.findByTestId('scenario-delete-confirm')).getByRole('button', { name: 'Ja, löschen' }));
    await waitFor(() => expect(notify.open.some((notice) => notice.title === 'Löschen fehlgeschlagen')).toBe(true));

    await fireEvent.click(screen.getByTestId('scenario-restore'));
    await fireEvent.click(
      within(await screen.findByTestId('scenario-restore-confirm')).getByRole('button', { name: 'Ja, Standard zurücksetzen' }),
    );
    await waitFor(() =>
      expect(notify.open.some((notice) => notice.title === 'Wiederherstellen fehlgeschlagen')).toBe(true),
    );

    vi.useFakeTimers();
    await vi.advanceTimersByTimeAsync(SUCCESS_MS * 4);
    expect(notify.open.filter((notice) => notice.open).length).toBeGreaterThanOrEqual(3);
  });
});
