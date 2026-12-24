import { formatShare } from './format';
import { fr } from './i18n/fr';
import { remove } from './ui.svelte';
import type {
  InvestmentType,
  Member,
  PercentShare,
  WealthClass,
  WealthClassSummary,
} from './types';

/** CSS classes of app.css: they carry the class colours, style attributes being forbidden. */
export const WEALTH_TONES: Record<WealthClass, string> = {
  cash: 'wc-cash',
  pea: 'wc-pea',
  cto: 'wc-cto',
  scpi: 'wc-scpi',
  real_estate: 'wc-real-estate',
  crypto: 'wc-crypto',
  assurance_vie: 'wc-life',
  other: 'wc-other',
  loan: 'wc-loan',
};

/** Type of an investment added from the detail of a class. */
export const typeOfClass = (wealthClass: WealthClass): InvestmentType =>
  wealthClass === 'cash' ? 'livret' : wealthClass === 'loan' ? 'other' : wealthClass;

export const holdsLines = (type: InvestmentType): boolean =>
  type !== 'livret' && type !== 'real_estate';

export const takesImport = (type: InvestmentType): boolean => type === 'pea' || type === 'cto';

/** What was typed to the decimal text the API accepts, or null. */
export function parseDecimal(text: string, decimals: number): string | null {
  const compact = text.replace(/\s/g, '').replace(',', '.');
  return new RegExp(`^\\d{1,9}(\\.\\d{1,${decimals}})?$`).test(compact) ? compact : null;
}

export const removeLine = (id: number, name: string): Promise<boolean> =>
  remove(
    `/api/holding-lines/${id}`,
    `/api/holding-lines/${id}/restore`,
    fr.wealth.lineRemoved(name),
  );

export const removeLoan = (id: number, name: string): Promise<boolean> =>
  remove(`/api/loans/${id}`, `/api/loans/${id}/restore`, fr.wealth.loanRemoved(name));

/** "37 / 63" for a common item split unevenly, in the members' order; otherwise null. */
export function quotaHint(
  item: {
    owner_id: number | null;
    ownership: PercentShare[] | null;
    effective_ownership?: PercentShare[];
  },
  members: Member[],
): string | null {
  const shares = members.map(
    (member) =>
      (item.effective_ownership ?? item.ownership)?.find((s) => s.member_id === member.id)
        ?.share_bp,
  );
  if (item.owner_id !== null || shares.length !== 2 || shares.includes(undefined)) return null;
  if (shares[0] === shares[1]) return null;
  return shares.map((bp) => formatShare(bp ?? 0)).join(' / ');
}

/** A class with nothing in it stays out of the list. */
export const isListed = (item: WealthClassSummary): boolean =>
  item.value_cents !== 0 || item.holdings.length > 0;
