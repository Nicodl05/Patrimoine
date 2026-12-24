import { describe, expect, it } from 'vitest';
import { parseAmount } from './amount';

describe('parseAmount', () => {
  it.each([
    ['1234,56', 123456],
    ['1 234,56', 123456],
    ['1\u202f234,56\u00a0€', 123456],
    ['1234.56', 123456],
    [' 12 ', 1200],
    ['0,5', 50],
    ['0,07', 7],
    ['100,01', 10001],
    ['1 000 000', 100000000],
    ['0', 0],
  ])('reads %j', (input, cents) => {
    expect(parseAmount(input)).toBe(cents);
  });

  it.each([
    '',
    'abc',
    '-5',
    '1+1',
    '1e3',
    '12,345',
    '1.234,56',
    '1,234.56',
    '12 34',
    '1  234',
    ',5',
    '5,',
    '99999999999999999',
  ])('rejects %j', (input) => {
    expect(parseAmount(input)).toBeNull();
  });
});
