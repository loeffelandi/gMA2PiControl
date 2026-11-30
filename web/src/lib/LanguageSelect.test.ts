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

    const trigger = screen.getByRole('button', { name: 'Sprache' });
    expect(trigger.textContent).toContain('Deutsch');
    expect(document.documentElement.lang).toBe('de');

    await fireEvent.click(trigger);
    expect(screen.getByRole('menuitemradio', { name: 'Deutsch' })).toBeTruthy();
    await fireEvent.click(screen.getByRole('menuitemradio', { name: 'English' }));

    expect(document.documentElement.lang).toBe('en');
    expect(screen.getByRole('button', { name: 'Language' }).textContent).toContain('English');
    expect(screen.queryByRole('menu')).toBeNull();
    expect(t('LED-Ausgabe')).toBe('LED output');
    expect(t('Foyer')).toBe('Foyer');

    setLanguage('de');
    expect(t('LED-Ausgabe')).toBe('LED-Ausgabe');
    expect(t('Netzwerk')).toBe('Netzwerk');
    expect(t('Abmelden')).toBe('Abmelden');
  });
});
