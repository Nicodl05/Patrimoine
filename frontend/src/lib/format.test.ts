import { describe, expect, it } from 'vitest';
import {
  amountInput,
  formatAmount,
  formatDate,
  formatDecimal,
  formatGain,
  formatMonth,
  formatPercent,
  formatSigned,
  formatShare,
  parseShare,
} from './format';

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

describe('wealth formats', () => {
  const plain = (text: string) => text.replace(/[\u202f\u00a0]/g, ' ');

  it('always signs a change', () => {
    expect(plain(formatSigned(231_000))).toBe('+2 310 €');
    expect(plain(formatSigned(-24_000))).toBe('−240 €');
    expect(plain(formatSigned(0))).toBe('±0 €');
  });

  it('writes gains with one decimal at most', () => {
    expect(plain(formatGain(950))).toBe('+9,5 %');
    expect(plain(formatGain(-1200))).toBe('−12 %');
    expect(plain(formatGain(2))).toBe('±0 %');
  });

  it('formats decimal texts exactly', () => {
    expect(plain(formatDecimal('12345.678901'))).toBe('12 345,678901');
    expect(plain(formatDecimal('101.5', 2))).toBe('101,50');
    expect(formatDecimal('3')).toBe('3');
  });
});

describe('percentage shares', () => {
  it('writes basis points as a typed percentage', () => {
    expect([6000, 3333, 5050, 0].map(formatShare)).toEqual(['60', '33,33', '50,5', '0']);
  });

  it('reads it back, refusing what is unreadable or above 100', () => {
    expect(['60', '33,33', '50.5 %', '0'].map(parseShare)).toEqual([6000, 3333, 5050, 0]);
    expect(['', '-1', '101', '1,234', 'abc'].map(parseShare)).toEqual(Array(5).fill(null));
  });
});
