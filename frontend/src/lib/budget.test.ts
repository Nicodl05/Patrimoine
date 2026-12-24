import { beforeEach, describe, expect, it, vi } from 'vitest';
import { discard, pendingLines, pendingPatch, retry, store, write } from './budget.svelte';
import { session } from './session.svelte';

const budget = { boxes: [], members: [] };
const answer = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
const saved = () => Promise.resolve(answer(200, { id: 7, budget }));

const fetchMock = vi.fn<typeof fetch>();
vi.stubGlobal('fetch', fetchMock);

beforeEach(() => {
  discard();
  store.refused = '';
  session.status = 'ready';
  session.csrf = 'token';
  fetchMock.mockReset();
});

describe('write queue', () => {
  it('sends the CSRF token and takes the budget of the answer', async () => {
    fetchMock.mockImplementation(saved);
    await expect(write('POST', '/api/lines', { name: 'a' })).resolves.toEqual({ ok: true, id: 7 });
    expect(fetchMock.mock.calls[0]?.[1]?.headers).toMatchObject({ 'X-CSRF-Token': 'token' });
    expect(store.budget).toEqual(budget);
    expect(store.status).toBe('saved');
  });

  it('keeps the typed values until a retry succeeds, in order', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('offline'));
    const first = write('PATCH', '/api/lines/1', {}, { lineId: 1, patch: { name: 'Loyer' } });
    const second = write(
      'POST',
      '/api/lines',
      {},
      { newLine: { box_id: 2, name: 'Eau', amount_cents: 100, frequency: 'monthly' } },
    );
    await vi.waitFor(() => {
      expect(store.status).toBe('failed');
    });
    expect(pendingPatch(1)).toEqual({ name: 'Loyer' });
    expect(pendingLines(2)).toHaveLength(1);
    expect(fetchMock).toHaveBeenCalledTimes(1);

    fetchMock.mockImplementation(saved);
    retry();
    await Promise.all([first, second]);
    expect(fetchMock.mock.calls.map((call) => call[0])).toEqual([
      '/api/lines/1',
      '/api/lines/1',
      '/api/lines',
    ]);
    expect(pendingPatch(1)).toEqual({});
  });

  it('drops a refused write and reports the message', async () => {
    fetchMock.mockResolvedValueOnce(answer(422, { title: 'Libellé trop long' }));
    await expect(write('PATCH', '/api/lines/1', {})).resolves.toEqual({
      ok: false,
      message: 'Libellé trop long',
    });
    expect(store.refused).toBe('Libellé trop long');
  });

  it('keeps the write when the session expired', async () => {
    fetchMock.mockResolvedValueOnce(answer(401, { title: 'Authentification requise' }));
    void write('PATCH', '/api/lines/3', {}, { lineId: 3, patch: { amount_cents: 5 } });
    await vi.waitFor(() => {
      expect(session.status).toBe('anonymous');
    });
    expect(pendingPatch(3)).toEqual({ amount_cents: 5 });
  });
});
