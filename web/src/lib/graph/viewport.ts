import type { Attachment } from 'svelte/attachments';

/** Below this width the panes stack and the page scrolls; no fixed height then. */
const STACKED = 820;
const MIN_HEIGHT = 420;
const BOTTOM_GAP = 16;

/**
 * Sets `--canvas-height` on the element so the canvas reaches down to the
 * bottom of the window, whatever sits above it (banners, hints, toolbars).
 */
export const fillViewport: Attachment<HTMLElement> = (element) => {
  const update = (): void => {
    if (window.innerWidth <= STACKED) {
      element.style.removeProperty('--canvas-height');
      return;
    }
    const top = element.getBoundingClientRect().top + window.scrollY;
    const height = Math.max(MIN_HEIGHT, window.innerHeight - top - BOTTOM_GAP);
    element.style.setProperty('--canvas-height', `${Math.round(height)}px`);
  };
  update();
  window.addEventListener('resize', update);
  const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(update);
  observer?.observe(document.body);
  return () => {
    window.removeEventListener('resize', update);
    observer?.disconnect();
  };
};
