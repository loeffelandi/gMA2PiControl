import { describe, expect, it } from 'vitest';

import { LANGUAGE_KEY, resolveLanguage } from './locale';

describe('resolveLanguage', () => {
  it('follows an English browser when nothing is stored', () => {
    expect(resolveLanguage(null, ['en-GB', 'en'])).toBe('en');
  });

  it('prefers German when it is listed before English', () => {
    expect(resolveLanguage(undefined, ['de-AT', 'en-US'])).toBe('de');
  });

  it('falls back to German when the browser lists no supported language', () => {
    expect(resolveLanguage(null, ['fr', 'it'])).toBe('de');
  });

  it('lets a stored choice override the browser', () => {
    expect(resolveLanguage('en', ['de-DE', 'de'])).toBe('en');
  });

  it('ignores a stored value that is not a supported language', () => {
    expect(resolveLanguage('fr', ['en'])).toBe('en');
  });

  it('keeps German while the test setup pins the stored choice, even on an English browser', () => {
    expect(localStorage.getItem(LANGUAGE_KEY)).toBe('de');
    expect(resolveLanguage(localStorage.getItem(LANGUAGE_KEY), ['en-US'])).toBe('de');
  });
});
