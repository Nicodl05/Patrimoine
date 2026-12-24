/** Icon and colour keys accepted for a box (backend seed migration). */
export const BOX_ICONS = [
  'income',
  'tax',
  'home',
  'cart',
  'car',
  'phone',
  'shield',
  'health',
  'leisure',
  'vacation',
  'gift',
  'care',
  'bank',
  'other',
  'savings',
] as const;

/** The eight colours of the charter, in its order (--box-1 to --box-8). */
export const BOX_COLORS = [
  'indigo',
  'green',
  'orange',
  'violet',
  'pink',
  'blue',
  'amber',
  'lime',
] as const;

// Other keys the API may hold, shown with the closest charter colour.
const ALIASES: Partial<Record<string, BoxColor>> = {
  gray: 'indigo',
  teal: 'green',
  fuchsia: 'violet',
  red: 'pink',
  cyan: 'blue',
  slate: 'blue',
  brown: 'amber',
};

export const colorOf = (key: string | null): BoxColor =>
  BOX_COLORS.find((color) => color === key) ?? ALIASES[key ?? ''] ?? 'indigo';

export type BoxIcon = (typeof BOX_ICONS)[number];
export type BoxColor = (typeof BOX_COLORS)[number];

// The API accepts any lowercase key: unknown ones fall back to neutral.
export const iconOf = (key: string | null): BoxIcon =>
  BOX_ICONS.find((icon) => icon === key) ?? 'other';

export const colorClass = (key: string | null): string => `c-${colorOf(key)}`;

/** Box ids in the new order, moving `id` to the place of `target`; other slots stay put. */
export function moveBox(
  boxes: readonly { id: number; special_kind: string | null }[],
  id: number,
  target: number,
): number[] {
  const ordinary = boxes.filter((box) => box.special_kind === null).map((box) => box.id);
  const from = ordinary.indexOf(id);
  const to = ordinary.indexOf(target);
  if (from >= 0 && to >= 0) ordinary.splice(to, 0, ...ordinary.splice(from, 1));
  return boxes.map((box) => (box.special_kind === null ? (ordinary.shift() ?? box.id) : box.id));
}

/** True while no amount has been typed: screens then invite to fill instead of judging zeros. */
export function isBlank(budget: {
  boxes: readonly { lines: readonly { amount_cents: number }[] }[];
}): boolean {
  return budget.boxes.every((box) => box.lines.every((line) => line.amount_cents === 0));
}

/** What the lines of a box are; the server refuses to move a line or a box across natures. */
export const natureOf = (kind: string | null): string =>
  kind === null || kind === 'housing' ? 'spending' : kind;
