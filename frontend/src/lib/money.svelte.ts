import { formatAmount } from './format';
import { preferences } from './preferences.svelte';

/** Amount as plain text, for places that cannot hold the Amount component (SVG). */
export const amountText = (cents: number): string =>
  preferences.hideAmounts ? '••••\u00a0€' : formatAmount(cents, { trim: true });
