/** Who has a wiring graph open: one id per browser tab. The daemon names the session. */

const ID_KEY = 'ma2pi.presence.id';

export interface PresenceTouch {
  kind: 'node' | 'wire';
  id: string;
}

export interface WiringSession {
  id: string;
  name: string;
  color: string;
  graph: string;
  touch: PresenceTouch | null;
  /** Pieces of the last write. A browser sends the piece it is touching. */
  written?: PresenceTouch[];
}

export interface PresenceBody {
  id: string;
  graph: string;
  touch?: PresenceTouch | null;
  written?: PresenceTouch[];
}

/** One tab's heartbeats, in order. A failed send stays quiet and does not block the next. */
export function createPresenceQueue(send: (body: PresenceBody) => Promise<unknown>): (body: PresenceBody) => void {
  let chain = Promise.resolve();
  return (body) => {
    chain = chain
      .catch(() => undefined)
      .then(() => send(body))
      .then(() => undefined)
      .catch(() => undefined);
  };
}

/** The piece a session is touching plus every piece of its last write. */
export function sessionPieces(session: WiringSession): PresenceTouch[] {
  const pieces = [...(session.written ?? [])];
  if (session.touch) pieces.push(session.touch);
  return pieces;
}

export interface PresenceMarks {
  nodes: Record<string, { color: string; name: string }>;
  wires: Record<string, { color: string; name: string }>;
}

/**
 * 16 hex chars. `crypto.randomUUID` exists only in a secure context, and this
 * UI is served over plain HTTP on the LAN, so the id comes from
 * `getRandomValues`, which is available there.
 */
function newPresenceId(): string {
  const bytes = new Uint8Array(8);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('');
}

export function presenceId(): string {
  const existing = sessionStorage.getItem(ID_KEY);
  if (existing) return existing;
  const created = newPresenceId();
  sessionStorage.setItem(ID_KEY, created);
  return created;
}

/** The id if this tab already has one. Does not create one. */
export function readPresenceId(): string | null {
  try {
    return sessionStorage.getItem(ID_KEY);
  } catch {
    return null;
  }
}

/**
 * Sessions on this graph once someone else is here too, this tab included when
 * it is already in the list. A snapshot that only carries the other person
 * still shows them. Alone, or only on another graph, yields nothing.
 */
export function rosterSessions(
  sessions: readonly WiringSession[],
  graphId: string,
  selfId: string,
): WiringSession[] {
  const here = sessions.filter((session) => session.graph === graphId);
  return here.some((session) => session.id !== selfId) ? here : [];
}

export function foreignSessions(
  sessions: readonly WiringSession[],
  graphId: string,
  selfId: string,
): WiringSession[] {
  return sessions.filter((session) => session.graph === graphId && session.id !== selfId);
}

/** Marks for pieces the filter still shows. A hidden node is left hidden. */
export function presenceMarks(
  sessions: readonly WiringSession[],
  graphId: string,
  selfId: string,
  visible: (nodeId: string) => boolean,
): PresenceMarks {
  const nodes: PresenceMarks['nodes'] = {};
  const wires: PresenceMarks['wires'] = {};
  for (const session of foreignSessions(sessions, graphId, selfId)) {
    const touch = session.touch;
    if (!touch) continue;
    const mark = { color: session.color, name: session.name };
    if (touch.kind === 'node') {
      if (visible(touch.id)) nodes[touch.id] = mark;
    } else if (visible(touch.id.split('.')[0] ?? '')) {
      wires[touch.id] = mark;
    }
  }
  return { nodes, wires };
}
