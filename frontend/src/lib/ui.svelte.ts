/** Screen state of the Budget page: highlight, inline editing, open panels, undo. */
import { write } from './budget.svelte';

export const view = $state({
  /** Boxes lit up both in the grid and in the charts. */
  highlighted: [] as number[],
  editing: null as { lineId: number; field: 'name' | 'amount' } | null,
  /** Box whose "new line" row is open. */
  addingIn: null as number | null,
  detailsOf: null as number | null,
  undo: null as { message: string; restore: string; key: number } | null,
});

/** Closes whatever points at a line or a box that may no longer exist. */
export function closeEdits(): void {
  view.editing = view.addingIn = view.detailsOf = view.undo = null;
  view.highlighted = [];
}

export function offerUndo(message: string, restore: string): void {
  view.undo = { message, restore, key: (view.undo?.key ?? 0) + 1 };
}

export function highlight(boxIds: number[]): void {
  const same =
    boxIds.length === view.highlighted.length &&
    boxIds.every((id) => view.highlighted.includes(id));
  view.highlighted = same ? [] : boxIds;
}

export async function remove(path: string, restore: string, message: string): Promise<boolean> {
  const result = await write('DELETE', path);
  if (result.ok) offerUndo(message, restore);
  return result.ok;
}

/** Box panel: null closed, "new" creation, otherwise the box whose menu is open. */
export type BoxPanel = number | 'new' | null;
