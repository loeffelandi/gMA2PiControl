/**
 * Text a user is typing into a numeric field.
 *
 * The raw text stays on screen while the user types, so a half-typed number is
 * not rewritten under the cursor.  Once the value changes for any other reason
 * (discard, reset, reload) the text is dropped and the field shows the value.
 */

import { untrack } from 'svelte';

import { equalValues } from '../draft';

export interface Typed {
  readonly text: string | null;
  /** Remember the text and the value it was turned into. */
  typed(text: string, value: unknown): void;
  /** Leave editing: show the value again. */
  settle(): void;
}

export function typedText(read: () => unknown): Typed {
  let text = $state<string | null>(null);
  let emitted: { value: unknown } | null = null;

  $effect.pre(() => {
    const current = read();
    untrack(() => {
      if (text !== null && !(emitted && equalValues(current, emitted.value))) {
        text = null;
        emitted = null;
      }
    });
  });

  return {
    get text() {
      return text;
    },
    typed(next, value) {
      text = next;
      emitted = { value };
    },
    settle() {
      text = null;
      emitted = null;
    },
  };
}
