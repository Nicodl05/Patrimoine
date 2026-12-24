/*
 * The budget and the portfolio as the server computed them, and the queue of writes.
 * Writes run one at a time so answers never arrive out of order. When one cannot reach
 * the server it stays queued, with what was typed, until the user retries or gives up.
 */
import { ApiError, request, type Method } from './api';
import { chooseScope, scope, scoped } from './scope.svelte';
import {
  refresh,
  simulate,
  simulated,
  simulation,
  simulationDrafts,
  stop,
} from './simulation.svelte';
import { session, signedOut } from './session.svelte';
import type {
  Box,
  Budget,
  Change,
  Frequency,
  InvestmentPatch,
  Line,
  LinePatch,
  PercentShare,
  Portfolio,
  PortfolioChange,
  Share,
  SplitMode,
} from './types';

export interface Draft {
  /** Existing line being changed. */
  lineId?: number;
  patch?: LinePatch;
  /** Line being created. */
  newLine?: {
    box_id: number;
    name: string;
    /** Left out when the members' amounts are typed: the server totals them. */
    amount_cents?: number;
    frequency: Frequency;
    split_mode?: SplitMode;
    fixed_shares?: Share[];
    percent_shares?: PercentShare[];
  };
  /** Existing investment being changed. */
  investmentId?: number;
  investment?: InvestmentPatch;
  /** New order of the lines of a box. */
  order?: { boxId: number; lineIds: number[] };
}

export type Result =
  { ok: true; id: number | null } | { ok: false; message: string; field?: string };

interface Write {
  method: Method;
  path: string;
  body: unknown;
  draft: Draft;
  done: (result: Result) => void;
}

interface Store {
  budget: Budget | null;
  loadFailed: boolean;
  portfolio: Portfolio | null;
  portfolioFailed: boolean;
  status: 'idle' | 'saving' | 'saved' | 'failed';
  /** Message of the last write the server refused. */
  refused: string;
  /** Lines per box for the whole household, known while one member is shown. */
  lineCounts: Record<number, number>;
}

export const store = $state<Store>({
  budget: null,
  loadFailed: false,
  portfolio: null,
  portfolioFailed: false,
  status: 'idle',
  /** Message of the last write the server refused. */
  refused: '',
  lineCounts: {},
});

let queue = $state.raw<Write[]>([]);
let running = false;

/** What the budget pages show: the simulation when there is one. */
export const shownBudget = (): Budget | null => simulated() ?? store.budget;

const drafts = (): Draft[] => [...queue.map((w) => w.draft), ...simulationDrafts()];

export function pendingPatch(lineId: number): LinePatch {
  const patches = drafts()
    .filter((draft) => draft.lineId === lineId)
    .map((draft) => draft.patch);
  return Object.assign({}, ...patches) as LinePatch;
}

export function pendingLines(boxId: number): NonNullable<Draft['newLine']>[] {
  return drafts().flatMap((draft) => (draft.newLine?.box_id === boxId ? [draft.newLine] : []));
}

/** The lines of a box, in the order still waiting for the server if there is one. */
export function orderedLines(box: Box): Line[] {
  const order = drafts().findLast((draft) => draft.order?.boxId === box.id)?.order?.lineIds;
  if (!order) return box.lines;
  return box.lines.toSorted((a, b) => order.indexOf(a.id) - order.indexOf(b.id));
}

/** The server wants every line of the box: a member's view may hide some. */
export function canReorder(box: Box): boolean {
  if (box.lines.length < 2 || pendingLines(box.id).length) return false;
  if (scope.member === null) return true;
  return !simulation.active && store.lineCounts[box.id] === box.lines.length;
}

export function reorderLines(boxId: number, lineIds: number[]): void {
  const path = `/api/budget/boxes/${boxId}/lines/reorder`;
  void write('POST', path, { line_ids: lineIds }, { order: { boxId, lineIds } });
}

function countLines(household: Budget): void {
  store.lineCounts = Object.fromEntries(household.boxes.map((box) => [box.id, box.lines.length]));
}

/** The payload for whoever is selected, or null when the choice changed meanwhile. */
async function fetchScoped<T extends Budget | Portfolio>(path: string): Promise<T | null> {
  const member = scope.member;
  try {
    const payload = await request<T>('GET', scoped(path, member));
    if (member !== scope.member) return null;
    if (payload.members.length > 1) scope.members = payload.members;
    return payload;
  } catch (error) {
    // A remembered member the server no longer knows: back to the household.
    if (member === null || !(error instanceof ApiError) || ![404, 422].includes(error.status))
      throw error;
    chooseScope(null);
    return fetchScoped<T>(path);
  }
}

export async function loadBudget(): Promise<void> {
  store.loadFailed = false;
  refresh();
  try {
    const budget = await fetchScoped<Budget>('/api/budget');
    // A write that finished meanwhile carries a newer snapshot.
    if (budget && queue.length === 0) store.budget = budget;
    if (scope.member !== null) countLines(await request<Budget>('GET', '/api/budget'));
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) signedOut();
    else store.loadFailed = true;
  }
}

export function pendingInvestment(id: number): InvestmentPatch {
  const patches = queue.filter((w) => w.draft.investmentId === id).map((w) => w.draft.investment);
  return Object.assign({}, ...patches) as InvestmentPatch;
}

export async function loadPortfolio(): Promise<void> {
  store.portfolioFailed = false;
  try {
    const portfolio = await fetchScoped<Portfolio>('/api/investments');
    // With writes pending, only fill a blank: their answers bring the newer portfolio.
    if (portfolio && (queue.length === 0 || !store.portfolio)) store.portfolio = portfolio;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) signedOut();
    else store.portfolioFailed = true;
  }
}

/** Writes answer with the household's figures: a member's view is read again. */
export async function adopt(change: { budget: Budget } | { portfolio: Portfolio }): Promise<void> {
  if (scope.member === null) {
    if ('portfolio' in change) store.portfolio = change.portfolio;
    else store.budget = change.budget;
    return;
  }
  if ('budget' in change) countLines(change.budget);
  try {
    if ('portfolio' in change) {
      const portfolio = await fetchScoped<Portfolio>('/api/investments');
      if (portfolio) store.portfolio = portfolio;
    } else {
      const budget = await fetchScoped<Budget>('/api/budget');
      if (budget) store.budget = budget;
    }
  } catch {
    // The write itself went through: only the screen is stale.
    if ('portfolio' in change) store.portfolioFailed = true;
    else store.loadFailed = true;
  }
}

export function write(
  method: Method,
  path: string,
  body?: unknown,
  draft: Draft = {},
): Promise<Result> {
  const simulating = simulation.active ? simulate(method, path, body, draft) : undefined;
  if (simulating) return simulating;
  return new Promise((done) => {
    queue = [...queue, { method, path, body, draft, done }];
    if (store.status !== 'failed') void run();
  });
}

export function retry(): void {
  if (queue.length) void run();
}

/** Gives up every unsaved change. */
export function discard(): void {
  const dropped = queue;
  queue = [];
  store.status = 'idle';
  for (const item of dropped) item.done({ ok: false, message: '' });
}

export function reset(): void {
  discard();
  stop();
  store.budget = null;
  store.portfolio = null;
  store.refused = '';
}

// Network, server and throttling errors can succeed later; so can an expired session.
function canRetry(status: number): boolean {
  return status === 0 || status >= 500 || [401, 403, 408, 429].includes(status);
}

async function run(): Promise<void> {
  if (running) return;
  running = true;
  store.status = 'saving';
  store.refused = '';
  for (let item = queue[0]; item; item = queue[0]) {
    try {
      const change = await request<Change | PortfolioChange>(
        item.method,
        item.path,
        item.body,
        session.csrf,
      );
      if (queue[0] !== item) continue; // discarded while in flight
      await adopt(change);
      queue = queue.slice(1);
      item.done({ ok: true, id: change.id });
    } catch (error) {
      if (queue[0] !== item) continue;
      const status = error instanceof ApiError ? error.status : 0;
      if (canRetry(status)) {
        store.status = 'failed';
        running = false;
        if (status === 401 || status === 403) signedOut();
        return;
      }
      const message = error instanceof Error ? error.message : '';
      store.refused = message;
      queue = queue.slice(1);
      const field = error instanceof ApiError ? error.field : '';
      item.done({ ok: false, message, ...(field && { field }) });
    }
  }
  running = false;
  store.status = store.refused ? 'idle' : 'saved';
}
