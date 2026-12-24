/** French display formats. Money is an integer number of cents, never a float. */

const GROUP = '\u202f'; // narrow no-break space
const NBSP = '\u00a0';

/** `trim` drops ",00" on whole euros. */
export function formatAmount(cents: number, { trim = false } = {}): string {
  if (!Number.isSafeInteger(cents)) throw new RangeError('Amount must be integer cents');
  const digits = String(Math.abs(cents)).padStart(3, '0');
  const euros = digits.slice(0, -2).replace(/\B(?=(\d{3})+$)/g, GROUP);
  const sign = cents < 0 ? '−' : '';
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

/** Typographic minus, and a sign on gains and changes ("±0 €" when nothing moved). */
export function formatSigned(cents: number): string {
  const text = formatAmount(Math.abs(cents), { trim: true });
  if (cents === 0) return `±${text}`;
  return `${cents < 0 ? '−' : '+'}${text}`;
}

/** Signed basis points to a percentage with at most one decimal. */
export function formatGain(bp: number): string {
  const tenths = Math.round(Math.abs(bp) / 10);
  const sign = tenths === 0 ? '±' : bp < 0 ? '−' : '+';
  const decimal = tenths % 10 ? `,${tenths % 10}` : '';
  return `${sign}${Math.floor(tenths / 10)}${decimal}${NBSP}%`;
}

/** Exact decimal text of the API ("1234.5") to French, without going through a float. */
export function formatDecimal(text: string, minDecimals = 0): string {
  const [whole = '0', decimals = ''] = text.split('.');
  const grouped = whole.replace(/^-/, '−').replace(/\B(?=(\d{3})+$)/g, GROUP);
  const padded = decimals.padEnd(minDecimals, '0');
  return padded ? `${grouped},${padded}` : grouped;
}

const longMonthFormat = new Intl.DateTimeFormat('fr-FR', {
  month: 'long',
  year: 'numeric',
  timeZone: 'UTC',
});

/** "janvier 2027" from an ISO month (YYYY-MM). */
export function formatLongMonth(iso: string): string {
  return longMonthFormat.format(Date.parse(`${iso}-01T00:00:00Z`));
}

/** Basis points to a percentage field or hint: "60", "33,33". */
export function formatShare(bp: number): string {
  const decimals = String(bp % 100)
    .padStart(2, '0')
    .replace(/0+$/, '');
  return `${Math.floor(bp / 100)}${decimals ? `,${decimals}` : ''}`;
}

/** A typed percentage (two decimals at most, 100 at most) to basis points, or null. */
export function parseShare(text: string): number | null {
  const match = /^(\d{1,3})(?:[,.](\d{1,2}))?\s*%?$/.exec(text.trim());
  if (!match) return null;
  const bp = Number((match[1] ?? '') + (match[2] ?? '').padEnd(2, '0'));
  return bp <= 10_000 ? bp : null;
}

const dateTimeFormat = new Intl.DateTimeFormat('fr-FR', {
  dateStyle: 'short',
  timeStyle: 'short',
  timeZone: 'Europe/Paris',
});

/** "24/12/2026 à 00:05" from an ISO instant, in Paris time. */
export function formatDateTime(iso: string): string {
  const parts = Object.fromEntries(
    dateTimeFormat.formatToParts(Date.parse(iso)).map(({ type, value }) => [type, value]),
  );
  return `${parts.day}/${parts.month}/${parts.year} à ${parts.hour}:${parts.minute}`;
}
