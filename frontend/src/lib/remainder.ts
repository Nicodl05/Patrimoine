import type { IconName } from './icons';
import type { RemainderLevel } from './types';

/** How a level given by the server looks; its wording is in fr.summary.level. */
export const LEVEL_TEXT: Record<RemainderLevel, string> = {
  negative: 'text-bad',
  low: 'text-warn',
  ok: 'text-ok',
};

export const LEVEL_FILL: Record<RemainderLevel, string> = {
  negative: 'c-bad',
  low: 'c-warn',
  ok: 'c-ok',
};

export const LEVEL_ICON: Record<RemainderLevel, IconName> = {
  negative: 'alert',
  low: 'warning',
  ok: 'check',
};
