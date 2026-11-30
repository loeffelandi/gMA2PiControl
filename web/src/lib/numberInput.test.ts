import { afterEach, describe, expect, it } from 'vitest';

import { guardNumberInputs } from './numberInput';

describe('guardNumberInputs', () => {
  const stops: (() => void)[] = [];

  afterEach(() => {
    for (const stop of stops) stop();
    stops.length = 0;
    document.body.replaceChildren();
  });

  it('does not step a focused number field when the wheel moves', () => {
    stops.push(guardNumberInputs());
    const input = document.createElement('input');
    input.type = 'number';
    input.value = '8000';
    document.body.append(input);
    input.focus();

    const event = new WheelEvent('wheel', { deltaY: 120, bubbles: true, cancelable: true });
    input.dispatchEvent(event);

    expect(event.defaultPrevented).toBe(true);
    expect(input.value).toBe('8000');
    expect(document.activeElement).not.toBe(input);
  });

  it('leaves the wheel alone when the number field is not focused', () => {
    stops.push(guardNumberInputs());
    const input = document.createElement('input');
    input.type = 'number';
    input.value = '8000';
    document.body.append(input);

    const event = new WheelEvent('wheel', { deltaY: 120, bubbles: true, cancelable: true });
    input.dispatchEvent(event);

    expect(event.defaultPrevented).toBe(false);
    expect(input.value).toBe('8000');
  });
});
