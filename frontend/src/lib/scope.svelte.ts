import { readPreference, writePreference } from './storage';
import type { Member } from './types';

/** Whose money is shown: null for the household, otherwise one member. Remembered. */
const KEY = 'foyer.scope';

export const scope = $state<{ member: number | null; members: Member[] }>({
  member: Number(readPreference(KEY)) || null,
  members: [],
});

export function chooseScope(member: number | null): void {
  scope.member = member;
  writePreference(KEY, member === null ? '' : String(member));
}

export const scoped = (path: string, member: number | null): string =>
  member === null ? path : `${path}?member=${member}`;

/** Whether this member's figures belong to the view. */
export const inScope = (member: number): boolean =>
  scope.member === null || scope.member === member;

/** In a member's view, common holdings and loans show half: they are changed in the household view. */
export const isHalved = (ownerId: number | null): boolean =>
  scope.member !== null && ownerId === null;
