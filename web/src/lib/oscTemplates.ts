/** OSC route templates; mirrors `ma2pi/osc/templates.py`. */

export type OscVia = 'msc' | 'command';

export interface OscRoute {
  match: string;
  via: OscVia;
  /** MSC verb when `via === 'msc'`. */
  command?: string;
  /** Web Remote command line when `via === 'command'`. */
  text?: string;
  cue?: string;
  page?: string;
  exec?: string;
  time?: string;
  fader?: string;
  value?: string;
  macro?: string;
}

export type OscTemplateId = 'qlab' | 'cue' | 'command';

/** Protocols that become MSC without a per-cue route. */
export type MscProtocolId = 'qlab' | 'cue';

export const MSC_PROTOCOL_IDS: readonly MscProtocolId[] = ['qlab', 'cue'];

export const OSC_TEMPLATE_IDS: readonly OscTemplateId[] = ['qlab', 'cue', 'command'];

export const MSC_COMMANDS = ['go', 'stop', 'resume', 'timed_go', 'set', 'fire', 'go_off'] as const;

export function listTemplates(): { id: OscTemplateId; label: string }[] {
  return [
    { id: 'qlab', label: 'QLab' },
    { id: 'cue', label: 'Cue-Nummer' },
    { id: 'command', label: 'Befehlszeile' },
  ];
}

function msc(match: string, command: string, cue: string, page: string, exec: string): OscRoute {
  return { match, via: 'msc', command, cue, page, exec };
}

function qlab(page: string, exec: string): OscRoute[] {
  // Pause maps to MSC stop: grandMA2 has no pause verb.
  const pairs: [string, string, string][] = [
    ['start', 'go', '{cue}'],
    ['stop', 'stop', '0'],
    ['pause', 'stop', '0'],
    ['resume', 'resume', '{cue}'],
  ];
  const routes: OscRoute[] = [];
  for (const [suffix, command, cue] of pairs) {
    routes.push(msc(`/cue/{cue}/${suffix}`, command, cue, page, exec));
    routes.push(msc(`/workspace/*/cue/{cue}/${suffix}`, command, cue, page, exec));
  }
  routes.push(msc('/panic', 'go_off', '0', page, exec));
  routes.push(msc('/workspace/*/panic', 'go_off', '0', page, exec));
  return routes;
}

function cue(page: string, exec: string): OscRoute[] {
  return [
    msc('/cue/{cue}/go', 'go', '{cue}', page, exec),
    msc('/cue/{cue}/stop', 'stop', '0', page, exec),
    msc('/cue/{cue}/off', 'go_off', '0', page, exec),
  ];
}

function signature(route: OscRoute): string {
  return [route.match, route.via, route.command ?? '', route.cue ?? '', route.page ?? '', route.exec ?? ''].join(
    '\u0000',
  );
}

export interface ClassifiedRoutes {
  protocols: MscProtocolId[];
  page: string;
  exec: string;
  commands: OscRoute[];
  /** MSC rows that are not one of the selected protocols. */
  extraMsc: OscRoute[];
}

function takeProtocol(pool: OscRoute[], id: MscProtocolId, page: string, exec: string): boolean {
  const want = applyTemplate(id, page, exec);
  const next = [...pool];
  for (const route of want) {
    const at = next.findIndex((item) => signature(item) === signature(route));
    if (at < 0) return false;
    next.splice(at, 1);
  }
  pool.splice(0, pool.length, ...next);
  return true;
}

/**
 * Turn stored routes into a protocol choice plus command rows.
 * When `msc.protocols` is set, those win and matching rows are not repeated.
 */
export function classifyRoutes(
  routes: OscRoute[],
  msc?: { protocols?: unknown; page?: unknown; exec?: unknown },
): ClassifiedRoutes {
  const commands = routes.filter((route) => route.via === 'command');
  const mscRoutes = routes.filter((route) => route.via !== 'command');
  const configured = Array.isArray(msc?.protocols)
    ? msc.protocols.filter((item): item is MscProtocolId => item === 'qlab' || item === 'cue')
    : [];
  if (configured.length > 0) {
    const page = String(msc?.page ?? '1');
    const exec = String(msc?.exec ?? '1');
    const explained = new Set(configured.flatMap((id) => applyTemplate(id, page, exec).map(signature)));
    return {
      protocols: configured,
      page,
      exec,
      commands,
      extraMsc: mscRoutes.filter((route) => !explained.has(signature(route))),
    };
  }
  if (mscRoutes.length === 0) {
    return { protocols: [], page: '1', exec: '1', commands, extraMsc: [] };
  }
  const page = mscRoutes[0].page || '1';
  const exec = mscRoutes[0].exec || '1';
  const uniform = mscRoutes.every((route) => (route.page || '1') === page && (route.exec || '1') === exec);
  if (!uniform) {
    return { protocols: [], page: '1', exec: '1', commands, extraMsc: mscRoutes };
  }
  const pool = [...mscRoutes];
  const protocols: MscProtocolId[] = [];
  for (const id of MSC_PROTOCOL_IDS) {
    if (takeProtocol(pool, id, page, exec)) protocols.push(id);
  }
  return { protocols, page, exec, commands, extraMsc: pool };
}

/** Route objects for a template. Unknown ids throw. */
export function applyTemplate(id: string, page: string | number, exec: string | number): OscRoute[] {
  const p = String(page);
  const e = String(exec);
  if (id === 'qlab') return qlab(p, e);
  if (id === 'cue') return cue(p, e);
  if (id === 'command') return [{ match: '/cmd', via: 'command', text: '$1' }];
  throw new Error(`unbekannte Vorlage ${JSON.stringify(id)}`);
}
