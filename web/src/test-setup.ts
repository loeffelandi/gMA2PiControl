import { cleanup, render } from '@testing-library/svelte';
import { afterEach, beforeEach } from 'vitest';

import { LANGUAGE_KEY } from './lib/locale';
import { applyStored } from './lib/locale.svelte';
import Toasts from './lib/Toasts.svelte';
import { notify } from './lib/notify.svelte';

// jsdom has no PointerEvent; the wiring editor reads `button` and the coordinates from it.
if (typeof window.PointerEvent === 'undefined') {
  class PointerEventPolyfill extends MouseEvent {
    readonly pointerId: number;
    readonly pointerType: string;

    constructor(type: string, init: PointerEventInit = {}) {
      super(type, init);
      this.pointerId = init.pointerId ?? 1;
      this.pointerType = init.pointerType ?? 'mouse';
    }
  }
  window.PointerEvent = PointerEventPolyfill as unknown as typeof PointerEvent;
}

beforeEach(() => {
  // jsdom reports en-US. Pin German so existing assertions keep their wording.
  localStorage.setItem(LANGUAGE_KEY, 'de');
  applyStored();
  notify.reset();
  render(Toasts);
});

afterEach(() => {
  cleanup();
  notify.reset();
  localStorage.removeItem(LANGUAGE_KEY);
  applyStored();
  sessionStorage.clear();
  window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}`);
});
