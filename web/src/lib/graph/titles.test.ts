import { describe, expect, it } from 'vitest';

import { setLanguage } from '../locale.svelte';
import { displayGraphTitle } from './titles';

describe('displayGraphTitle', () => {
  it('translates the default title and a copy, and leaves a user title', () => {
    expect(displayGraphTitle('Neuer Graph')).toBe('Neuer Graph');
    expect(displayGraphTitle('Foyer')).toBe('Foyer');
    expect(displayGraphTitle('Foyer (Kopie)')).toBe('Foyer (Kopie)');
    setLanguage('en');
    try {
      expect(displayGraphTitle('Neuer Graph')).toBe('New graph');
      expect(displayGraphTitle('Foyer')).toBe('Foyer');
      expect(displayGraphTitle('Neuer Graph (Kopie)')).toBe('New graph (copy)');
    } finally {
      setLanguage('de');
    }
  });
});
