/**
 * How a control gets selected, on the surface and in the list alike.
 *
 * - click: select exactly this control;
 * - Shift/Ctrl/Cmd-click: add it (or take it out again) in click order;
 * - right-click: select it without the browser's context menu;
 * - long press (touch, no right button): select it as well.
 *
 * One attachment serves both views, so a row of the list behaves exactly like a
 * cell of the surface.  A child marked `data-select-ignore` (the pick checkbox)
 * keeps its own clicks: they neither select nor start a long press.
 */

import type { Attachment } from 'svelte/attachments';

export interface SelectGestureOptions {
  /** Control the element stands for; `null` leaves the element inert. */
  control: string | null;
  /** False while something else (a learn session) owns the controls. */
  enabled: boolean;
  /** `extend` is true for Shift/Ctrl/Cmd-click, `context` for right-click and long press. */
  onSelect: (control: string, how: { extend: boolean; context: boolean }) => void;
}

/** Press duration that counts as a long press. */
export const LONG_PRESS_MS = 500;
/** Attribute of a child whose events the gesture leaves alone. */
export const IGNORE_ATTRIBUTE = 'data-select-ignore';
/** Pointer travel that turns a press into a drag or scroll. */
const MOVE_TOLERANCE = 10;

export function selectGesture(read: () => SelectGestureOptions): Attachment<HTMLElement> {
  return (node) => {
    let timer: ReturnType<typeof setTimeout> | null = null;
    let startX = 0;
    let startY = 0;
    // The click that ends a long press must not select a second time.
    let swallowClick = false;

    const options = (): SelectGestureOptions | null => {
      const current = read();
      return current.control !== null && current.enabled ? current : null;
    };

    const ignored = (event: Event): boolean =>
      event.target instanceof Element && event.target.closest(`[${IGNORE_ATTRIBUTE}]`) !== null;

    const cancelTimer = (): void => {
      if (timer !== null) clearTimeout(timer);
      timer = null;
    };

    const onClick = (event: MouseEvent): void => {
      if (ignored(event)) return;
      if (swallowClick) {
        swallowClick = false;
        return;
      }
      const current = options();
      if (!current?.control) return;
      current.onSelect(current.control, {
        extend: event.shiftKey || event.ctrlKey || event.metaKey,
        context: false,
      });
    };

    const onContextMenu = (event: MouseEvent): void => {
      if (ignored(event)) return;
      const current = options();
      if (!current?.control) return;
      // No browser menu, whatever started it: right button, long touch, keyboard key.
      event.preventDefault();
      cancelTimer();
      // A long press already selected; the menu event that follows is the same gesture.
      if (swallowClick) return;
      current.onSelect(current.control, { extend: false, context: true });
    };

    const onPointerDown = (event: PointerEvent): void => {
      if (event.button !== 0 || ignored(event) || !options()) return;
      startX = event.clientX;
      startY = event.clientY;
      swallowClick = false;
      cancelTimer();
      timer = setTimeout(() => {
        timer = null;
        const current = options();
        if (!current?.control) return;
        swallowClick = true;
        current.onSelect(current.control, { extend: false, context: true });
      }, LONG_PRESS_MS);
    };

    const onPointerMove = (event: PointerEvent): void => {
      if (timer === null) return;
      if (Math.hypot(event.clientX - startX, event.clientY - startY) > MOVE_TOLERANCE) cancelTimer();
    };

    const onPointerEnd = (): void => {
      cancelTimer();
    };

    // Without a click after the long press (finger lifted elsewhere) the flag must not linger.
    const onPointerUp = (): void => {
      cancelTimer();
      if (swallowClick) setTimeout(() => (swallowClick = false), 100);
    };

    node.addEventListener('click', onClick);
    node.addEventListener('contextmenu', onContextMenu);
    node.addEventListener('pointerdown', onPointerDown);
    node.addEventListener('pointermove', onPointerMove);
    node.addEventListener('pointerup', onPointerUp);
    node.addEventListener('pointercancel', onPointerEnd);
    node.addEventListener('pointerleave', onPointerEnd);
    return () => {
      cancelTimer();
      node.removeEventListener('click', onClick);
      node.removeEventListener('contextmenu', onContextMenu);
      node.removeEventListener('pointerdown', onPointerDown);
      node.removeEventListener('pointermove', onPointerMove);
      node.removeEventListener('pointerup', onPointerUp);
      node.removeEventListener('pointercancel', onPointerEnd);
      node.removeEventListener('pointerleave', onPointerEnd);
    };
  };
}
