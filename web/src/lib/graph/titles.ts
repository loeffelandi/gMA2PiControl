/** Graph titles stored in the configuration stay German product text when they
 * are still the default or a copy. The screen translates those two shapes;
 * any other title is the user's own wording.
 */

import { t, tFill } from '../locale.svelte';

export function displayGraphTitle(title: string): string {
  if (title === 'Neuer Graph') return t('Neuer Graph');
  const copied = /^(.*) \(Kopie\)$/.exec(title);
  if (!copied) return title;
  return tFill('{title} (Kopie)', { title: displayGraphTitle(copied[1]) });
}
