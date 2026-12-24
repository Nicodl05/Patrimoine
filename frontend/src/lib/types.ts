/** Mirrors the budget and auth schemas of backend/openapi.json. Money is integer cents. */
export type Frequency = 'monthly' | 'quarterly' | 'annual';
export type SplitMode = 'equal' | 'income' | 'fixed' | 'percent';
export type BoxKind = 'income' | 'tax' | 'housing' | 'saving';
export type Status = 'green' | 'orange' | 'red';
export type RemainderLevel = 'negative' | 'low' | 'ok';

export interface Member {
  id: number;
  name: string;
  color: string;
}

export interface Share {
  member_id: number;
  amount_cents: number;
}

export interface PercentShare {
  member_id: number;
  share_bp: number;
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
  percent_shares: PercentShare[] | null;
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
  remainder_level: RemainderLevel;
}

export interface Slice {
  box_id: number;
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
  percent_shares?: PercentShare[] | null;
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
  | 'pea'
  | 'livret_a'
  | 'ldds'
  | 'livret_jeune'
  | 'livret'
  | 'assurance_vie'
  | 'cto'
  | 'scpi'
  | 'crypto'
  | 'real_estate'
  | 'other';

export type Zone = 'france' | 'europe_ex_france' | 'usa' | 'asia_pacific' | 'emerging' | 'other';
export type AssetClass = 'equity' | 'real_estate' | 'bonds' | 'euro_fund' | 'cash' | 'other';

/** Basis points per bucket, typed by hand. */
export type Allocation<K extends string> = Partial<Record<K, number>>;

export interface Snapshot {
  date: string;
  value_cents: number;
}

export type BalanceMode = 'auto' | 'manual';

export interface PropertyInfo {
  purchase_date: string | null;
  notary_fees_cents: number | null;
  surface_m2: string | null;
  home_insurer: string | null;
  home_insurance_cents: number | null;
  home_insurance_frequency: Frequency | null;
}

export interface Investment {
  /** Real estate only. */
  property: PropertyInfo | null;
  home_insurance_monthly_cents: number | null;
  /** Common items only; null: half each. */
  ownership: PercentShare[] | null;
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
  purchase_price_cents: number | null;
  wealth_class: WealthClass;
  lines: HoldingLine[];
  gain_cents: number | null;
  gain_bp: number | null;
}

export type WealthClass =
  'cash' | 'pea' | 'cto' | 'scpi' | 'real_estate' | 'crypto' | 'assurance_vie' | 'other' | 'loan';
export type LineKind = 'security' | 'cash';

/** Quantities and prices are exact decimal texts. */
export interface HoldingLine {
  id: number;
  kind: LineKind;
  name: string;
  isin: string | null;
  quantity: string | null;
  unit_cost: string | null;
  last_price: string | null;
  price_date: string | null;
  price_source: 'manual' | 'csv' | null;
  cash_cents: number | null;
  value_cents: number;
  cost_cents: number | null;
  gain_cents: number | null;
  gain_bp: number | null;
}

export interface RepaymentOption {
  line_id: number;
  label: string;
  box_name: string;
}

export interface Loan {
  /** The chosen budget line; null: found automatically. */
  repayment_line_id: number | null;
  repayment: { line_id: number; label: string; monthly_cents: number; automatic: boolean } | null;
  /** Common items only; null: the default, which may follow the property. */
  ownership: PercentShare[] | null;
  effective_ownership: PercentShare[];
  id: number;
  name: string;
  owner_id: number | null;
  remaining_cents: number;
  monthly_payment_cents: number | null;
  note: string;
  history: Snapshot[];
  lender: string | null;
  principal_cents: number | null;
  rate_bp: number | null;
  start_date: string | null;
  duration_months: number | null;
  borrower_insurer: string | null;
  borrower_insurance_cents: number | null;
  balance_mode: BalanceMode;
  /** null when the terms are incomplete. */
  computed: {
    monthly_payment_cents: number;
    remaining_cents: number;
    repaid_cents: number;
    interest_remaining_cents: number;
    end_date: string;
  } | null;
}

export interface WealthHolding {
  kind: 'investment' | 'loan';
  id: number;
  name: string;
  owner_id: number | null;
  value_cents: number;
  share_bp: number | null;
  change_cents: number | null;
  is_new: boolean;
}

export interface WealthClassSummary {
  wealth_class: WealthClass;
  value_cents: number;
  share_bp: number | null;
  change_cents: number | null;
  new_count: number;
  holdings: WealthHolding[];
}

export interface Wealth {
  assets_cents: number;
  debt_cents: number;
  net_cents: number;
  debt_share_bp: number | null;
  change_cents: number | null;
  new_count: number;
  comparable_from: string | null;
  classes: WealthClassSummary[];
  real_estate: {
    value_cents: number;
    debt_cents: number;
    equity_cents: number;
    purchase_price_cents: number | null;
  };
  members: { member_id: number; assets_cents: number; debt_cents: number; net_cents: number }[];
}

export interface BrokerRow {
  line_number: number;
  name: string;
  isin: string;
  quantity: string | null;
  unit_cost: string | null;
  last_price: string | null;
  value_cents: number | null;
  status: 'new' | 'changed' | 'unchanged' | 'error';
  line_id: number | null;
  errors: string[];
  warnings: string[];
}

export interface BrokerPreview {
  valid: boolean;
  errors: string[];
  rows: BrokerRow[];
  absent: {
    line_id: number;
    name: string;
    isin: string;
    quantity: string;
    value_cents: number;
  }[];
  price_date: string;
  new_count: number;
  changed_count: number;
  unchanged_count: number;
  current_value_cents: number;
  new_value_cents: number;
  replaces_manual_value: boolean;
}

export interface BrokerResult {
  created_count: number;
  updated_count: number;
  unchanged_count: number;
  removed_line_ids: number[];
  portfolio: Portfolio;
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
  loans: Loan[];
  repayment_line_options: RepaymentOption[];
  wealth: Wealth;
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
    | 'purchase_price_cents'
    | 'ownership'
  >
>;
