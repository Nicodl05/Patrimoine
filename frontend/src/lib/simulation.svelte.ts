/*
 * Simulation: budget edits are kept as operations and the server computes the budget they
 * would give. Nothing is written until the operations are applied.
 */
import { ApiError, request, type Method } from './api';
import { scope } from './scope.svelte';
import { session, signedOut } from './session.svelte';
import type { Budget, LinePatch } from './types';
import type { Draft, Result } from './budget.svelte';

type Data = Record<string, unknown>;

export type Operation =
  | { op: 'box.create'; temp_id: number; data: Data }
  | { op: 'box.update'; id: number; data: Data }
  | { op: 'box.delete'; id: number; lines?: string; target_box_id?: number }
  | { op: 'box.duplicate'; id: number; temp_id: number }
  | { op: 'box.reorder'; box_ids: number[] }
  | { op: 'line.create'; temp_id: number; data: Data }
  | { op: 'line.update'; id: number; data: LinePatch }
  | { op: 'line.delete'; id: number }
  | { op: 'line.reorder'; box_id: number; line_ids: number[] };

interface Entry {
  op: Operation;
  draft: Draft;
  /** Set until the server has computed this operation. */
  done: ((result: Result) => void) | null;
}

export interface Failure {
  message: string;
  /** Operation the server refused, when it said which one. */
  entry: Entry | null;
}

const DELAY = 150;

export const simulation = $state<{
  active: boolean;
  applying: boolean;
  failure: Failure | null;
}>({ active: false, applying: false, failure: null });

let entries = $state.raw<Entry[]>([]);
let view = $state.raw<Budget | null>(null);
let timer: ReturnType<typeof setTimeout> | undefined;
let sequence = 0;
let lastId = 0;

export const changes = (): number => entries.length;

/** The simulated budget; null outside a simulation or before the first answer. */
export const simulated = (): Budget | null => (simulation.active ? view : null);

/** Edits still being computed, shown as typed meanwhile. */
export const simulationDrafts = (): Draft[] =>
  entries.flatMap((entry) => (entry.done ? [entry.draft] : []));

export function start(): void {
  simulation.active = true;
}

export function stop(): void {
  const dropped = entries;
  clearTimeout(timer);
  sequence++;
  lastId = 0;
  entries = [];
  view = null;
  simulation.active = false;
  simulation.applying = false;
  simulation.failure = null;
  for (const entry of dropped) entry.done?.({ ok: false, message: '' });
}

export function refresh(): void {
  if (!simulation.active) return;
  clearTimeout(timer);
  sequence++;
  timer = setTimeout(() => void compute(), DELAY);
}

export function removeEntry(entry: Entry): void {
  entries = entries.filter((item) => item !== entry);
  simulation.failure = null;
  refresh();
}

/** Turns a budget write into an operation; undefined when the path is not one of the budget. */
export function simulate(
  method: Method,
  path: string,
  body: unknown,
  draft: Draft,
): Promise<Result> | undefined {
  const [pathname = '', query = ''] = path.split('?');
  const [, , kind, key, action] = pathname.split('/');
  const reordered = /^\/api\/budget\/boxes\/(-?\d+)\/lines\/reorder$/.exec(pathname)?.[1];
  if (reordered) {
    const { line_ids } = body as { line_ids: number[] };
    return enqueue({ op: 'line.reorder', box_id: Number(reordered), line_ids }, draft, null);
  }
  if (kind !== 'boxes' && kind !== 'lines') return undefined;
  const id = Number(key);
  const data = body as Data;
  let op: Operation;
  let created: number | null = null;

  if (action === 'restore') {
    // Undo: forget the deletion.
    const name = kind === 'boxes' ? 'box.delete' : 'line.delete';
    const index = entries.findLastIndex((item) => item.op.op === name && item.op.id === id);
    const found = entries[index];
    if (found) {
      // A later order of that box ignores the line brought back: forget it too.
      entries = entries.filter(
        ({ op }, at) => at <= index || op.op !== 'line.reorder' || op.line_ids.includes(id),
      );
      removeEntry(found);
    }
    return Promise.resolve({ ok: true, id });
  }
  if (action === 'duplicate') {
    created = --lastId;
    op = { op: 'box.duplicate', id, temp_id: created };
  } else if (key === 'order') {
    op = { op: 'box.reorder', box_ids: (body as { box_ids: number[] }).box_ids };
  } else if (method === 'POST') {
    created = --lastId;
    op = { op: kind === 'boxes' ? 'box.create' : 'line.create', temp_id: created, data };
  } else if (method === 'PATCH') {
    op = { op: kind === 'boxes' ? 'box.update' : 'line.update', id, data };
  } else if (kind === 'lines') {
    op = { op: 'line.delete', id };
  } else {
    const lines = /\blines=(\w+)/.exec(query)?.[1];
    const target = /\btarget_box_id=(-?\d+)/.exec(query)?.[1];
    op = {
      op: 'box.delete',
      id,
      ...(lines && { lines }),
      ...(target && { target_box_id: Number(target) }),
    };
  }

  return enqueue(op, draft, created);
}

function enqueue(op: Operation, draft: Draft, created: number | null): Promise<Result> {
  return new Promise((resolve) => {
    const done = (result: Result) => {
      resolve(result.ok ? { ok: true, id: created } : result);
    };
    entries = [...entries, { op, draft, done }];
    simulation.failure = null;
    refresh();
  });
}

function fail(error: unknown): Failure | null {
  const status = error instanceof ApiError ? error.status : 0;
  if (status === 401 || status === 403) {
    signedOut();
    return null;
  }
  const index = error instanceof ApiError ? error.operation : null;
  return {
    message: error instanceof Error ? error.message : '',
    entry: index === null ? null : (entries[index] ?? null),
  };
}

async function compute(): Promise<void> {
  const mine = sequence;
  const sent = entries;
  try {
    const budget = await request<Budget>(
      'POST',
      '/api/budget/simulate',
      {
        operations: sent.map((entry) => entry.op),
        ...(scope.member !== null && { member: scope.member }),
      },
      session.csrf,
    );
    if (mine !== sequence) return;
    view = budget;
    simulation.failure = null;
    const waiting = sent.flatMap((entry) => (entry.done ? [entry.done] : []));
    for (const entry of sent) entry.done = null;
    entries = [...entries];
    for (const done of waiting) done({ ok: true, id: null });
  } catch (error) {
    if (mine !== sequence) return;
    const failure = fail(error);
    const refused = failure?.entry;
    if (refused?.done) {
      // The edit just made: give it back, as in normal mode.
      const { done } = refused;
      removeEntry(refused);
      done({ ok: false, message: failure?.message ?? '' });
    } else simulation.failure = failure;
  }
}

/** Saves every operation at once. The new household budget, or null when refused. */
export async function apply(): Promise<Budget | null> {
  simulation.applying = true;
  simulation.failure = null;
  try {
    const budget = await request<Budget>(
      'POST',
      '/api/budget/apply',
      { operations: entries.map((entry) => entry.op) },
      session.csrf,
    );
    stop();
    return budget;
  } catch (error) {
    simulation.failure = fail(error);
    simulation.applying = false;
    return null;
  }
}
