import { describe, expect, it } from 'vitest';
import { isStale } from './backup';
import { formatDateTime } from './format';

describe('isStale', () => {
  const now = Date.parse('2026-12-24T12:00:00Z');

  it('warns only after 48 hours', () => {
    expect(isStale('2026-12-22T12:00:00Z', now)).toBe(false);
    expect(isStale('2026-12-22T11:59:59Z', now)).toBe(true);
  });

  it('says nothing when there never was a backup', () => {
    expect(isStale(null, now)).toBe(false);
  });
});

describe('formatDateTime', () => {
  it('shows the Paris date and time', () => {
    expect(formatDateTime('2026-12-23T23:05:00Z')).toBe('24/12/2026 à 00:05');
  });
});
