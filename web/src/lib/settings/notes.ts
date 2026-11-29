/**
 * Which LED function owns which MIDI note, and where two of them collide.
 *
 * Pure view logic: nothing here talks to a device or the daemon.
 */

export const OWNER_LABELS: Readonly<Record<string, string>> = {
  'led.mode': 'Modus-LED',
  'led.fine': 'Fine-LED',
  'led.nipple': 'Nipple-LED',
  'profile.led_notes': 'LED-Feedback des Profils',
};

export function ownerLabel(owner: string): string {
  return OWNER_LABELS[owner] ?? owner;
}

export interface NoteClaim {
  /** Concrete config path of the field that holds the note(s). */
  path: string;
  owner: string;
  notes: readonly number[];
}

/**
 * Conflict text per claiming field.  A note two functions share is reported at
 * both fields and names both functions.
 */
export function noteConflicts(claims: readonly NoteClaim[]): Record<string, string> {
  const result: Record<string, string> = {};
  for (const claim of claims) {
    const texts: string[] = [];
    for (const note of new Set(claim.notes)) {
      const others = claims
        .filter((other) => other.path !== claim.path && other.notes.includes(note))
        .map((other) => ownerLabel(other.owner));
      if (others.length === 0) continue;
      const names = [...new Set([ownerLabel(claim.owner), ...others])];
      texts.push(`Note ${note}: ${names.join(' und ')} beanspruchen dieselbe Note`);
    }
    if (texts.length > 0) result[claim.path] = texts.join('; ');
  }
  return result;
}

/** Claims need numeric notes; a half-typed value claims nothing. */
export function claimNotes(value: unknown): number[] {
  const list = Array.isArray(value) ? value : [value];
  return list.filter((item): item is number => typeof item === 'number' && Number.isInteger(item));
}
