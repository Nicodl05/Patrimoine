/** Squarified treemap (Bruls, Huizing, van Wijk). Pure geometry: areas follow the weights. */

export interface Rect {
  x: number;
  y: number;
  width: number;
  height: number;
}

/** Worst aspect ratio of a row of areas laid along a side of this length. */
function worst(row: readonly number[], side: number): number {
  const sum = row.reduce((total, area) => total + area, 0);
  const thickness = sum / side;
  return Math.max(
    ...row.map((area) => {
      const length = area / thickness;
      return Math.max(length / thickness, thickness / length);
    }),
  );
}

/** One rectangle per weight, in the same order; weights must be positive and sorted downwards. */
export function squarify(weights: readonly number[], width: number, height: number): Rect[] {
  const total = weights.reduce((sum, weight) => sum + weight, 0);
  if (total <= 0 || width <= 0 || height <= 0) return [];
  const areas = weights.map((weight) => (weight / total) * width * height);
  const rects: Rect[] = [];
  const free: Rect = { x: 0, y: 0, width, height };
  let start = 0;
  while (start < areas.length) {
    const side = Math.min(free.width, free.height);
    let end = start + 1;
    while (
      end < areas.length &&
      worst(areas.slice(start, end + 1), side) <= worst(areas.slice(start, end), side)
    )
      end += 1;
    const row = areas.slice(start, end);
    const thickness = row.reduce((sum, area) => sum + area, 0) / side;
    // A wide free space takes a column on its left, a tall one a row on its top.
    const column = free.width >= free.height;
    let offset = 0;
    for (const area of row) {
      const length = area / thickness;
      rects.push(
        column
          ? { x: free.x, y: free.y + offset, width: thickness, height: length }
          : { x: free.x + offset, y: free.y, width: length, height: thickness },
      );
      offset += length;
    }
    if (column) {
      free.x += thickness;
      free.width -= thickness;
    } else {
      free.y += thickness;
      free.height -= thickness;
    }
    start = end;
  }
  return rects;
}

/** Separates the tiles by `gap` pixels; none gets thinner than `min`. */
export function spaced(rects: readonly Rect[], gap: number, min = 2): Rect[] {
  return rects.map((rect) => ({
    x: rect.x,
    y: rect.y,
    width: Math.max(min, rect.width - gap),
    height: Math.max(min, rect.height - gap),
  }));
}

/**
 * Same layout, with small weights raised until every tile reaches the minimum size, so that
 * it can be read. The labels keep the exact shares; only the areas are adjusted.
 */
export function squarifyReadable(
  weights: readonly number[],
  width: number,
  height: number,
  minWidth: number,
  minHeight: number,
): Rect[] {
  const largest = weights[0] ?? 0;
  const steps = 400;
  let rects = squarify(weights, width, height);
  for (
    let step = 1;
    step <= steps && rects.some((rect) => rect.width < minWidth || rect.height < minHeight);
    step += 1
  ) {
    const floor = (largest * step) / steps;
    rects = squarify(
      weights.map((weight) => Math.max(weight, floor)),
      width,
      height,
    );
  }
  return rects;
}
