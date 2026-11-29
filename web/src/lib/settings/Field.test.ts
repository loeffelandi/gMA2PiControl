import { fireEvent, render, screen } from '@testing-library/svelte';
import { describe, expect, it, vi } from 'vitest';

import type { FieldSpec } from '../api';
import Field from './Field.svelte';
import { schema, specOf } from './fixtures';

function setup(spec: FieldSpec, value: unknown, extra: Record<string, unknown> = {}) {
  const onchange = vi.fn();
  const path = spec.path.replace('*', 'x');
  const view = render(Field, { props: { spec, path, value, stored: value, onchange, ...extra } });
  return { onchange, path, ...view };
}

const input = (path: string) => document.getElementById(`field-${path.replaceAll('.', '-')}`)!;

describe('integer', () => {
  const spec = specOf('led.brightness');

  it('publishes the catalog bounds on the input', () => {
    const { path } = setup(spec, 127);
    const element = input(path) as HTMLInputElement;
    expect(element.min).toBe('0');
    expect(element.max).toBe('127');
    expect(element.value).toBe('127');
  });

  it('reports a value above the maximum and still hands it on', async () => {
    const { onchange, path } = setup(spec, 127);
    await fireEvent.input(input(path), { target: { value: '200' } });
    expect(onchange).toHaveBeenLastCalledWith(200);
  });

  it('shows the range message for an out-of-range value', () => {
    setup(spec, 200);
    expect(screen.getByRole('alert').textContent).toBe('muss zwischen 0 und 127 liegen');
  });

  it('shows no message at the bounds', () => {
    setup(spec, 0);
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('flags a fraction and an empty value', async () => {
    const { rerender } = setup(spec, 1.5);
    expect(screen.getByRole('alert').textContent).toBe('muss eine ganze Zahl sein');
    await rerender({ spec, path: 'led.brightness', value: '', stored: 1, onchange: vi.fn() });
    expect(screen.getByRole('alert').textContent).toBe('muss eine ganze Zahl sein');
  });

  it('accepts the off value outside the range', () => {
    setup(specOf('profiles.*.led_feedback.refresh_interval_ms'), 0);
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('rejects a value between off and the minimum', () => {
    setup(specOf('profiles.*.led_feedback.refresh_interval_ms'), 100);
    expect(screen.getByRole('alert').textContent).toContain('zwischen 200 und 60000');
  });
});

describe('number', () => {
  const spec = specOf('mapping.encoder_resolution.attribute.fine');

  it('rejects zero because the minimum is exclusive', () => {
    setup(spec, 0);
    expect(screen.getByRole('alert').textContent).toBe('muss größer als 0 sein');
  });

  it('parses a decimal', async () => {
    const { onchange, path } = setup(spec, 0.1);
    await fireEvent.input(input(path), { target: { value: '0.05' } });
    expect(onchange).toHaveBeenLastCalledWith(0.05);
  });

  it('shows the unit', () => {
    setup(specOf('mapping.encoder_acceleration.window'), 0.1);
    expect(screen.getByText('s')).toBeTruthy();
  });

  it('checks the lower bound reference', () => {
    setup(specOf('mapping.value_acceleration.fast_rate'), 2, { minRefValue: 2 });
    expect(screen.getByRole('alert').textContent).toBe('muss größer als 2 sein');
  });
});

describe('boolean', () => {
  it('toggles', async () => {
    const spec = specOf('led.enabled');
    const { onchange, path } = setup(spec, false);
    await fireEvent.click(input(path));
    expect(onchange).toHaveBeenLastCalledWith(true);
  });
});

describe('text and path', () => {
  it('turns an emptied nullable text into null', async () => {
    const spec = specOf('led.device');
    const { onchange, path } = setup(spec, 'asl');
    await fireEvent.input(input(path), { target: { value: '' } });
    expect(onchange).toHaveBeenLastCalledWith(null);
  });

  it('passes typed text on', async () => {
    const spec = specOf('web.bind');
    const { onchange, path } = setup(spec, '0.0.0.0');
    await fireEvent.input(input(path), { target: { value: '127.0.0.1' } });
    expect(onchange).toHaveBeenLastCalledWith('127.0.0.1');
  });

  it('renders a path field monospaced with a placeholder', () => {
    const spec: FieldSpec = { ...specOf('web.bind'), path: 'x.file', type: 'path', default: '' };
    setup(spec, '');
    expect((input('x.file') as HTMLInputElement).placeholder).toBe('/pfad/zur/datei');
    expect(input('x.file').classList.contains('path')).toBe(true);
  });
});

describe('enum', () => {
  const spec = specOf('feedback.off_state');

  it('offers the catalog values', () => {
    setup(spec, 'dark');
    const options = [...input('feedback.off_state').querySelectorAll('option')].map((o) => o.value);
    expect(options).toEqual(['off', 'dark']);
  });

  it('reports the chosen value', async () => {
    const { onchange, path } = setup(spec, 'dark');
    await fireEvent.change(input(path), { target: { value: 'off' } });
    expect(onchange).toHaveBeenLastCalledWith('off');
  });

  it('keeps an unknown stored value visible and flags it', () => {
    setup(spec, 'blink');
    expect(input('feedback.off_state').textContent).toContain('blink (unbekannt)');
    expect(screen.getByRole('alert')).toBeTruthy();
  });
});

describe('color-index', () => {
  const spec = specOf('led.screen_color');

  it('shows swatch, index and palette name', () => {
    setup(spec, 48, { colorNames: schema.color_names });
    expect(screen.getByTestId('color-preview').textContent).toBe('Index 48 · red');
    expect(screen.getByTestId('color-swatch').getAttribute('style')).toContain('rgb(255, 0, 0)');
  });

  it('shows only the index for an unnamed colour', () => {
    setup(spec, 121, { colorNames: schema.color_names });
    expect(screen.getByTestId('color-preview').textContent).toBe('Index 121');
  });

  it('writes the index of a picked name', async () => {
    const { onchange } = setup(spec, 8, { colorNames: schema.color_names });
    await fireEvent.change(screen.getByLabelText('Benannte Farbe'), { target: { value: 'red' } });
    expect(onchange).toHaveBeenLastCalledWith(48);
  });

  it('flags an index above 127 and shows no preview', () => {
    setup(spec, 128, { colorNames: schema.color_names });
    expect(screen.getByRole('alert').textContent).toBe('muss zwischen 0 und 127 liegen');
    expect(screen.queryByTestId('color-preview')).toBeNull();
  });
});

describe('control-ref', () => {
  const spec = specOf('led.fine_control');
  const controls = [
    { id: 'asl_button_2', label: 'asl_button_2' },
    { id: 'fix', label: 'fix' },
  ];

  it('offers auto, none and the controls', () => {
    setup(spec, 'auto', { controls });
    const options = [...input('led.fine_control').querySelectorAll('option')].map((o) => o.value);
    expect(options).toEqual(['auto', 'none', 'asl_button_2', 'fix']);
  });

  it('names the control auto resolves to', () => {
    setup(spec, 'auto', { controls, resolved: 'asl_button_2' });
    expect(screen.getByTestId('auto-control').textContent).toBe('automatisch: asl_button_2');
  });

  it('says so when auto finds no control', () => {
    setup(spec, 'auto', { controls, resolved: null });
    expect(screen.getByTestId('auto-control').textContent).toBe('automatisch: aus (kein Control gefunden)');
  });

  it('shows no auto text for a named control', () => {
    setup(spec, 'fix', { controls, resolved: 'asl_button_2' });
    expect(screen.queryByTestId('auto-control')).toBeNull();
  });

  it('reports the chosen control', async () => {
    const { onchange, path } = setup(spec, 'auto', { controls });
    await fireEvent.change(input(path), { target: { value: 'fix' } });
    expect(onchange).toHaveBeenLastCalledWith('fix');
  });

  it('flags a control that no longer exists', () => {
    setup(spec, 'gone', { controls, strictControls: true });
    expect(screen.getByRole('alert').textContent).toBe('unbekanntes Control „gone“');
  });

  it('says so when the named control is unknown to the connected devices, without blocking', () => {
    setup(spec, 'elsewhere', { controls });
    expect(screen.getByTestId('unknown-control').textContent).toContain('„elsewhere“');
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('offers "nicht gesetzt" for a nullable modifier and sends null', async () => {
    const modifier = specOf('mapping.encoder_resolution.modifiers.cycle');
    const { onchange, path } = setup(modifier, 'asl_button_2', { controls });
    await fireEvent.change(input(path), { target: { value: '' } });
    expect(onchange).toHaveBeenLastCalledWith(null);
  });
});

describe('note and note-list', () => {
  it('shows who else owns the note', () => {
    setup(specOf('led.fine_note'), 9, { noteConflict: 'Note 9 gehört auch der Modus-LED' });
    expect(screen.getByTestId('note-conflict').textContent).toBe('Note 9 gehört auch der Modus-LED');
  });

  it('flags a note outside 1 to 127', () => {
    setup(specOf('led.note'), 0);
    expect(screen.getByRole('alert').textContent).toBe('muss zwischen 1 und 127 liegen');
  });

  it('parses a list of notes', async () => {
    const spec = specOf('profiles.*.led_feedback.led_notes');
    const { onchange, path } = setup(spec, [9]);
    await fireEvent.input(input(path), { target: { value: '9, 10 11' } });
    expect(onchange).toHaveBeenLastCalledWith([9, 10, 11]);
  });

  it('turns an empty list into null for a nullable field', async () => {
    const spec = specOf('profiles.*.led_feedback.led_notes');
    const { onchange, path } = setup(spec, [9]);
    await fireEvent.input(input(path), { target: { value: '' } });
    expect(onchange).toHaveBeenLastCalledWith(null);
  });

  it('flags a duplicate note', () => {
    setup(specOf('profiles.*.led_feedback.led_notes'), [9, 9]);
    expect(screen.getByRole('alert').textContent).toBe('Note 9 ist doppelt');
  });

  it('shows the notes of the profile', () => {
    setup(specOf('profiles.*.led_feedback.led_notes'), [9], { availableNotes: [9, 10, 11] });
    expect(screen.getByText('Profilnoten: 9, 10, 11')).toBeTruthy();
  });
});

describe('unknown type', () => {
  it('is rendered read-only', () => {
    const spec: FieldSpec = { ...specOf('led.note'), path: 'x.future', type: 'matrix-picker' };
    setup(spec, [1, 2]);
    expect(screen.getByTestId('readonly-field').textContent).toContain('[1,2]');
    expect(document.querySelector('input')).toBeNull();
  });
});

describe('field chrome', () => {
  it('flags a restart-required field', () => {
    setup(specOf('web.port'), 8080);
    expect(screen.getByText('Neustart')).toBeTruthy();
  });

  it('shows help text on request and the backend error over the local check', async () => {
    setup(specOf('led.note'), 9, { error: 'Note 9 an asl ist zugleich LED-Feedback-Ziel' });
    expect(screen.queryByText(specOf('led.note').help)).toBeNull();
    const toggle = screen.getByRole('button', { name: /^Hilfe zu/ });
    expect(toggle.getAttribute('aria-expanded')).toBe('false');
    await fireEvent.click(toggle);
    expect(toggle.getAttribute('aria-expanded')).toBe('true');
    expect(screen.getByText(specOf('led.note').help)).toBeTruthy();
    expect(screen.getByRole('alert').textContent).toBe('Note 9 an asl ist zugleich LED-Feedback-Ziel');
  });

  it('offers a reset only away from the default', async () => {
    const onreset = vi.fn();
    const spec = specOf('led.brightness');
    const { unmount } = setup(spec, 127, { onreset });
    expect(screen.queryByRole('button', { name: /zurücksetzen/ })).toBeNull();
    unmount();
    setup(spec, 100, { onreset });
    await fireEvent.click(screen.getByRole('button', { name: /zurücksetzen/ }));
    expect(onreset).toHaveBeenCalledOnce();
  });

  it('marks a changed field', () => {
    const spec = specOf('led.note');
    render(Field, { props: { spec, path: 'led.note', value: 12, stored: 9, onchange: vi.fn() } });
    expect(screen.getByTestId('field-led.note').getAttribute('data-dirty')).toBe('true');
  });
});

describe('inactive field', () => {
  it('stays editable but is marked as without effect', async () => {
    const spec = specOf('led.brightness');
    const { onchange, path } = setup(spec, 100, { inactive: true });
    expect(screen.getByText('ohne Wirkung')).toBeTruthy();
    await fireEvent.input(input(path), { target: { value: '90' } });
    expect(onchange).toHaveBeenLastCalledWith(90);
  });

  it('does not reject an unknown control unless asked to', () => {
    setup(specOf('led.fine_control'), 'elsewhere', { controls: [{ id: 'fix', label: 'fix' }] });
    expect(screen.queryByRole('alert')).toBeNull();
  });
});
