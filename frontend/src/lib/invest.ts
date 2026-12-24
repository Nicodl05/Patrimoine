import { fr } from './i18n/fr';
import type { AssetClass, InvestmentType, Zone } from './types';
import { remove } from './ui.svelte';

export const INVESTMENT_TYPES: readonly InvestmentType[] = [
  'pea',
  'livret_a',
  'ldds',
  'livret_jeune',
  'livret',
  'assurance_vie',
  'cto',
  'scpi',
  'crypto',
  'real_estate',
  'other',
];
export const ZONES: readonly Zone[] = [
  'france',
  'europe_ex_france',
  'usa',
  'asia_pacific',
  'emerging',
  'other',
];
export const ASSET_CLASSES: readonly AssetClass[] = [
  'equity',
  'real_estate',
  'bonds',
  'euro_fund',
  'cash',
  'other',
];

// The box palette of the charter, reused: a bucket keeps its colour everywhere.
const TYPE_TONES: Record<InvestmentType, string> = {
  pea: 'c-indigo',
  livret_a: 'c-green',
  ldds: 'c-green',
  livret_jeune: 'c-green',
  livret: 'c-green',
  assurance_vie: 'c-orange',
  cto: 'c-violet',
  scpi: 'c-lime',
  crypto: 'c-pink',
  real_estate: 'c-amber',
  other: 'c-muted',
};

export const typeTone = (type: InvestmentType | 'loan'): string =>
  type === 'loan' ? 'wc-loan' : TYPE_TONES[type];

export const zoneTone: Record<Zone | 'unassigned', string> = {
  france: 'c-indigo',
  europe_ex_france: 'c-blue',
  usa: 'c-violet',
  asia_pacific: 'c-pink',
  emerging: 'c-orange',
  other: 'c-lime',
  unassigned: 'c-muted',
};

export const classTone: Record<AssetClass | 'unassigned', string> = {
  equity: 'c-indigo',
  real_estate: 'c-amber',
  bonds: 'c-blue',
  euro_fund: 'c-green',
  cash: 'c-lime',
  other: 'c-violet',
  unassigned: 'c-muted',
};

/** Members in order, then the common part. */
export const ownerTone = (index: number | null): string =>
  index === null ? 'c-muted' : index === 0 ? 'c-blue' : 'c-amber';

/** Today as the server counts days (YYYY-MM-DD, household time zone). */
export const today = (): string =>
  new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Paris' }).format(new Date());

export const removeInvestment = (id: number, name: string): Promise<boolean> =>
  remove(`/api/investments/${id}`, `/api/investments/${id}/restore`, fr.invest.removed(name));
