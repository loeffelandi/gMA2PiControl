import { describe, expect, it } from 'vitest';

import { STANDARD_ID, activeGraphId, customGraphIds, hasStoredStandard, isGraphActive } from './active';

describe('active graph helpers', () => {
  it('reads graph.active and falls back to standard', () => {
    expect(activeGraphId(null)).toBe(STANDARD_ID);
    expect(activeGraphId({})).toBe(STANDARD_ID);
    expect(activeGraphId({ graph: {} })).toBe(STANDARD_ID);
    expect(activeGraphId({ graph: { active: 'layers' } })).toBe('layers');
  });

  it('treats a stored graphs.standard as the override', () => {
    expect(hasStoredStandard({ graphs: {} })).toBe(false);
    expect(hasStoredStandard({ graphs: { layers: { nodes: {} } } })).toBe(false);
    expect(hasStoredStandard({ graphs: { standard: { nodes: {} } } })).toBe(true);
  });

  it('keeps standard out of the custom list', () => {
    expect(customGraphIds(['standard', 'layers', 'other'])).toEqual(['layers', 'other']);
    expect(isGraphActive({ graph: { active: 'layers' } }, 'layers')).toBe(true);
    expect(isGraphActive({ graph: { active: 'layers' } }, STANDARD_ID)).toBe(false);
  });
});
