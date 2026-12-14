import { fireEvent, render, screen } from '@testing-library/svelte';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import DeviceSurface from './DeviceSurface.svelte';
import type { DeviceLayout } from './api';
import { LONG_PRESS_MS } from './selectGesture';

const layout: DeviceLayout = {
  profile: 'cherry-g86',
  columns: 4,
  rows: [
    {
      cells: [
        { label: 'Pause', control: 'pause_big', col_span: 2, row_span: 2, color: 'green', row: 1, col: 1 },
        { label: 'Frei', control: null, col_span: 1, row_span: 1, color: null, row: 1, col: 3 },
        { label: 'Fix', control: 'fix', col_span: 1, row_span: 1, color: 'red', row: 1, col: 4 },
      ],
    },
  ],
};

describe('DeviceSurface', () => {
  it('renders spans, colours and assignment labels', () => {
    render(DeviceSurface, {
      props: {
        layout,
        assignments: { pause_big: 'Exec 1 Fader', fix: 'GO' },
      },
    });

    const pause = screen.getByText('Pause').closest('button')!;
    const slot = pause.parentElement as HTMLElement;
    // jsdom 31 folds the two longhands into grid-area on the style attribute.
    // The CSSOM longhands stay what the component set.
    expect(slot.style.gridColumn).toBe('1 / span 2');
    expect(slot.style.gridRow).toBe('1 / span 2');
    expect(pause.getAttribute('style')).toContain('rgb(126, 203, 138)');
    expect(screen.getByText('Exec 1 Fader')).toBeTruthy();
    expect(screen.getByText('GO')).toBeTruthy();
  });

  it('selects only cells that reference a control', async () => {
    const onSelect = vi.fn();
    render(DeviceSurface, { props: { layout, onSelect } });

    await fireEvent.click(screen.getByText('Fix'));
    expect(onSelect).toHaveBeenCalledWith('fix', { extend: false, context: false });

    await fireEvent.click(screen.getByText('Frei'));
    expect(onSelect).toHaveBeenCalledTimes(1);
  });

  it('marks selected controls', () => {
    render(DeviceSurface, { props: { layout, selected: ['fix'] } });
    expect(screen.getByText('Fix').closest('button')!.classList.contains('selected')).toBe(true);
  });

  it('highlights the active learn control and locks editing', async () => {
    const onSelect = vi.fn();
    render(DeviceSurface, {
      props: {
        layout,
        activeControl: 'fix',
        activeKind: 'button',
        interactive: false,
        onSelect,
      },
    });

    const fix = screen.getByText('Fix').closest('button')!;
    expect(fix.classList.contains('active')).toBe(true);
    expect(screen.getByText('● Drücken')).toBeTruthy();

    await fireEvent.click(screen.getByText('Fix'));
    expect(onSelect).not.toHaveBeenCalled();
  });

  it('uses light text on black keycaps and respects reduced motion + selector escaping', () => {
    const specialLayout: DeviceLayout = {
      profile: 'custom',
      columns: 2,
      rows: [
        {
          cells: [
            {
              label: 'Black Key',
              control: 'ctrl"quote\\1',
              col_span: 1,
              row_span: 1,
              color: 'black',
              row: 1,
              col: 1,
            },
            {
              label: 'White Key',
              control: 'encoder.1',
              col_span: 1,
              row_span: 1,
              color: 'white',
              row: 1,
              col: 2,
            },
          ],
        },
      ],
    };

    const scrollSpy = vi.fn();
    HTMLElement.prototype.scrollIntoView = scrollSpy;
    const matchMediaOrig = window.matchMedia;
    window.matchMedia = vi.fn().mockReturnValue({ matches: true });

    try {
      render(DeviceSurface, {
        props: {
          layout: specialLayout,
          activeControl: 'ctrl"quote\\1',
        },
      });

      const blackBtn = screen.getByText('Black Key').closest('button')!;
      const whiteBtn = screen.getByText('White Key').closest('button')!;
      expect(blackBtn.getAttribute('style')).toContain('color: var(--text)');
      expect(whiteBtn.getAttribute('style')).toContain('color: var(--on-accent)');
      expect(scrollSpy).toHaveBeenCalledWith({
        block: 'nearest',
        inline: 'nearest',
        behavior: 'auto',
      });
    } finally {
      window.matchMedia = matchMediaOrig;
    }
  });
});


describe('DeviceSurface confirmed assignments', () => {
  it('shows a checkmark when the assignment equals the printed label', () => {
    render(DeviceSurface, {
      props: { layout, assignments: { fix: 'FIX' } },
    });
    expect(screen.getByText('✓')).toBeTruthy();
  });

  it('shows a checkmark for a modifier whose hardkey matches the label', () => {
    const maLayout: DeviceLayout = {
      ...layout,
      columns: 1,
      rows: [
        {
          cells: [
            { label: 'MA', control: 'ma', col_span: 1, row_span: 1, color: 'white', row: 1, col: 1 },
          ],
        },
      ],
    };
    render(DeviceSurface, {
      props: { layout: maLayout, assignments: { ma: 'Modifier MA' } },
    });
    expect(screen.getByText('✓')).toBeTruthy();
  });

  it('keeps the text for a modifier with a different hardkey', () => {
    const maLayout: DeviceLayout = {
      ...layout,
      columns: 1,
      rows: [
        {
          cells: [
            { label: 'MA', control: 'ma', col_span: 1, row_span: 1, color: 'white', row: 1, col: 1 },
          ],
        },
      ],
    };
    render(DeviceSurface, {
      props: { layout: maLayout, assignments: { ma: 'Modifier FINE' } },
    });
    expect(screen.getByText('Modifier FINE')).toBeTruthy();
  });
});


describe('DeviceSurface selection gestures', () => {
  function cell(): HTMLElement {
    return screen.getByText('Fix').closest('button')!;
  }

  it('reports a plain click as a single selection', async () => {
    const onSelect = vi.fn();
    render(DeviceSurface, { props: { layout, onSelect } });
    await fireEvent.click(cell());
    expect(onSelect).toHaveBeenCalledWith('fix', { extend: false, context: false });
  });

  it.each([
    ['shift', { shiftKey: true }],
    ['ctrl', { ctrlKey: true }],
    ['cmd', { metaKey: true }],
  ])('reports %s-click as an extension', async (_name, modifier) => {
    const onSelect = vi.fn();
    render(DeviceSurface, { props: { layout, onSelect } });
    await fireEvent.click(cell(), modifier);
    expect(onSelect).toHaveBeenCalledWith('fix', { extend: true, context: false });
  });

  it('selects on right-click and keeps the browser menu away', async () => {
    const onSelect = vi.fn();
    render(DeviceSurface, { props: { layout, onSelect } });
    const event = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, button: 2 });
    cell().dispatchEvent(event);
    expect(event.defaultPrevented).toBe(true);
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect).toHaveBeenCalledWith('fix', { extend: false, context: true });
  });

  it('leaves the context menu of a free cell alone', () => {
    const onSelect = vi.fn();
    render(DeviceSurface, { props: { layout, onSelect } });
    const event = new MouseEvent('contextmenu', { bubbles: true, cancelable: true, button: 2 });
    screen.getByText('Frei').closest('button')!.dispatchEvent(event);
    expect(onSelect).not.toHaveBeenCalled();
  });

  describe('long press', () => {
    beforeEach(() => {
      vi.useFakeTimers();
    });
    afterEach(() => {
      vi.useRealTimers();
    });

    function press(target: HTMLElement, type: string, init: PointerEventInit = {}): void {
      target.dispatchEvent(
        new MouseEvent(type, { bubbles: true, cancelable: true, button: 0, ...init }),
      );
    }

    it('selects after the long-press time, and the click that ends it does not select twice', () => {
      const onSelect = vi.fn();
      render(DeviceSurface, { props: { layout, onSelect } });
      press(cell(), 'pointerdown');
      vi.advanceTimersByTime(LONG_PRESS_MS - 50);
      expect(onSelect).not.toHaveBeenCalled();
      vi.advanceTimersByTime(60);
      expect(onSelect).toHaveBeenCalledWith('fix', { extend: false, context: true });
      press(cell(), 'pointerup');
      cell().click();
      expect(onSelect).toHaveBeenCalledTimes(1);
    });

    it('does not select a short press by itself', () => {
      const onSelect = vi.fn();
      render(DeviceSurface, { props: { layout, onSelect } });
      press(cell(), 'pointerdown');
      vi.advanceTimersByTime(200);
      press(cell(), 'pointerup');
      vi.advanceTimersByTime(LONG_PRESS_MS);
      expect(onSelect).not.toHaveBeenCalled();
    });

    it('gives up when the finger moves away (a scroll)', () => {
      const onSelect = vi.fn();
      render(DeviceSurface, { props: { layout, onSelect } });
      press(cell(), 'pointerdown', { clientX: 10, clientY: 10 });
      press(cell(), 'pointermove', { clientX: 10, clientY: 60 });
      vi.advanceTimersByTime(LONG_PRESS_MS * 2);
      expect(onSelect).not.toHaveBeenCalled();
    });

    it('ignores the long press while the surface is locked', () => {
      const onSelect = vi.fn();
      render(DeviceSurface, { props: { layout, onSelect, interactive: false } });
      press(cell(), 'pointerdown');
      vi.advanceTimersByTime(LONG_PRESS_MS * 2);
      expect(onSelect).not.toHaveBeenCalled();
    });
  });
});

describe('DeviceSurface pick checkboxes', () => {
  const box = (control: string) => screen.getByLabelText(`${control} mitnehmen`) as HTMLInputElement;

  it('offers a checkbox only on cells that reference a control, outside the button', () => {
    render(DeviceSurface, { props: { layout, onToggle: vi.fn() } });
    expect(screen.getAllByTestId('pick-cell')).toHaveLength(2);
    expect(screen.queryByLabelText('null mitnehmen')).toBeNull();
    expect(box('fix').closest('button')).toBeNull();
    // the button keeps the control id; the checkbox does not duplicate it
    expect(document.querySelectorAll('[data-control="fix"]')).toHaveLength(1);
  });

  it('toggles without selecting the cell', async () => {
    const onSelect = vi.fn();
    const onToggle = vi.fn();
    render(DeviceSurface, { props: { layout, onSelect, onToggle } });

    await fireEvent.click(box('fix'));
    expect(onToggle).toHaveBeenCalledWith('fix');
    expect(onSelect).not.toHaveBeenCalled();
  });

  it('shows the picked controls as checked', () => {
    render(DeviceSurface, {
      props: { layout, selected: ['fix', 'pause_big'], picked: ['pause_big'], onToggle: vi.fn() },
    });
    expect(box('pause_big').checked).toBe(true);
    expect(box('fix').checked).toBe(false);
  });

  it('puts the box back when the page holds the change back', async () => {
    render(DeviceSurface, { props: { layout, picked: [], onToggle: vi.fn() } });
    await fireEvent.click(box('fix'));
    await vi.waitFor(() => expect(box('fix').checked).toBe(false));
  });

  it('is disabled while the surface is not interactive', () => {
    render(DeviceSurface, { props: { layout, interactive: false, onToggle: vi.fn() } });
    expect(box('fix').disabled).toBe(true);
  });

  it('has no checkboxes without an onToggle handler', () => {
    render(DeviceSurface, { props: { layout } });
    expect(screen.queryAllByTestId('pick-cell')).toHaveLength(0);
  });
});
