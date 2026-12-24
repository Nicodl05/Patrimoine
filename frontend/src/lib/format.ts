/** French display formats. Money is an integer number of cents, never a float. */

const GROUP = '\u202f'; // narrow no-break space
const NBSP = '\u00a0';

/** `trim` drops ",00" on whole euros. */
export function formatAmount(cents: number, { trim = false } = {}): string {
  if (!Number.isSafeInteger(cents)) throw new RangeError('Amount must be integer cents');
  const digits = String(Math.abs(cents)).padStart(3, '0');
  const euros = digits.slice(0, -2).replace(/\B(?=(\d{3})+$)/g, GROUP);
  const sign = cents < 0 ? '-' : '';
  const decimals = digits.slice(-2);
  return `${sign}${euros}${trim && decimals === '00' ? '' : `,${decimals}`}${NBSP}€`;
}

/** ISO calendar date (YYYY-MM-DD) to DD/MM/YYYY, without time zone conversion. */
export function formatDate(iso: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(iso);
  if (!match) throw new RangeError('Expected a YYYY-MM-DD date');
  const [, year = '', month = '', day = ''] = match;
  return `${day}/${month}/${year}`;
}

const shortMonthFormat = new Intl.DateTimeFormat('fr-FR', {
  month: 'short',
  year: 'numeric',
  timeZone: 'UTC',
});

/** "déc. 2026" from an ISO month (YYYY-MM). */
export function formatMonth(iso: string): string {
  return shortMonthFormat.format(Date.parse(`${iso}-01T00:00:00Z`));
}
/** Basis points (10000 = 100 %) to a whole percentage. */
export function formatPercent(shareBp: number): string {
  if (shareBp > 0 && shareBp < 50) return `<1${NBSP}%`;
  return `${Math.round(shareBp / 100)}${NBSP}%`;
}

/** Amount as typed in a field: "1234,56", without grouping nor currency. */
export function amountInput(cents: number): string {
  return formatAmount(cents, { trim: true }).replace(/[\u202f\u00a0€]/g, '');
}
