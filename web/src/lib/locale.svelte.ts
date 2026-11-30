/** Active language for the interface. Reads and writes `ui.language`. */

import { SvelteSet } from 'svelte/reactivity';

import { english } from './messages';
import { LANGUAGE_KEY, resolveLanguage, type Language } from './locale';

let current = $state<Language>('de');
const languageListeners = new SvelteSet<() => void>();

/** Run after the user picks a language. Used to reload language-bearing payloads. */
export function onLanguageChange(listener: () => void): () => void {
  languageListeners.add(listener);
  return () => languageListeners.delete(listener);
}

function browserLanguages(): readonly string[] {
  if (typeof navigator === 'undefined') return [];
  const list = navigator.languages;
  if (list && list.length > 0) return list;
  return navigator.language ? [navigator.language] : [];
}

function storedLanguage(): string | null {
  if (typeof localStorage === 'undefined') return null;
  return localStorage.getItem(LANGUAGE_KEY);
}

/** Apply the stored choice, or the browser list when nothing valid is stored. */
export function applyStored(): void {
  current = resolveLanguage(storedLanguage(), browserLanguages());
  if (typeof document !== 'undefined') {
    document.documentElement.lang = current;
  }
}

export function language(): Language {
  return current;
}

export function setLanguage(next: Language): void {
  localStorage.setItem(LANGUAGE_KEY, next);
  current = next;
  document.documentElement.lang = next;
  for (const listener of languageListeners) listener();
}

/** Product text. `german` is the sentence shown when the language is German. */
export function t(german: string): string {
  if (current !== 'en') return german;
  return english[german] ?? german;
}

/** Same as `t`, with `{name}` placeholders filled from `values`. */
export function tFill(german: string, values: Record<string, string | number>): string {
  return t(german).replace(/\{(\w+)\}/g, (_match, key: string) =>
    key in values ? String(values[key]) : `{${key}}`,
  );
}

applyStored();
