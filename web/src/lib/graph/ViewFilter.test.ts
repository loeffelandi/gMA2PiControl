import { fireEvent, render, screen, within } from '@testing-library/svelte';
import type { ComponentProps } from 'svelte';
import { describe, expect, it, vi } from 'vitest';

import ViewFilter from './ViewFilter.svelte';

type Props = ComponentProps<typeof ViewFilter>;

const devices = [
  { name: 'midicraft', color: '#6cbb89' },
  { name: 'faderbox', color: '#e7cb84' },
];

const functions: Props['functions'] = [
  { id: 'bank1.fade', name: 'Fade', group: 'Bank wählen' },
  { id: 'solo', name: 'Solo', group: null },
  { id: 'bank1.flash', name: 'Flash', group: 'Bank wählen' },
  { id: 'bank1.go', name: 'Go', group: 'Bank wählen' },
];

function makeProps(overrides: Partial<Props> = {}): Props {
  return {
    devices,
    selectedDevices: [],
    functions,
    selectedFunctions: [],
    active: false,
    onToggleDevice: vi.fn(),
    onClearDevices: vi.fn(),
    onToggleFunction: vi.fn(),
    onToggleGroup: vi.fn(),
    onClearFunctions: vi.fn(),
    ...overrides,
  };
}

const deviceGroup = () => screen.getByTestId('wiring-device-filter');
const toggleButton = () => screen.getByRole('button', { name: /Funktionen/ });

async function openFunctionPanel() {
  await fireEvent.click(toggleButton());
  return screen.getByTestId('wiring-function-filter');
}

describe('ViewFilter device chips', () => {
  it('renders no device chips when there are no devices', () => {
    render(ViewFilter, { props: makeProps({ devices: [] }) });
    expect(screen.queryByTestId('wiring-device-filter')).toBeNull();
  });

  it('presses "Alle" only when no device is selected', () => {
    const { unmount } = render(ViewFilter, { props: makeProps() });
    const alle = within(deviceGroup()).getByRole('button', { name: 'Alle' });
    expect(alle.getAttribute('aria-pressed')).toBe('true');
    unmount();

    render(ViewFilter, { props: makeProps({ selectedDevices: ['faderbox'] }) });
    const alleSelected = within(deviceGroup()).getByRole('button', { name: 'Alle' });
    expect(alleSelected.getAttribute('aria-pressed')).toBe('false');
  });

  it('calls onToggleDevice with the device name and exposes the selection as aria-pressed', async () => {
    const onToggleDevice = vi.fn();
    const onClearDevices = vi.fn();
    render(ViewFilter, {
      props: makeProps({ selectedDevices: ['faderbox'], onToggleDevice, onClearDevices }),
    });

    const midicraft = within(deviceGroup()).getByRole('button', { name: 'midicraft' });
    const faderbox = within(deviceGroup()).getByRole('button', { name: 'faderbox' });
    expect(midicraft.getAttribute('aria-pressed')).toBe('false');
    expect(faderbox.getAttribute('aria-pressed')).toBe('true');

    await fireEvent.click(midicraft);
    expect(onToggleDevice).toHaveBeenCalledTimes(1);
    expect(onToggleDevice).toHaveBeenCalledWith('midicraft');

    await fireEvent.click(within(deviceGroup()).getByRole('button', { name: 'Alle' }));
    expect(onClearDevices).toHaveBeenCalledTimes(1);
  });
});

describe('ViewFilter function picker', () => {
  it('keeps the function panel closed until the "Funktionen" button opens it', async () => {
    render(ViewFilter, { props: makeProps() });

    expect(toggleButton().getAttribute('aria-expanded')).toBe('false');
    expect(screen.queryByTestId('wiring-function-filter')).toBeNull();

    const panel = await openFunctionPanel();
    expect(toggleButton().getAttribute('aria-expanded')).toBe('true');
    expect(toggleButton().getAttribute('aria-controls')).toBe(panel.id);
  });

  it('shows the selected count on the toggle', () => {
    render(ViewFilter, {
      props: makeProps({ selectedFunctions: ['solo', 'bank1.go'] }),
    });
    expect(toggleButton().textContent).toContain('2');
  });

  it('shows a group heading checkbox with the member count and calls onToggleGroup', async () => {
    const onToggleGroup = vi.fn();
    render(ViewFilter, { props: makeProps({ onToggleGroup }) });
    await openFunctionPanel();

    await fireEvent.click(screen.getByRole('checkbox', { name: 'Bank wählen (3)' }));
    expect(onToggleGroup).toHaveBeenCalledTimes(1);
    expect(onToggleGroup).toHaveBeenCalledWith('Bank wählen');
  });

  it('checks the group heading when all members are selected', async () => {
    render(ViewFilter, {
      props: makeProps({ selectedFunctions: ['bank1.fade', 'bank1.flash', 'bank1.go'] }),
    });
    await openFunctionPanel();

    const heading = screen.getByRole('checkbox', { name: 'Bank wählen (3)' }) as HTMLInputElement;
    expect(heading.checked).toBe(true);
    expect(heading.indeterminate).toBe(false);
  });

  it('marks the group heading indeterminate when only some members are selected', async () => {
    render(ViewFilter, { props: makeProps({ selectedFunctions: ['bank1.flash'] }) });
    await openFunctionPanel();

    const heading = screen.getByRole('checkbox', { name: 'Bank wählen (3)' }) as HTMLInputElement;
    expect(heading.checked).toBe(false);
    expect(heading.indeterminate).toBe(true);
  });

  it('lists group members as checkboxes that call onToggleFunction', async () => {
    const onToggleFunction = vi.fn();
    render(ViewFilter, {
      props: makeProps({ selectedFunctions: ['bank1.go'], onToggleFunction }),
    });
    await openFunctionPanel();

    const go = screen.getByRole('checkbox', { name: 'Go' }) as HTMLInputElement;
    expect(go.checked).toBe(true);
    await fireEvent.click(screen.getByRole('checkbox', { name: 'Fade' }));
    expect(onToggleFunction).toHaveBeenCalledTimes(1);
    expect(onToggleFunction).toHaveBeenCalledWith('bank1.fade');
  });

  it('calls onToggleFunction for an ungrouped function', async () => {
    const onToggleFunction = vi.fn();
    render(ViewFilter, { props: makeProps({ onToggleFunction }) });
    await openFunctionPanel();

    await fireEvent.click(screen.getByRole('checkbox', { name: 'Solo' }));
    expect(onToggleFunction).toHaveBeenCalledTimes(1);
    expect(onToggleFunction).toHaveBeenCalledWith('solo');
  });

  it('keeps the input order and places a group at its first member', async () => {
    render(ViewFilter, { props: makeProps() });
    const panel = await openFunctionPanel();

    const labels = within(panel)
      .getAllByRole('checkbox')
      .map((box) => box.closest('label')?.textContent?.trim());
    expect(labels).toEqual(['Bank wählen (3)', 'Fade', 'Flash', 'Go', 'Solo']);
  });

  it('clears the function selection with the panel "Alle" button', async () => {
    const onClearFunctions = vi.fn();
    render(ViewFilter, {
      props: makeProps({ selectedFunctions: ['solo'], onClearFunctions }),
    });
    const panel = await openFunctionPanel();

    const alle = within(panel).getByRole('button', { name: 'Alle' });
    expect(alle.getAttribute('aria-pressed')).toBe('false');
    await fireEvent.click(alle);
    expect(onClearFunctions).toHaveBeenCalledTimes(1);
  });

  it('hides the function picker when there is one function and nothing is selected', () => {
    render(ViewFilter, {
      props: makeProps({ functions: [{ id: 'solo', name: 'Solo', group: null }] }),
    });
    expect(screen.queryByRole('button', { name: /Funktionen/ })).toBeNull();
  });

  it('narrows the list to functions whose name matches the search', async () => {
    render(ViewFilter, { props: makeProps() });
    const panel = await openFunctionPanel();
    await fireEvent.input(within(panel).getByLabelText('Funktion suchen'), { target: { value: 'solo' } });
    expect(within(panel).queryByRole('checkbox', { name: 'Bank wählen (3)' })).toBeNull();
    expect(within(panel).getByRole('checkbox', { name: 'Solo' })).toBeTruthy();
  });

  it('shows the function picker for a single function once it is selected', () => {
    render(ViewFilter, {
      props: makeProps({
        functions: [{ id: 'solo', name: 'Solo', group: null }],
        selectedFunctions: ['solo'],
      }),
    });
    expect(toggleButton()).toBeTruthy();
  });
});

describe('ViewFilter hint', () => {
  it('shows the hint only when a filter is active', () => {
    const { unmount } = render(ViewFilter, { props: makeProps({ active: false }) });
    expect(screen.queryByTestId('wiring-filter-note')).toBeNull();
    unmount();

    render(ViewFilter, { props: makeProps({ active: true }) });
    const note = screen.getByTestId('wiring-filter-note');
    expect(note.textContent).toContain('Gefilterte Ansicht – Positionen werden hier nicht gespeichert.');
    expect(note.getAttribute('role')).toBe('status');
  });
});
