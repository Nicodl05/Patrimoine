/*
 * The budget and the portfolio as the server computed them, and the queue of writes.
 * Writes run one at a time so answers never arrive out of order. When one cannot reach
 * the server it stays queued, with what was typed, until the user retries or gives up.
 */
import { ApiError, request, type Method } from './api';
import { session, signedOut } from './session.svelte';
import type {
  Budget,
  Change,
  InvestmentPatch,
  LinePatch,
  Portfolio,
  PortfolioChange,
} from './types';

export interface Draft {
  /** Existing line being changed. */
  lineId?: number;
  patch?: LinePatch;
  /** Line being created. */
  newLine?: { box_id: number; name: string; amount_cents: number };
  /** Existing investment being changed. */
  investmentId?: number;
  investment?: InvestmentPatch;
}

export type Result = { ok: true; id: number | null } | { ok: false; message: string };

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
}

export const store = $state<Store>({
  budget: null,
  loadFailed: false,
  portfolio: null,
  portfolioFailed: false,
  status: 'idle',
  /** Message of the last write the server refused. */
  refused: '',
});

let queue = $state.raw<Write[]>([]);
let running = false;

export function pendingPatch(lineId: number): LinePatch {
  const patches = queue.filter((w) => w.draft.lineId === lineId).map((w) => w.draft.patch);
  return Object.assign({}, ...patches) as LinePatch;
}

export function pendingLines(boxId: number): NonNullable<Draft['newLine']>[] {
  return queue.flatMap((w) => (w.draft.newLine?.box_id === boxId ? [w.draft.newLine] : []));
}

export async function loadBudget(): Promise<void> {
  store.loadFailed = false;
  try {
    const budget = await request<Budget>('GET', '/api/budget');
    // A write that finished meanwhile carries a newer snapshot.
    if (queue.length === 0) store.budget = budget;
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
    const portfolio = await request<Portfolio>('GET', '/api/investments');
    // With writes pending, only fill a blank: their answers bring the newer portfolio.
    if (queue.length === 0 || !store.portfolio) store.portfolio = portfolio;
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) signedOut();
    else store.portfolioFailed = true;
  }
}

export function write(
  method: Method,
  path: string,
  body?: unknown,
  draft: Draft = {},
): Promise<Result> {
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
      if ('portfolio' in change) store.portfolio = change.portfolio;
      else store.budget = change.budget;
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
      item.done({ ok: false, message });
    }
  }
  running = false;
  store.status = store.refused ? 'idle' : 'saved';
}
