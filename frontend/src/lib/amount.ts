/*
 * "1234,56", "1 234,56" or "1234.56" to integer cents.
 * Thousands may only be separated by spaces, in groups of three.
 */
const AMOUNT = /^(\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:[,.](\d{1,2}))?(?:[ \u00a0\u202f]?€)?$/;

/** Returns null when the text is not an unambiguous, positive or zero amount. */
export function parseAmount(input: string): number | null {
  const match = AMOUNT.exec(input.trim());
  if (!match) return null;
  const [, euros = '', decimals = ''] = match;
  // Concatenating digits avoids any floating point arithmetic.
  const cents = Number(euros.replace(/\D/g, '') + decimals.padEnd(2, '0'));
  return Number.isSafeInteger(cents) ? cents : null;
}
