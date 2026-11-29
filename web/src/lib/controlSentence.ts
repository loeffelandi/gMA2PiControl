/**
 * The one sentence the panel opens with: what operating a control does.
 *
 * It reads the resolved assignment of the shared assignment model, so the
 * sentence, the surface label and the form always agree.
 */

import { keyAction, type Assignment, type ResolvedAssignment } from './assignment';
import type { ControlInfo } from './deviceControls';
import { sourceText } from './configStore.svelte';

/** What the user does with the control: press, turn, move, hold. */
export function gestureOf(control: Pick<ControlInfo, 'kind'>, assignment: Assignment): string {
  if (assignment.kind === 'modifier') return 'Halten';
  switch (control.kind) {
    case 'relative-encoder':
    case 'encoder':
      return 'Drehen';
    case 'fader':
    case 'poti':
      return 'Bewegen';
    default:
      return 'Drücken';
  }
}

/** What the assignment does, without the gesture; `null` when the control is free. */
export function effectOf(assignment: Assignment): string | null {
  switch (assignment.kind) {
    case 'playback': {
      const page = assignment.page === 'current' ? 'aktuelle Page' : `Page ${assignment.page}`;
      const target =
        assignment.target === 'fader' ? 'Fader' : `Taste ${assignment.button ?? 1}`;
      const extras = [
        assignment.accelerated ? 'beschleunigt' : null,
        assignment.transport === 'midi' ? 'über MIDI-Remote' : null,
        assignment.transport === 'web' ? 'über Web Remote' : null,
      ].filter((part): part is string => part !== null);
      return [`Executor ${assignment.executor}`, target, page, ...extras].join(', ');
    }
    case 'key':
      switch (keyAction(assignment)) {
        case 'screen_mode':
          return 'schaltet zwischen Attribut- und Screen-Encodern um';
        case 'screen':
          return `wählt Screen ${assignment.screen}`;
        case 'encoder_press':
          return `Klick von Encoder ${assignment.encoderPress}`;
        case 'command':
          return `Command „${assignment.command ?? ''}“`;
        default:
          return `Hardkey ${assignment.hardkey ?? ''}`.trim();
      }
    case 'encoder':
      if (assignment.slot !== undefined && assignment.slot !== null) {
        return assignment.screenEncoder
          ? `Attribut-Slot ${assignment.slot}, Screen-Encoder ${assignment.screenEncoder} (MA/Bank)`
          : `Attribut-Slot ${assignment.slot}`;
      }
      return assignment.attribute ? `Attribut ${assignment.attribute}` : null;
    case 'modifier':
      return assignment.local
        ? 'lokaler Modifier (nur Web-Remote)'
        : `Modifier ${assignment.hardkey ?? ''}`.trim();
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
    return `${controls.length} Controls ausgewählt: Die Zuweisung verteilt sich in Klick-Reihenfolge.`;
  }
  const effect = effectOf(resolved.assignment);
  if (effect === null) return 'Nicht belegt';
  const gesture = gestureOf(controls[0], resolved.assignment);
  return `${gesture}: ${effect} · ${sourceText(resolved)}`;
}
