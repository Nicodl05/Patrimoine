/*
 * Reordering the lines of one box from their handle. Pointer events serve mouse and touch
 * alike (drag events never fire on touch); arrow keys do the same from the keyboard.
 */
import { tick } from 'svelte';
import { reorderLines } from './budget.svelte';
import { fr } from './i18n/fr';

interface Sorting {
  lineId: number;
  boxId: number;
  /** Ids as shown when the drag began. */
  ids: number[];
  /** Gap where the line would land, 0 to ids.length; null outside its box. */
  gap: number | null;
}

/** `announcement` feeds the live region read by screen readers. */
export const sorting = $state<{ drag: Sorting | null; announcement: string }>({
  drag: null,
  announcement: '',
});

/** Where the drop indicator goes, relative to this row. */
export function dropMark(boxId: number, index: number): 'before' | 'after' | null {
  const drag = sorting.drag;
  if (drag?.boxId !== boxId || drag.gap === null) return null;
  const from = drag.ids.indexOf(drag.lineId);
  if (drag.gap === from || drag.gap === from + 1) return null;
  if (drag.gap === index) return 'before';
  return drag.gap === drag.ids.length && index === drag.ids.length - 1 ? 'after' : null;
}

function move(boxId: number, ids: number[], from: number, to: number, name: string): void {
  const next = ids.filter((_, index) => index !== from);
  next.splice(to, 0, ...ids.slice(from, from + 1));
  sorting.announcement = fr.budget.moved(name, to + 1, ids.length);
  reorderLines(boxId, next);
}

export interface Handle {
  boxId: number;
  lineId: number;
  ids: number[];
  name: string;
}

export function sortKey(event: KeyboardEvent, { boxId, lineId, ids, name }: Handle): void {
  const step = { ArrowUp: -1, ArrowDown: 1 }[event.key];
  if (!step) return;
  event.preventDefault();
  const handle = event.currentTarget as HTMLElement;
  const from = ids.indexOf(lineId);
  const to = from + step;
  if (to < 0 || to >= ids.length) return;
  move(boxId, ids, from, to, name);
  // Moving a row in the page drops its focus.
  void tick().then(() => {
    handle.focus();
  });
}

const EDGE = 64;

export function sortStart(event: PointerEvent, { boxId, lineId, ids, name }: Handle): void {
  if (event.button !== 0 || sorting.drag) return;
  const handle = event.currentTarget as HTMLElement;
  const list = handle.closest('ul');
  if (!list) return;
  handle.setPointerCapture(event.pointerId);
  sorting.drag = { lineId, boxId, ids, gap: null };

  const listeners = new AbortController();
  const { signal } = listeners;

  const onmove = ({ clientX, clientY }: PointerEvent): void => {
    if (!sorting.drag) return;
    if (clientY < EDGE) window.scrollBy(0, -12);
    else if (clientY > window.innerHeight - EDGE) window.scrollBy(0, 12);
    const frame = list.getBoundingClientRect();
    const inside =
      clientX >= frame.left &&
      clientX <= frame.right &&
      clientY >= frame.top - 24 &&
      clientY <= frame.bottom + 24;
    const rows = [...list.querySelectorAll(':scope > [data-line]')];
    sorting.drag.gap = inside
      ? rows.filter((row) => {
          const { top, height } = row.getBoundingClientRect();
          return clientY > top + height / 2;
        }).length
      : null;
  };

  function end(drop: boolean): void {
    listeners.abort();
    const gap = sorting.drag?.gap ?? null;
    sorting.drag = null;
    if (!drop || gap === null) return;
    const from = ids.indexOf(lineId);
    const to = gap > from ? gap - 1 : gap;
    if (to !== from) move(boxId, ids, from, to, name);
  }

  handle.addEventListener('pointermove', onmove, { signal });
  handle.addEventListener(
    'pointerup',
    () => {
      end(true);
    },
    { signal },
  );
  handle.addEventListener(
    'pointercancel',
    () => {
      end(false);
    },
    { signal },
  );
  handle.addEventListener(
    'lostpointercapture',
    () => {
      end(false);
    },
    { signal },
  );
  window.addEventListener(
    'keydown',
    (key) => {
      if (key.key === 'Escape') end(false);
    },
    { signal },
  );
}
