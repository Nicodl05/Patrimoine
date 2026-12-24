import { describe, expect, it } from 'vitest';
import { amountInput, formatAmount, formatDate, formatMonth, formatPercent } from './format';

describe('formats', () => {
  it('formats cents in French', () => {
    expect(formatAmount(123456)).toBe('1\u202f234,56\u00a0€');
    expect(formatAmount(7)).toBe('0,07\u00a0€');
    expect(formatAmount(-100000001)).toBe('-1\u202f000\u202f000,01\u00a0€');
  });

  it('refuses non integer amounts', () => {
    expect(() => formatAmount(1.5)).toThrow(RangeError);
  });

  it('formats dates and months', () => {
    expect(formatDate('2026-12-23')).toBe('23/12/2026');
    expect(formatMonth('2026-12')).toBe('déc. 2026');
  });
});

describe('compact formats', () => {
  it('drops ",00" only', () => {
    expect(formatAmount(70_000, { trim: true })).toBe('700\u00a0€');
    expect(formatAmount(3_499, { trim: true })).toBe('34,99\u00a0€');
    expect(amountInput(123_450)).toBe('1234,50');
    expect(amountInput(60_000)).toBe('600');
  });

  it('shows basis points as a whole percentage', () => {
    expect(formatPercent(1_234)).toBe('12\u00a0%');
    expect(formatPercent(20)).toBe('<1\u00a0%');
    expect(formatPercent(0)).toBe('0\u00a0%');
  });
});
