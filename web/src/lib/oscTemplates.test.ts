import { describe, expect, it } from 'vitest';

import golden from './oscTemplates.golden.json';
import { applyTemplate, classifyRoutes } from './oscTemplates';

describe('OSC templates', () => {
  it('matches the Python template list', () => {
    for (const id of ['qlab', 'cue', 'command'] as const) {
      expect(applyTemplate(id, '1', '1')).toEqual(golden[id]);
    }
  });

  it('recognises a saved QLab expansion as the protocol', () => {
    const routes = applyTemplate('qlab', '1', '5');
    const found = classifyRoutes(routes);
    expect(found.protocols).toEqual(['qlab']);
    expect(found.page).toBe('1');
    expect(found.exec).toBe('5');
    expect(found.commands).toEqual([]);
    expect(found.extraMsc).toEqual([]);
  });

  it('keeps command rows beside a configured protocol', () => {
    const found = classifyRoutes(
      [{ match: '/cmd', via: 'command', text: '$1' }],
      { protocols: ['qlab'], page: '2', exec: '4' },
    );
    expect(found.protocols).toEqual(['qlab']);
    expect(found.page).toBe('2');
    expect(found.exec).toBe('4');
    expect(found.commands).toEqual([{ match: '/cmd', via: 'command', text: '$1' }]);
  });
});
