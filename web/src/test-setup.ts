import { cleanup, render } from '@testing-library/svelte';
import { afterEach, beforeEach } from 'vitest';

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
  notify.reset();
  render(Toasts);
});

afterEach(() => {
  cleanup();
  notify.reset();
  sessionStorage.clear();
  window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}`);
});
