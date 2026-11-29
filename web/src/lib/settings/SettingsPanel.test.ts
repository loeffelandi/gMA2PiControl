import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

import { ApiError, type FieldSpec } from '../api';
import { baseConfig, loadedStore } from '../testing';
import { schema, specOf } from './fixtures';
import { sectionsOf } from './layout';
import SettingsPanel from './SettingsPanel.svelte';

const withLed = () => ({ ...baseConfig(), led: { enabled: true, screen_color: 8 } });

async function mount(props: Record<string, unknown> = {}, config: Record<string, any> = withLed()) {
  const loaded = await loadedStore(config);
  const view = render(SettingsPanel, {
    props: { store: loaded.store, id: 'test', title: 'Test', scope: 'device', ...props },
  });
  await screen.findByTestId('section-led.mode');
  return { ...loaded, ...view };
}

const input = (path: string) => document.getElementById(`field-${path.replaceAll('.', '-')}`) as HTMLInputElement;

describe('catalog-driven sections', () => {
  it('renders one section per catalog group of the scope, titled and ordered', async () => {
    await mount();
    const expected = sectionsOf(schema, { scope: 'device' })
      // profile fields need a profile; without one the group has nothing to show
      .filter((section) => section.group !== 'profile.led_feedback')
      .map((section) => section.group);
    const shown = [...document.querySelectorAll('[data-testid^="section-"]')].map((node) =>
      node.getAttribute('data-testid')!.replace('section-', ''),
    );
    expect(shown).toEqual(expected);
    expect(screen.getByRole('heading', { name: 'Modus-LED' })).toBeTruthy();
  });

  it('shows a field with catalog bounds, default hint and help', async () => {
    await mount();
    const brightness = input('led.brightness');
    expect(brightness.max).toBe('100');
    expect(within(screen.getByTestId('field-led.brightness')).getByTestId('level-percent').textContent).toBe('100 %');
    expect(screen.queryByText(specOf('led.brightness').help)).toBeNull();
    await fireEvent.click(screen.getByRole('button', { name: 'Hilfe zu Helligkeit der Modus-LED' }));
    expect(screen.getByText(specOf('led.brightness').help)).toBeTruthy();
  });

  it('adds a new group without any page change and saves its field', async () => {
    const extra: FieldSpec = {
      path: 'led.future_gain',
      group: 'led.future',
      scope: 'device',
      type: 'integer',
      default: 3,
      label: 'Zukünftige Verstärkung',
      help: 'Neues Feld des Backends.',
      min: 0,
      max: 9,
    };
    const loaded = await loadedStore(withLed());
    loaded.store.schema = { ...schema, fields: [...schema.fields, extra] };
    render(SettingsPanel, { props: { store: loaded.store, id: 'test', title: 'Test', scope: 'device' } });

    const section = await screen.findByTestId('section-led.future');
    expect(within(section).getByRole('heading').textContent).toBe('led.future');
    await fireEvent.input(input('led.future_gain'), { target: { value: '7' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(loaded.daemon.patches()).toEqual([{ led: { future_gain: 7 } }]));
  });

  it('renders an unknown field type read-only instead of hiding it', async () => {
    const odd: FieldSpec = {
      path: 'led.odd',
      group: 'led.mode',
      scope: 'device',
      type: 'matrix-picker',
      default: null,
      label: 'Seltsames Feld',
      help: 'Unbekannter Typ.',
    };
    const loaded = await loadedStore(withLed());
    loaded.store.schema = { ...schema, fields: [...schema.fields, odd] };
    render(SettingsPanel, { props: { store: loaded.store, id: 'test', title: 'Test', scope: 'device' } });
    expect(await screen.findByTestId('readonly-field')).toBeTruthy();
  });
});

describe('advanced fields', () => {
  it('stay folded until the switch is set', async () => {
    await mount();
    const folded = screen.getByTestId('advanced-led.channels') as HTMLDetailsElement;
    expect(folded.open).toBe(false);
    expect(within(folded).getByText(/Details \(2\)/)).toBeTruthy();
    await fireEvent.click(screen.getByLabelText('Alle Details zeigen'));
    await waitFor(() => expect((screen.getByTestId('advanced-led.channels') as HTMLDetailsElement).open).toBe(true));
  });

  it('open by themselves when they hold a change', async () => {
    await mount();
    expect((screen.getByTestId('advanced-led.channels') as HTMLDetailsElement).open).toBe(false);
    await fireEvent.input(input('led.color_channel'), { target: { value: '3' } });
    await waitFor(() => expect((screen.getByTestId('advanced-led.channels') as HTMLDetailsElement).open).toBe(true));
  });
});

describe('search', () => {
  it('keeps matching sections and fields', async () => {
    await mount();
    await fireEvent.input(screen.getByLabelText('Test: Einstellung suchen'), { target: { value: 'led.nipple' } });
    await waitFor(() => expect(screen.queryByTestId('section-led.mode')).toBeNull());
    expect(screen.getByTestId('section-led.nipple')).toBeTruthy();
  });

  it('opens an advanced field that matches', async () => {
    await mount();
    await fireEvent.input(screen.getByLabelText('Test: Einstellung suchen'), { target: { value: 'Farbkanal' } });
    const details = await screen.findByTestId('advanced-led.channels');
    expect((details as HTMLDetailsElement).open).toBe(true);
  });

  it('says so when nothing matches', async () => {
    await mount();
    await fireEvent.input(screen.getByLabelText('Test: Einstellung suchen'), { target: { value: 'zzzz' } });
    expect((await screen.findByTestId('no-sections')).textContent).toContain('Keine Einstellung gefunden');
  });
});

describe('draft and save', () => {
  it('sends only the changed leaf', async () => {
    const { daemon } = await mount();
    await fireEvent.input(input('led.brightness'), { target: { value: '50' } });
    expect(screen.getByTestId('unsaved-test').textContent).toContain('1 ungespeicherte Änderung');
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ led: { brightness: 64 } }]));
    await waitFor(() => expect(screen.queryByTestId('unsaved-test')).toBeNull());
    expect(daemon.config().led).toEqual({ enabled: true, screen_color: 8, brightness: 64 });
  });

  it('removes the key when a field is reset to its default', async () => {
    const { daemon } = await mount();
    const field = screen.getByTestId('field-led.enabled');
    await fireEvent.click(within(field).getByRole('button', { name: /zurücksetzen/ }));
    expect(screen.getByTestId('unsaved-test')).toBeTruthy();
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ led: { enabled: null } }]));
    expect(daemon.config().led).toEqual({ screen_color: 8 });
  });

  it('discards the draft', async () => {
    const { daemon } = await mount();
    await fireEvent.input(input('led.brightness'), { target: { value: '90' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Verwerfen' }));
    expect(screen.queryByTestId('unsaved-test')).toBeNull();
    expect(input('led.brightness').value).toBe('100');
    expect(daemon.patches()).toEqual([]);
  });

  it('keeps the draft when the section is left and opened again', async () => {
    const { store, unmount } = await mount();
    await fireEvent.input(input('led.brightness'), { target: { value: '90' } });
    unmount();
    render(SettingsPanel, { props: { store, id: 'test', title: 'Test', scope: 'device' } });
    expect((await screen.findByTestId('unsaved-test')).textContent).toContain('1 ungespeicherte');
    expect(input('led.brightness').value).toBe('90');
  });

  it('does not send a value the catalog already rules out', async () => {
    const { daemon } = await mount();
    await fireEvent.input(input('led.color_channel'), { target: { value: '20' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(daemon.patches()).toEqual([]);
    expect(screen.getByText('Bitte die markierten Felder korrigieren.')).toBeTruthy();
    expect(screen.getByTestId('error-led.color_channel').textContent).toBe('muss zwischen 1 und 16 liegen');
  });
});

describe('backend answers', () => {
  it('shows a rejected value at its field and leaves the draft and the config alone', async () => {
    const { daemon, store } = await mount();
    daemon.api.updateConfig = (async () => {
      throw new ApiError(400, 'invalid_config', 'Farbindex 99 ist in dieser Palette nicht belegt', 'led.screen_color');
    }) as typeof daemon.api.updateConfig;

    await fireEvent.input(input('led.screen_color'), { target: { value: '99' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));

    const message = await screen.findByTestId('error-led.screen_color');
    expect(message.textContent).toBe('Farbindex 99 ist in dieser Palette nicht belegt');
    expect(input('led.screen_color').value).toBe('99');
    expect(screen.getByTestId('unsaved-test')).toBeTruthy();
    expect(store.drafts.changes('test')).toEqual({ 'led.screen_color': 99 });
    expect(daemon.config().led.screen_color).toBe(8);
    expect(store.config?.led.screen_color).toBe(8);
  });

  it('names a rejection for a field of another section instead of dropping it', async () => {
    const { daemon } = await mount();
    daemon.api.updateConfig = (async () => {
      throw new ApiError(400, 'invalid_config', 'Unbekanntes Control', 'mapping.screen_mode.momentary');
    }) as typeof daemon.api.updateConfig;
    await fireEvent.input(input('led.brightness'), { target: { value: '90' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect((await screen.findByTestId('unplaced-error')).textContent).toContain('mapping.screen_mode.momentary');
  });

  it('ignores an error that stems from another writer, e.g. the assignment dialog', async () => {
    const { store } = await mount();
    store.fieldError = { field: 'led.brightness', message: 'aus dem Zuweisungsdialog' };
    await fireEvent.input(input('led.screen_color'), { target: { value: '16' } });
    expect(screen.queryByTestId('error-led.brightness')).toBeNull();
    store.fieldError = { field: 'mapping.keys.x.hardkey', message: 'fremd' };
    await waitFor(() => expect(screen.getByTestId('unsaved-test')).toBeTruthy());
    expect(screen.queryByTestId('unplaced-error')).toBeNull();
  });

  it('forgets a draft that another save already made true', async () => {
    const { store, daemon } = await mount();
    await fireEvent.input(input('led.brightness'), { target: { value: '50' } });
    expect(screen.getByTestId('unsaved-test')).toBeTruthy();
    await store.save({ led: { brightness: 64 } });
    await waitFor(() => expect(screen.queryByTestId('unsaved-test')).toBeNull());
    expect(daemon.patches()).toEqual([{ led: { brightness: 64 } }]);
  });

  it('reports a stale draft as a conflict and does not overwrite the newer config', async () => {
    const { daemon } = await mount();
    daemon.externalWrite({ led: { brightness: 50 } });
    await fireEvent.input(input('led.screen_color'), { target: { value: '16' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    expect(await screen.findByTestId('config-conflict')).toBeTruthy();
    expect(daemon.config().led.screen_color).toBe(8);
    expect(daemon.config().led.brightness).toBe(50);
    expect(input('led.screen_color').value).toBe('16');
  });

  it('drops pending edits when the user discards after a conflict', async () => {
    const { daemon, store } = await mount();
    daemon.externalWrite({ led: { brightness: 50 } });
    await fireEvent.input(input('led.screen_color'), { target: { value: '16' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await screen.findByTestId('config-conflict');
    await fireEvent.click(screen.getByText('Verwerfen', { selector: '[data-testid="config-conflict"] button' }));
    await waitFor(() => expect(store.drafts.dirty()).toBe(false));
    expect(input('led.screen_color').value).toBe('8');
  });
});

describe('restart hint', () => {
  it('appears after saving a field that needs a restart', async () => {
    const loaded = await loadedStore(baseConfig());
    render(SettingsPanel, { props: { store: loaded.store, id: 'web', title: 'Allgemein', scope: 'global' } });
    await screen.findByTestId('section-web');
    await fireEvent.click(screen.getByLabelText('Alle Details zeigen'));
    await fireEvent.input(input('web.port'), { target: { value: '8081' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    const hint = await screen.findByTestId('restart-web');
    expect(hint.textContent).toContain('web.port');
    expect(loaded.daemon.patches()).toEqual([{ web: { port: 8081 } }]);
  });

  it('stays away after a field that applies at once', async () => {
    await mount();
    await fireEvent.input(input('led.brightness'), { target: { value: '90' } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    await waitFor(() => expect(screen.queryByTestId('unsaved-test')).toBeNull());
    expect(screen.queryByTestId('restart-test')).toBeNull();
  });
});

describe('saves that can lock the user out', () => {
  async function bind(value: string) {
    const loaded = await loadedStore(baseConfig());
    render(SettingsPanel, { props: { store: loaded.store, id: 'web', title: 'Allgemein', scope: 'global' } });
    await screen.findByTestId('section-web');
    await fireEvent.click(screen.getByLabelText('Alle Details zeigen'));
    await fireEvent.input(input('web.bind'), { target: { value } });
    await fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));
    return loaded;
  }

  it('asks before binding to a single address and saves only after the confirmation', async () => {
    const { daemon } = await bind('127.0.0.1');
    const confirm = await screen.findByTestId('confirm-web');
    expect(confirm.textContent).toContain('127.0.0.1');
    expect(daemon.patches()).toEqual([]);
    await fireEvent.click(within(confirm).getByRole('button', { name: 'Trotzdem speichern' }));
    await waitFor(() => expect(daemon.patches()).toEqual([{ web: { bind: '127.0.0.1' } }]));
  });

  it('keeps the old address when the user backs out', async () => {
    const { daemon } = await bind('127.0.0.1');
    await fireEvent.click(within(await screen.findByTestId('confirm-web')).getByRole('button', { name: 'Abbrechen' }));
    expect(screen.queryByTestId('confirm-web')).toBeNull();
    expect(daemon.patches()).toEqual([]);
    expect(screen.getByTestId('unsaved-web')).toBeTruthy();
  });

  it('does not ask for the wildcard address', async () => {
    const { daemon } = await bind('0.0.0.0');
    await waitFor(() => expect(daemon.patches()).toEqual([{ web: { bind: '0.0.0.0' } }]));
    expect(screen.queryByTestId('confirm-web')).toBeNull();
  });
});

describe('selected group survives reload', () => {
  async function mountGeneral() {
    const loaded = await loadedStore(withLed());
    render(SettingsPanel, {
      props: { store: loaded.store, id: 'general', title: 'LED', scope: 'device' },
    });
    await screen.findByTestId('section-led.mode');
    return loaded;
  }

  it('restores the selected group of the general settings', async () => {
    sessionStorage.setItem('ma2pi.ui.v1', JSON.stringify({ v: 1, settings: { group: 'led.mode' } }));
    await mountGeneral();
    expect(screen.getByTestId('section-led.mode').getAttribute('aria-current')).toBe('true');
    expect(screen.getByTestId('section-led.output').getAttribute('aria-current')).toBeNull();
  });

  it('stores the group when a section is chosen', async () => {
    await mountGeneral();
    await fireEvent.click(screen.getByRole('button', { name: 'Modus-LED' }));
    await waitFor(() => {
      const saved = JSON.parse(sessionStorage.getItem('ma2pi.ui.v1') ?? '{}') as {
        settings?: { group?: string };
      };
      expect(saved.settings?.group).toBe('led.mode');
    });
    expect(screen.getByTestId('section-led.mode').getAttribute('aria-current')).toBe('true');
  });

  it('ignores a group that is no longer in the catalog', async () => {
    sessionStorage.setItem('ma2pi.ui.v1', JSON.stringify({ v: 1, settings: { group: 'gone' } }));
    await mountGeneral();
    expect(screen.getByTestId('section-led.mode').getAttribute('aria-current')).toBeNull();
    expect(screen.getByTestId('section-led.output').getAttribute('aria-current')).toBeNull();
  });
});
