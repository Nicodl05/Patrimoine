/* Minimal typings for the few d3 functions used, instead of adding @types packages. */
declare module 'd3-shape' {
  export interface Sector<T> {
    data: T;
    index: number;
    startAngle: number;
    endAngle: number;
    padAngle: number;
  }
  export interface Pie<T> {
    (data: readonly T[]): Sector<T>[];
    value(accessor: (datum: T) => number): this;
    sort(comparator: null): this;
    sortValues(comparator: null): this;
    padAngle(radians: number): this;
  }
  export interface Arc<S> {
    (sector: S): string | null;
    innerRadius(radius: number): this;
    outerRadius(radius: number): this;
    cornerRadius(radius: number): this;
  }
  export interface Area<T> {
    (data: readonly T[]): string | null;
    x(accessor: (datum: T) => number): this;
    y0(accessor: (datum: T) => number): this;
    y1(accessor: (datum: T) => number): this;
    curve(factory: unknown): this;
  }
  export const curveBumpX: unknown;
  export function area<T>(): Area<T>;
  export function pie<T>(): Pie<T>;
  export function arc<S>(): Arc<S>;
}

declare module 'd3-scale' {
  export interface LinearScale {
    (value: number): number;
    domain(domain: readonly number[]): this;
    range(range: readonly number[]): this;
  }
  export function scaleLinear(): LinearScale;
}
