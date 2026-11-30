import { fireEvent, render, screen, waitFor, within } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

import { baseConfig, loadedStore } from '../testing';
import { groupsOf } from './layout';
import SettingsPanel from './SettingsPanel.svelte';

const input = (path: string) =>
  document.getElementById(`field-${path.replaceAll('.', '-')}`) as HTMLInputElement;

/**
 * The fields of the LED output (device settings), the LED functions (standard
 * graph) and the LED feedback (Feedback tab) as one panel: the form behind
 * them is the same wherever a group is placed.
 */
async function openDevices(config: Record<string, any> = baseConfig()) {
  const loaded = await loadedStore(config);
  render(SettingsPanel, {
    props: {
      store: loaded.store,
      id: 'groups',
      title: 'LED',
      groups: [...groupsOf('device'), ...groupsOf('standard'), ...groupsOf('feedback')],
      profile: 'midicraft',
      searchable: false,
      standalone: false,
    },
  });
  await screen.findByTestId('section-led.mode');
  return loaded;
}

const save = () => fireEvent.click(screen.getByRole('button', { name: 'Speichern' }));

describe('LED output and LED functions', () => {
  it('lists every [led] value of the catalog', async () => {
    await openDevices({ ...baseConfig(), led: { enabled: true } });
    for (const path of [
      'led.enabled',
      'led.device',
      'led.note',
      'led.attribute_color',
      'led.screen_color',
      'led.brightness',
      'led.nipple_note',
      'led.nipple_idle_color',
      'led.nipple_idle_brightness',
      'led.nipple_pressed_color',
      'led.nipple_pressed_brightness',
      'led.fine_note',
      'led.fine_color',
      'led.fine_idle_brightness',
      'led.fine_pressed_brightness',
      'led.brightness_channel',
      'led.color_channel',
    ]) {
      expect(input(path), path).toBeTruthy();
    }
  });

  it('does not offer the deprecated binding fields', async () => {
    await openDevices({ ...baseConfig(), led: { enabled: true } });
    for (const path of ['led.nipple_control', 'led.fine_control', 'mapping.screen_mode.momentary']) {
      expect(document.getElementById(`field-${path.replaceAll('.', '-')}`), path).toBeNull();
    }
  });

  it('says "durch Graph ersetzt" and marks the LED functions inactive once a stored standard exists', async () => {
    await openDevices({
      ...baseConfig(),
      led: { enabled: true },
      graphs: { standard: { title: 'Standard', nodes: {}, wires: {} } },
    });
    for (const group of ['led.mode', 'led.nipple', 'led.fine']) {
      expect(screen.getByTestId(`gate-${group}`).textContent).toContain('Durch Graph ersetzt');
    }
    expect(screen.getByTestId('field-led.screen_color').getAttribute('data-inactive')).toBe('true');
    expect(screen.getByTestId('field-led.nipple_note').getAttribute('data-inactive')).toBe('true');
    // The output itself and its transport stay editable: the graph still needs them.
    expect(screen.getByTestId('field-led.enabled').getAttribute('data-inactive')).toBe('false');
    expect(screen.getByTestId('field-led.device').getAttribute('data-inactive')).toBe('false');
    expect(screen.getByTestId('field-led.color_channel').getAttribute('data-inactive')).toBe('false');
  });

  it('shows no such note while the compiled standard graph is in effect', async () => {
    await openDevices({ ...baseConfig(), led: { enabled: true } });
    for (const group of ['led.mode', 'led.nipple', 'led.fine']) {
      expect(document.querySelector(`[data-testid="gate-${group}"]`)).toBeNull();
    }
    expect(screen.getByTestId('field-led.screen_color').getAttribute('data-inactive')).toBe('false');
  });

  it('saves a changed mode colour as one leaf patch', async () => {
    const { daemon } = await openDevices({ ...baseConfig(), led: { enabled: true } });
    await fireEvent.change(
      within(screen.getByTestId('field-led.screen_color')).getByLabelText('Benannte Farbe'),
      { target: { value: 'red' } },
    );
    expect(within(screen.getByTestId('field-led.screen_color')).getByTestId('color-preview').textContent).toBe(
      'Index 48 · red',
    );
    await save();
    await waitFor(() => expect(daemon.patches()).toEqual([{ led: { screen_color: 48 } }]));
    expect(daemon.config().led).toEqual({ enabled: true, screen_color: 48 });
  });

  it('explains a switched-off LED output and keeps the fields editable', async () => {
    const { daemon } = await openDevices({ ...baseConfig(), led: { enabled: false } });
    expect(screen.getByTestId('gate-led.mode').textContent).toContain('keine Wirkung');
    expect(screen.getByTestId('gate-led.fine')).toBeTruthy();
    expect(screen.getByTestId('field-led.brightness').getAttribute('data-inactive')).toBe('true');
    expect(screen.getByTestId('field-led.enabled').getAttribute('data-inactive')).toBe('false');
    await fireEvent.input(input('led.brightness'), { target: { value: '50' } });
    await save();
    await waitFor(() => expect(daemon.patches()).toEqual([{ led: { brightness: 64 } }]));
  });

  it('lifts the explanation once the output is switched on in the draft', async () => {
    await openDevices({ ...baseConfig(), led: { enabled: false } });
    await fireEvent.click(input('led.enabled'));
    await waitFor(() => expect(screen.queryByTestId('gate-led.mode')).toBeNull());
  });

  it('keeps the channel fields folded as advanced', async () => {
    await openDevices();
    expect((screen.getByTestId('advanced-led.channels') as HTMLDetailsElement).open).toBe(false);
  });
});

describe('colour preview and note ownership', () => {
  it('names both functions when two share a note', async () => {
    await openDevices({ ...baseConfig(), led: { enabled: true, note: 9, fine_note: 9 } });
    const mode = within(screen.getByTestId('field-led.note')).getByTestId('note-conflict');
    expect(mode.textContent).toBe('Note 9: Modus-LED und Fine-LED beanspruchen dieselbe Note');
    expect(within(screen.getByTestId('field-led.fine_note')).getByTestId('note-conflict').textContent).toContain(
      'Fine-LED und Modus-LED',
    );
  });

  it('shows the conflict as soon as a draft value collides, and drops it when fixed', async () => {
    await openDevices({ ...baseConfig(), led: { enabled: true, note: 9, nipple_note: 10 } });
    expect(within(screen.getByTestId('field-led.note')).queryByTestId('note-conflict')).toBeNull();
    await fireEvent.input(input('led.nipple_note'), { target: { value: '9' } });
    expect(within(screen.getByTestId('field-led.note')).getByTestId('note-conflict').textContent).toContain(
      'Nipple-LED',
    );
    await fireEvent.input(input('led.nipple_note'), { target: { value: '10' } });
    await waitFor(() =>
      expect(within(screen.getByTestId('field-led.note')).queryByTestId('note-conflict')).toBeNull(),
    );
  });

  it('flags a note shared with the LED notes of the profile', async () => {
    const config = baseConfig();
    config.led = { enabled: true, note: 60 };
    config.profiles.midicraft.led_feedback = { protocol: 'midicraft-v2', led_notes: [60, 62] };
    await openDevices(config);
    expect(within(screen.getByTestId('field-led.note')).getByTestId('note-conflict').textContent).toContain(
      'LED-Feedback des Profils',
    );
  });

  it('shows index and palette name for every colour field without sending anything', async () => {
    const { daemon } = await openDevices({ ...baseConfig(), led: { enabled: true, screen_color: 48 } });
    expect(
      within(screen.getByTestId('field-led.screen_color')).getByTestId('color-preview').textContent,
    ).toBe('Index 48 · red');
    await fireEvent.input(input('led.screen_color'), { target: { value: '8' } });
    expect(
      within(screen.getByTestId('field-led.screen_color')).getByTestId('color-preview').textContent,
    ).toBe('Index 8 · green');
    expect(daemon.patches()).toEqual([]);
    expect(daemon.api.updateConfig).not.toHaveBeenCalled();
  });
});

describe('LED feedback per profile', () => {
  const heading = () => screen.getByRole('heading', { name: 'LED-Feedback je Geräteprofil: midicraft' });

  it('shows an undeclared profile as disabled and offers to enable it', async () => {
    const { daemon } = await openDevices();
    expect(heading()).toBeTruthy();
    expect(screen.getByTestId('absent-profile.led_feedback').textContent).toContain('kein LED-Feedback');
    expect(document.getElementById('field-profiles-midicraft-led_feedback-protocol')).toBeNull();

    await fireEvent.click(screen.getByRole('button', { name: 'LED-Feedback aktivieren' }));
    expect(screen.queryByTestId('absent-profile.led_feedback')).toBeNull();
    expect(input('profiles.midicraft.led_feedback.protocol').value).toBe('midicraft-v2');
    await save();
    await waitFor(() =>
      expect(daemon.patches()).toEqual([{ profiles: { midicraft: { led_feedback: { protocol: 'midicraft-v2' } } } }]),
    );
    expect(daemon.config().profiles.midicraft.led_feedback).toEqual({ protocol: 'midicraft-v2' });
  });

  it('edits protocol, notes and frame interval of a declared profile', async () => {
    const config = baseConfig();
    config.profiles.midicraft.led_feedback = { protocol: 'midicraft-v2' };
    const { daemon } = await openDevices(config);
    await fireEvent.change(input('profiles.midicraft.led_feedback.protocol'), { target: { value: 'asl-mk2' } });
    await fireEvent.input(input('profiles.midicraft.led_feedback.led_notes'), { target: { value: '60, 62' } });
    await fireEvent.input(input('profiles.midicraft.led_feedback.frame_interval_ms'), { target: { value: '40' } });
    expect(screen.getByText('Profilnoten: 60, 62, 64, 70, 71')).toBeTruthy();
    await save();
    await waitFor(() =>
      expect(daemon.patches()).toEqual([
        {
          profiles: {
            midicraft: { led_feedback: { protocol: 'asl-mk2', led_notes: [60, 62], frame_interval_ms: 40 } },
          },
        },
      ]),
    );
  });

  it('shows the ASL-only fields only for the asl-mk2 protocol', async () => {
    const config = baseConfig();
    config.profiles.midicraft.led_feedback = { protocol: 'midicraft-v2' };
    await openDevices(config);
    expect(input('profiles.midicraft.led_feedback.bright_level')).toBeNull();
    await fireEvent.change(input('profiles.midicraft.led_feedback.protocol'), { target: { value: 'asl-mk2' } });
    await waitFor(() => expect(input('profiles.midicraft.led_feedback.bright_level')).toBeTruthy());
  });

  it('removes the declaration with a null table patch', async () => {
    const config = baseConfig();
    config.profiles.midicraft.led_feedback = { protocol: 'asl-mk2', frame_interval_ms: 30 };
    const { daemon } = await openDevices(config);
    await fireEvent.input(input('profiles.midicraft.led_feedback.frame_interval_ms'), { target: { value: '50' } });
    await fireEvent.click(screen.getByRole('button', { name: 'LED-Feedback entfernen' }));
    expect(screen.getByTestId('absent-profile.led_feedback')).toBeTruthy();
    await save();
    await waitFor(() =>
      expect(daemon.patches()).toEqual([{ profiles: { midicraft: { led_feedback: null } } }]),
    );
    expect(daemon.config().profiles.midicraft.led_feedback).toBeUndefined();
  });

  it('takes a pending removal back when the user edits the table again', async () => {
    const config = baseConfig();
    config.profiles.midicraft.led_feedback = { protocol: 'asl-mk2' };
    const { store } = await openDevices(config);
    await fireEvent.click(screen.getByRole('button', { name: 'LED-Feedback entfernen' }));
    await fireEvent.click(screen.getByRole('button', { name: 'LED-Feedback aktivieren' }));
    await waitFor(() => expect(screen.queryByTestId('absent-profile.led_feedback')).toBeNull());
    expect(store.drafts.dirty()).toBe(false);
  });
});
