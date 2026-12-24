import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

const css = readFileSync(new URL('../app.css', import.meta.url), 'utf8');
const colors = new Map(
  [...css.matchAll(/--([\w-]+): light-dark\((#[0-9a-f]{6}), (#[0-9a-f]{6})\)/g)].map((match) => [
    match[1] ?? '',
    [match[2] ?? '', match[3] ?? ''] as const,
  ]),
);

function luminance(hex: string): number {
  const [r = 0, g = 0, b = 0] = [1, 3, 5].map((start) => {
    const value = parseInt(hex.slice(start, start + 2), 16) / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(first: string, second: string): number {
  const [a, b] = [luminance(first), luminance(second)];
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

function ratio(foreground: string, background: string, theme: 0 | 1): number {
  const [a, b] = [foreground, background].map((name) => {
    const shades = colors.get(name);
    if (!shades) throw new Error(`Unknown colour ${name}`);
    return shades[theme];
  }) as [string, string];
  return contrast(a, b);
}

describe.each([
  ['light', 0],
  ['dark', 1],
] as const)('WCAG AA contrast, %s theme', (_, theme) => {
  it.each([
    ...['text', 'muted', 'accent', 'ok', 'warn', 'bad'].flatMap((foreground) =>
      ['bg', 'card', 'soft'].map((background) => [foreground, background] as const),
    ),
    ['on-accent', 'accent'] as const,
  ])('%s on %s reaches 4.5', (foreground, background) => {
    expect(ratio(foreground, background, theme)).toBeGreaterThanOrEqual(4.5);
  });

  it('keeps the class colours readable', () => {
    const tiles = [...css.matchAll(/--class-([a-z-]+): (#[0-9a-f]{6});/g)];
    const ink = /--ink-on-class: (#[0-9a-f]{6});/.exec(css)?.[1] ?? '';
    expect(tiles).toHaveLength(9);
    for (const [, name = '', tile = ''] of tiles) {
      // List bars and tile outlines are shapes: 3:1 on the page and on panels.
      for (const background of ['bg', 'card'])
        expect(ratio(`class-${name}-mark`, background, theme), name).toBeGreaterThanOrEqual(3);
      // No text ever goes on the loan colour.
      if (name !== 'loan') expect(contrast(ink, tile), name).toBeGreaterThanOrEqual(4.5);
    }
  });

  it('keeps the eight box colours at 3:1 or more on cards', () => {
    const boxes = [...colors.keys()].filter((name) => name.startsWith('box-'));
    expect(boxes).toHaveLength(8);
    for (const box of boxes) expect(ratio(box, 'card', theme)).toBeGreaterThanOrEqual(3);
  });
});
