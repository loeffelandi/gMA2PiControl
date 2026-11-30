<script lang="ts">
  import type { DeviceEntry, FieldSpec } from '../api';
  import { t, tFill } from '../locale.svelte';
  import { equalValues } from './draft';
  import ColorField from './fields/ColorField.svelte';
  import ControlRefField from './fields/ControlRefField.svelte';
  import DeviceField from './fields/DeviceField.svelte';
  import LevelField from './fields/LevelField.svelte';
  import NoteField from './fields/NoteField.svelte';
  import NoteListField from './fields/NoteListField.svelte';
  import NumberField from './fields/NumberField.svelte';
  import NumberListField from './fields/NumberListField.svelte';
  import PageRefField from './fields/PageRefField.svelte';
  import PathField from './fields/PathField.svelte';
  import ReadonlyField from './fields/ReadonlyField.svelte';
  import SelectField from './fields/SelectField.svelte';
  import TextField from './fields/TextField.svelte';
  import ToggleField from './fields/ToggleField.svelte';
  import { ledDeviceOf, ledKeys, useDevices } from './leds';
  import type { ControlOption } from './types';
  import { validateValue } from './validate';

  interface Props {
    spec: FieldSpec;
    /** Concrete path, wildcards replaced. */
    path: string;
    /** Label override for dynamic rows (slot, colour). */
    label?: string;
    /** Effective value. */
    value: unknown;
    /** Value in the stored config, `undefined` when the key is absent. */
    stored?: unknown;
    /** Rejection the daemon reported for exactly this field. */
    error?: string | null;
    disabled?: boolean;
    colorNames?: Record<string, number>;
    controls?: readonly ControlOption[];
    /** Control `auto` resolves to (see `ControlRefField`). */
    resolved?: string | null;
    /** Value of the sibling `min_ref` points at. */
    minRefValue?: number;
    /** Who else uses this note, for `note` fields. */
    noteConflict?: string | null;
    /** Conflicts of a `note-list` field. */
    noteConflicts?: readonly string[];
    /** Notes of the profile, shown beside a `note-list` field. */
    availableNotes?: readonly number[];
    /** Field has no effect right now (see `Gate`); it stays editable. */
    inactive?: boolean;
    /** Flag control names that are not in `controls` (else the daemon decides). */
    strictControls?: boolean;
    /** Values of the sibling fields (node parameters), for `led_device`. */
    siblings?: Record<string, unknown>;
    /** Configured devices; defaults to the ones `provideDevices` makes available. */
    devices?: readonly DeviceEntry[];
    onchange: (value: unknown) => void;
    onreset?: () => void;
  }

  let {
    spec,
    path,
    label,
    value,
    stored,
    error = null,
    disabled = false,
    colorNames = {},
    controls = [],
    resolved = undefined,
    minRefValue = undefined,
    noteConflict = null,
    noteConflicts = [],
    availableNotes = [],
    inactive = false,
    strictControls = false,
    siblings = {},
    devices,
    onchange,
    onreset,
  }: Props = $props();

  const contextDevices = useDevices();
  const known = $derived(devices ?? contextDevices());
  const ledDevice = $derived(ledDeviceOf(spec, known, { path, siblings }));
  const led = $derived(ledDevice?.led ?? null);
  const keys = $derived(ledDevice && led && spec.type === 'note' ? ledKeys(ledDevice, led) : null);

  let helpOpen = $state(false);
  const id = $derived(`field-${path.replaceAll('.', '-')}`);
  const wide = $derived(spec.type === 'note-list' || spec.type === 'text' || spec.type === 'path');
  const local = $derived(
    validateValue(spec, value, {
      minRefValue,
      controls:
        strictControls && spec.type === 'control-ref' ? controls.map((option) => option.id) : undefined,
    }),
  );
  const message = $derived(error ?? local);
  const dirty = $derived(!equalValues(value, stored));
  const atDefault = $derived(
    spec.nullable ? stored === undefined && !dirty : equalValues(value, spec.default),
  );
  const shared = $derived({
    spec,
    path,
    id,
    value,
    invalid: message !== null,
    disabled,
    onchange,
  });
</script>

<div
  class={{ field: true, inactive, wide }}
  data-testid={`field-${path}`}
  data-dirty={dirty}
  data-invalid={message !== null}
  data-inactive={inactive}
>
  <div class="top">
    <label for={id}>
      {label ?? spec.label}
      {#if spec.restart_required}<span class="badge" title={t('Wirkt erst nach einem Dienstneustart')}>{t('Neustart')}</span>{/if}
      {#if inactive}<span class="badge muted">{t('ohne Wirkung')}</span>{/if}
    </label>
    {#if spec.help}
      <button
        type="button"
        class="help-toggle"
        aria-label={tFill('Hilfe zu {label}', { label: label ?? spec.label })}
        aria-expanded={helpOpen}
        aria-controls={`${id}-help`}
        title={spec.help}
        onclick={() => (helpOpen = !helpOpen)}
      >
        ?
      </button>
    {/if}
  </div>
  <div class="control">
    {#if spec.type === 'integer' || spec.type === 'number'}
      <NumberField {...shared} />
    {:else if spec.type === 'boolean'}
      <ToggleField {...shared} />
    {:else if spec.type === 'text'}
      <TextField {...shared} />
    {:else if spec.type === 'path'}
      <PathField {...shared} />
    {:else if spec.type === 'enum'}
      <SelectField {...shared} />
    {:else if spec.type === 'color-index'}
      <ColorField {...shared} {colorNames} {led} />
    {:else if spec.type === 'led-level'}
      <LevelField {...shared} {led} />
    {:else if spec.type === 'device-ref'}
      <DeviceField {...shared} devices={known} />
    {:else if spec.type === 'control-ref'}
      <ControlRefField {...shared} {controls} {resolved} />
    {:else if spec.type === 'note'}
      <NoteField {...shared} conflict={noteConflict} {keys} />
    {:else if spec.type === 'page-ref'}
      <PageRefField {...shared} />
    {:else if spec.type === 'number-list'}
      <NumberListField {...shared} />
    {:else if spec.type === 'note-list'}
      <NoteListField {...shared} available={availableNotes} conflicts={noteConflicts} />
    {:else}
      <ReadonlyField {...shared} />
    {/if}
    {#if onreset && !atDefault && !disabled}
      <button type="button" class="reset" onclick={onreset} aria-label={tFill('{label} zurücksetzen', { label: label ?? spec.label })}>
        {t('Standard')}
      </button>
    {/if}
  </div>
  {#if helpOpen}<p class="help" id={`${id}-help`}>{spec.help}</p>{/if}
  {#if message}<p class="error" role="alert" data-testid={`error-${path}`}>{message}</p>{/if}
</div>

<style>
  .field {
    display: grid;
    align-content: start;
    gap: 0.3rem;
    min-width: 0;
  }

  .wide {
    grid-column: 1 / -1;
  }

  .top {
    display: flex;
    gap: 0.4rem;
    align-items: center;
  }

  label {
    font-size: 0.95rem;
    display: flex;
    gap: 0.4rem;
    align-items: baseline;
  }

  .help-toggle {
    width: 1.3rem;
    height: 1.3rem;
    padding: 0;
    border-radius: 50%;
    border-color: var(--border-strong);
    background: transparent;
    color: var(--text-muted);
    font-size: 0.75rem;
    line-height: 1;
  }

  .help-toggle[aria-expanded='true'] {
    border-color: var(--accent);
    color: var(--accent);
  }

  .control {
    display: flex;
    gap: 0.5rem;
    align-items: center;
    flex-wrap: wrap;
  }

  .inactive .control,
  .inactive .help {
    opacity: 0.55;
  }

  .help {
    margin: 0;
    color: var(--text-muted);
    font-size: 0.85rem;
    line-height: 1.4;
  }

  .error {
    margin: 0;
    color: var(--danger);
    font-size: 0.85rem;
  }

  .badge {
    font-size: 0.65rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--warning);
    border: 1px solid var(--warning);
    border-radius: var(--radius);
    padding: 0 0.3rem;
  }

  .badge.muted {
    color: var(--text-muted);
    border-color: var(--border-strong);
  }

  .reset {
    padding: 0.1rem 0.3rem;
    border-color: transparent;
    background: transparent;
    color: var(--text-muted);
    font-size: 0.8rem;
    text-decoration: underline;
  }

  [data-dirty='true'] label::after {
    content: '●';
    color: var(--accent);
    font-size: 0.6rem;
  }
</style>
