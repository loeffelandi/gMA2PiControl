import { fireEvent, render, screen } from '@testing-library/svelte';
import { describe, expect, it } from 'vitest';

import LanguageSelect from './LanguageSelect.svelte';
import { english, german } from './messages';
import { setLanguage, t } from './locale.svelte';

describe('message catalogs', () => {
  it('gives every German key an English sentence and the reverse', () => {
    expect(Object.keys(german).sort()).toEqual(Object.keys(english).sort());
    for (const [key, sentence] of Object.entries(english)) {
      expect(key.length).toBeGreaterThan(0);
      expect(sentence.length).toBeGreaterThan(0);
      expect(german[key]).toBe(key);
    }
  });
});

describe('LanguageSelect', () => {
  it('keeps the option names and switches the document language immediately', async () => {
    render(LanguageSelect);

    const select = screen.getByRole('combobox', { name: 'Sprache' }) as HTMLSelectElement;
    expect(screen.getByRole('option', { name: 'Deutsch' })).toBeTruthy();
    expect(screen.getByRole('option', { name: 'English' })).toBeTruthy();
    expect(select.value).toBe('de');
    expect(document.documentElement.lang).toBe('de');

    await fireEvent.change(select, { target: { value: 'en' } });

    expect(document.documentElement.lang).toBe('en');
    expect(screen.getByRole('combobox', { name: 'Language' })).toBeTruthy();
    expect(screen.getByRole('option', { name: 'Deutsch' })).toBeTruthy();
    expect(screen.getByRole('option', { name: 'English' })).toBeTruthy();
    expect(t('LED-Ausgabe')).toBe('LED output');
    expect(t('Foyer')).toBe('Foyer');

    setLanguage('de');
    expect(t('LED-Ausgabe')).toBe('LED-Ausgabe');
    expect(t('Netzwerk')).toBe('Netzwerk');
    expect(t('Abmelden')).toBe('Abmelden');
  });
});
