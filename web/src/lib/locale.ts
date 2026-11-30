/** Active UI language. Stored choice wins, then the browser list, then German. */

export const LANGUAGE_KEY = 'ui.language';

export type Language = 'de' | 'en';

const SUPPORTED: readonly Language[] = ['de', 'en'];

/** Primary subtag of a language tag (`en-GB` → `en`). Empty when the tag is blank. */
export function languagePrimary(tag: string): string {
  const primary = tag.trim().toLowerCase().split('-')[0] ?? '';
  return primary;
}

/** `de` or `en` when the tag's primary subtag is one of them. */
export function supportedLanguage(tag: string): Language | null {
  const primary = languagePrimary(tag);
  return SUPPORTED.find((language) => language === primary) ?? null;
}

/**
 * Resolve the UI language.
 *
 * `stored` is the raw `ui.language` value (missing or unsupported is ignored).
 * `browserLanguages` is the browser list in preference order.
 */
export function resolveLanguage(
  stored: string | null | undefined,
  browserLanguages: readonly string[],
): Language {
  if (stored) {
    const saved = supportedLanguage(stored);
    if (saved) return saved;
  }
  for (const tag of browserLanguages) {
    const match = supportedLanguage(tag);
    if (match) return match;
  }
  return 'de';
}
