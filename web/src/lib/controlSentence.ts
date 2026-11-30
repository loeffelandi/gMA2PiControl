/**
 * The one sentence the panel opens with: what operating a control does.
 *
 * It reads the resolved assignment of the shared assignment model, so the
 * sentence, the surface label and the form always agree.
 */

import { keyAction, type Assignment, type ResolvedAssignment } from './assignment';
import type { ControlInfo } from './deviceControls';
import { sourceText } from './configStore.svelte';
import { t, tFill } from './locale.svelte';

/** What the user does with the control: press, turn, move, hold. */
export function gestureOf(control: Pick<ControlInfo, 'kind'>, assignment: Assignment): string {
  if (assignment.kind === 'modifier') return t('Halten');
  switch (control.kind) {
    case 'relative-encoder':
    case 'encoder':
      return t('Drehen');
    case 'fader':
    case 'poti':
      return t('Bewegen');
    default:
      return t('Drücken');
  }
}

/** What the assignment does, without the gesture; `null` when the control is free. */
export function effectOf(assignment: Assignment): string | null {
  switch (assignment.kind) {
    case 'playback': {
      const page =
        assignment.page === 'current' ? t('aktuelle Page') : tFill('Page {page}', { page: assignment.page });
      const target =
        assignment.target === 'fader'
          ? t('Fader')
          : tFill('Taste {button}', { button: assignment.button ?? 1 });
      const extras = [
        assignment.accelerated ? t('beschleunigt') : null,
        assignment.transport === 'midi' ? t('über MIDI-Remote') : null,
        assignment.transport === 'web' ? t('über Web Remote') : null,
      ].filter((part): part is string => part !== null);
      return [tFill('Executor {executor}', { executor: assignment.executor }), target, page, ...extras].join(
        ', ',
      );
    }
    case 'key':
      switch (keyAction(assignment)) {
        case 'screen_mode':
          return t('schaltet zwischen Attribut- und Screen-Encodern um');
        case 'screen':
          return tFill('wählt Screen {screen}', { screen: String(assignment.screen) });
        case 'encoder_press':
          return tFill('Klick von Encoder {slot}', { slot: String(assignment.encoderPress) });
        case 'command':
          return tFill('Command „{command}“', { command: assignment.command ?? '' });
        default:
          return tFill('Hardkey {hardkey}', { hardkey: assignment.hardkey ?? '' }).trim();
      }
    case 'encoder':
      if (assignment.slot !== undefined && assignment.slot !== null) {
        return assignment.screenEncoder
          ? tFill('Attribut-Slot {slot}, Screen-Encoder {screen} (MA/Bank)', {
              slot: assignment.slot,
              screen: assignment.screenEncoder,
            })
          : tFill('Attribut-Slot {slot}', { slot: assignment.slot });
      }
      return assignment.attribute
        ? tFill('Attribut {attribute}', { attribute: assignment.attribute })
        : null;
    case 'modifier':
      return assignment.local
        ? t('lokaler Modifier (nur Web-Remote)')
        : tFill('Modifier {hardkey}', { hardkey: assignment.hardkey ?? '' }).trim();
    default:
      return null;
  }
}

/**
 * "Drücken: Executor 5, Taste 1, Page 1 · global, geerbt", or "Nicht belegt".
 * Several controls share one distributed assignment and say so instead.
 */
export function controlSentence(controls: readonly ControlInfo[], resolved: ResolvedAssignment): string {
  if (controls.length > 1) {
    return tFill(
      '{count} Controls ausgewählt: Die Zuweisung verteilt sich in Klick-Reihenfolge.',
      { count: controls.length },
    );
  }
  const effect = effectOf(resolved.assignment);
  if (effect === null) return t('Nicht belegt');
  const gesture = gestureOf(controls[0], resolved.assignment);
  return tFill('{gesture}: {effect} · {source}', {
    gesture,
    effect,
    source: sourceText(resolved),
  });
}
