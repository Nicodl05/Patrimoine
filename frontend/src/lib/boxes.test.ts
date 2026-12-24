import { describe, expect, it } from 'vitest';
import { moveBox } from './boxes';

const boxes = [
  { id: 1, special_kind: 'income' },
  { id: 2, special_kind: null },
  { id: 3, special_kind: null },
  { id: 4, special_kind: null },
  { id: 5, special_kind: 'saving' },
];

describe('moveBox', () => {
  it('reorders ordinary boxes and leaves the special ones in place', () => {
    expect(moveBox(boxes, 4, 2)).toEqual([1, 4, 2, 3, 5]);
    expect(moveBox(boxes, 2, 3)).toEqual([1, 3, 2, 4, 5]);
  });

  it('ignores special boxes', () => {
    expect(moveBox(boxes, 1, 3)).toEqual([1, 2, 3, 4, 5]);
  });
});
