import { describe, expect, it } from 'vitest';
import { spaced, squarify, squarifyReadable, type Rect } from './treemap';

const WEIGHTS = [265_000, 42_600, 20_000, 18_400, 14_200, 9_800];

const overlap = (a: Rect, b: Rect) =>
  Math.max(0, Math.min(a.x + a.width, b.x + b.width) - Math.max(a.x, b.x)) *
  Math.max(0, Math.min(a.y + a.height, b.y + b.height) - Math.max(a.y, b.y));

describe('squarify', () => {
  const rects = squarify(WEIGHTS, 900, 440);
  const total = WEIGHTS.reduce((sum, weight) => sum + weight, 0);

  it('gives each weight an area in proportion', () => {
    expect(rects).toHaveLength(WEIGHTS.length);
    rects.forEach((rect, index) => {
      expect(rect.width * rect.height).toBeCloseTo(((WEIGHTS[index] ?? 0) / total) * 900 * 440, 4);
    });
  });

  it('stays inside the frame without overlap', () => {
    rects.forEach((rect, index) => {
      expect(rect.x + rect.width).toBeLessThanOrEqual(900.001);
      expect(rect.y + rect.height).toBeLessThanOrEqual(440.001);
      for (const other of rects.slice(index + 1)) expect(overlap(rect, other)).toBeCloseTo(0, 4);
    });
  });

  it('puts the largest one over the whole height on the left', () => {
    expect(rects[0]).toMatchObject({ x: 0, y: 0, height: 440 });
  });

  it('fills the frame with a single weight and nothing without one', () => {
    expect(squarify([5], 300, 200)).toEqual([{ x: 0, y: 0, width: 300, height: 200 }]);
    expect(squarify([], 300, 200)).toEqual([]);
    expect(squarify([5], 0, 200)).toEqual([]);
  });

  it('never draws a tile thinner than the minimum', () => {
    for (const rect of spaced(squarify([1_000_000, 1], 300, 200), 4)) {
      expect(rect.width).toBeGreaterThanOrEqual(2);
      expect(rect.height).toBeGreaterThanOrEqual(2);
    }
  });
});

describe('squarifyReadable', () => {
  it('leaves a readable layout as it is', () => {
    expect(squarifyReadable([3, 2], 900, 440, 100, 60)).toEqual(squarify([3, 2], 900, 440));
  });

  it('raises tiny weights until every tile reaches the minimum, on a phone too', () => {
    const weights = [265_000, 42_600, 20_000, 18_400, 14_200, 9_800, 500, 1];
    for (const [width, height] of [
      [900, 440],
      [347, 324],
    ] as const) {
      const rects = squarifyReadable(weights, width, height, 108, 72);
      expect(rects).toHaveLength(weights.length);
      for (const rect of rects) {
        expect(rect.width).toBeGreaterThanOrEqual(108);
        expect(rect.height).toBeGreaterThanOrEqual(72);
      }
    }
  });
});
