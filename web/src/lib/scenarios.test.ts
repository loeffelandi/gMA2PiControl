import { describe, expect, it } from 'vitest';

import { parseScenarios, scenarioIdError, STANDARD_LOGIC_LABEL } from './scenarios';

describe('scenarios helpers', () => {
  it('parses a managed list', () => {
    expect(
      parseScenarios({
        managed: true,
        active: 'show',
        generation: 3,
        scenarios: [{ id: 'standard', title: 'Standard' }, { id: 'show', title: 'Show' }],
      }),
    ).toEqual({
      managed: true,
      active: 'show',
      generation: 3,
      scenarios: [
        { id: 'standard', title: 'Standard' },
        { id: 'show', title: 'Show' },
      ],
    });
  });

  it('rejects an incomplete payload', () => {
    expect(parseScenarios({})).toBeNull();
    expect(parseScenarios(null)).toBeNull();
    expect(parseScenarios({ active: 'standard' })).toBeNull();
  });

  it('checks scenario ids', () => {
    expect(scenarioIdError('')).toBeTruthy();
    expect(scenarioIdError('Show')).toBeTruthy();
    expect(scenarioIdError('abend-2')).toBeNull();
  });

  it('keeps the built-in logic label distinct from Szenario', () => {
    expect(STANDARD_LOGIC_LABEL).toBe('Eingebaute Standard-Logik');
    expect(STANDARD_LOGIC_LABEL).not.toContain('Szenarien');
  });
});
