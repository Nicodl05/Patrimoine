/** Mirrors the budget and auth schemas of backend/openapi.json. Money is integer cents. */
export type Frequency = 'monthly' | 'quarterly' | 'annual';
export type SplitMode = 'equal' | 'income' | 'fixed';
export type BoxKind = 'income' | 'tax' | 'housing' | 'saving';
export type Status = 'green' | 'orange' | 'red';

export interface Member {
  id: number;
  name: string;
  color: string;
}

export interface Share {
  member_id: number;
  amount_cents: number;
}

export interface Line {
  id: number;
  box_id: number;
  name: string;
  amount_cents: number;
  frequency: Frequency;
  monthly_cents: number;
  owner_id: number | null;
  split_mode: SplitMode;
  fixed_shares: Share[] | null;
  shares: Share[];
  counts_in_split: boolean;
  is_provision: boolean;
  note: string;
  position: number;
}

export interface Box {
  id: number;
  name: string;
  icon: string;
  color: string;
  position: number;
  special_kind: BoxKind | null;
  monthly_cents: number;
  share_bp: number | null;
  /** What each member bears of the box, per month. */
  member_totals: Share[];
  lines: Line[];
}

export interface Totals {
  income_cents: number;
  taxes_cents: number;
  personal_spending_cents: number;
  common_spending_cents: number;
  spending_cents: number;
  savings_cents: number;
  remainder_cents: number;
  status: Status;
}

export interface Slice {
  box_id: number | null;
  box_ids: number[];
  name: string;
  icon: string | null;
  color: string | null;
  amount_cents: number;
  share_bp: number;
}

export interface Pie {
  scope: 'household' | 'common' | 'member';
  member_id: number | null;
  total_cents: number;
  slices: Slice[];
}

export interface LargestLine {
  line_id: number;
  box_id: number;
  name: string;
  owner_id: number | null;
  monthly_cents: number;
}

export interface Budget {
  members: Member[];
  boxes: Box[];
  member_totals: (Totals & { member_id: number })[];
  household: Totals;
  pies: Pie[];
  largest_lines: LargestLine[];
}

export interface Change {
  id: number | null;
  budget: Budget;
}

export interface LinePatch {
  box_id?: number;
  name?: string;
  amount_cents?: number;
  frequency?: Frequency;
  owner_id?: number | null;
  split_mode?: SplitMode;
  fixed_shares?: Share[] | null;
  counts_in_split?: boolean;
  is_provision?: boolean;
  note?: string;
}

export interface Me {
  member: Member;
  csrf_token: string;
}

export interface ImportRow {
  line_number: number;
  label: string;
  box_id: number | null;
  box_name: string;
  amount_cents: number | null;
  frequency: Frequency;
  monthly_cents: number | null;
  owner_id: number | null;
  split_mode: SplitMode;
  fixed_shares: Share[] | null;
  is_provision: boolean;
  note: string;
  replaces_line_id: number | null;
  duplicates_line_id: number | null;
  errors: string[];
}

export interface ImportPreview {
  valid: boolean;
  errors: string[];
  rows: ImportRow[];
  missing_boxes: string[];
  replaced_count: number;
  duplicate_count: number;
}

export interface ImportResult {
  imported_count: number;
  replaced_count: number;
  created_boxes: string[];
  budget: Budget;
}

export type InvestmentType =
  'pea' | 'livret' | 'assurance_vie' | 'cto' | 'scpi' | 'crypto' | 'other';

export type Zone = 'france' | 'europe_ex_france' | 'usa' | 'asia_pacific' | 'emerging' | 'other';
export type AssetClass = 'equity' | 'real_estate' | 'bonds' | 'euro_fund' | 'cash' | 'other';

/** Basis points per bucket, typed by hand. */
export type Allocation<K extends string> = Partial<Record<K, number>>;

export interface Snapshot {
  date: string;
  value_cents: number;
}

export interface Investment {
  id: number;
  name: string;
  type: InvestmentType;
  /** null: common. */
  owner_id: number | null;
  value_cents: number;
  monthly_contribution_cents: number;
  note: string;
  zones: Allocation<Zone>;
  asset_classes: Allocation<AssetClass>;
  share_bp: number;
  history: Snapshot[];
}

export interface Amounts {
  value_cents: number;
  monthly_contribution_cents: number;
  share_bp: number;
}

export interface Portfolio {
  members: Member[];
  investments: Investment[];
  total_value_cents: number;
  total_monthly_contribution_cents: number;
  by_type: (Amounts & { type: InvestmentType })[];
  by_owner: (Amounts & { owner_id: number | null })[];
  member_totals: (Amounts & { member_id: number })[];
  by_zone: { zone: Zone | 'unassigned'; value_cents: number; share_bp: number }[];
  by_asset_class: {
    asset_class: AssetClass | 'unassigned';
    value_cents: number;
    share_bp: number;
  }[];
  evolution: { month: string; total_cents: number }[];
}

export interface PortfolioChange {
  id: number;
  portfolio: Portfolio;
}

export type InvestmentPatch = Partial<
  Pick<
    Investment,
    | 'name'
    | 'type'
    | 'owner_id'
    | 'value_cents'
    | 'monthly_contribution_cents'
    | 'note'
    | 'zones'
    | 'asset_classes'
  >
>;
