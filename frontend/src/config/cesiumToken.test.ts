import { describe, expect, it } from 'vitest';
import { requireCesiumToken } from './cesiumToken';

describe('requireCesiumToken', () => {
  it.each([undefined, '', '   ', 'your_cesium_ion_access_token_here'])('rejects missing or placeholder config: %s', (value) => {
    expect(() => requireCesiumToken(value)).toThrow('Configure VITE_CESIUM_API_KEY');
  });
  it('uses only the configured token, trimming whitespace', () => {
    expect(requireCesiumToken(' configured-fixture-token ')).toBe('configured-fixture-token');
  });
});
