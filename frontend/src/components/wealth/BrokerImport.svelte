<script lang="ts">
  import { ApiError, request } from '../../lib/api';
  import { adopt, write } from '../../lib/budget.svelte';
  import { formatDecimal } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { today } from '../../lib/invest';
  import { session, signedOut } from '../../lib/session.svelte';
  import type { BrokerPreview, BrokerResult, Investment } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import Icon from '../Icon.svelte';

  let { investment }: { investment: Investment } = $props();

  // Above the server's own limit, which it explains itself.
  const MAX_CHARS = 150_000;

  let content = '';
  let fileName = $state('');
  let priceDate = $state(today());
  let preview = $state.raw<BrokerPreview | null>(null);
  let result = $state.raw<BrokerResult | null>(null);
  /** Absent lines to delete: none by default. */
  let removed = $state<number[]>([]);
  let undone = $state(false);
  let error = $state('');
  let busy = $state(false);
  let input = $state<HTMLInputElement>();

  function clear() {
    preview = result = null;
    content = error = fileName = '';
    removed = [];
    undone = false;
  }

  async function run(action: () => Promise<void>) {
    busy = true;
    error = '';
    try {
      await action();
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) signedOut();
      error = (cause instanceof ApiError && cause.message) || fr.import.failed;
    } finally {
      busy = false;
    }
  }

  const body = () => ({
    investment_id: investment.id,
    content,
    price_date: priceDate || null,
  });

  const analyse = () =>
    run(async () => {
      preview = null;
      preview = await request<BrokerPreview>(
        'POST',
        '/api/investments/import/preview',
        body(),
        session.csrf,
      );
      removed = [];
    });

  async function read(file: File) {
    clear();
    fileName = file.name;
    let text: string;
    try {
      // A leading BOM is kept: the server handles it.
      const decoder = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true });
      text = decoder.decode(await file.arrayBuffer());
    } catch {
      error = fr.import.notUtf8;
      return;
    }
    if (text.length > MAX_CHARS) {
      error = fr.import.tooBig;
      return;
    }
    content = text;
    await analyse();
  }

  function onchange() {
    const file = input?.files?.[0];
    // Emptied so that choosing the corrected file again is noticed.
    if (file) void read(file).then(() => input && (input.value = ''));
  }

  const confirm = () =>
    run(async () => {
      const done = await request<BrokerResult>(
        'POST',
        '/api/investments/import/confirm',
        { ...body(), delete_line_ids: removed },
        session.csrf,
      );
      clear();
      result = done;
      await adopt({ portfolio: done.portfolio });
    });

  async function undo(ids: number[]) {
    busy = true;
    const answers = await Promise.all(
      ids.map((id) => write('POST', `/api/holding-lines/${id}/restore`)),
    );
    busy = false;
    undone = answers.every((answer) => answer.ok);
    if (!undone)
      error = answers.find((answer) => !answer.ok && answer.message) ? fr.import.failed : '';
  }
</script>

<div class="mt-2 grid gap-3">
  <p class="text-sm text-muted">{fr.broker.intro(investment.name)}</p>
  <label class="grid gap-1 text-sm text-muted">
    {fr.broker.priceDate}
    <input
      class="field"
      type="date"
      min="2000-01-01"
      max={today()}
      bind:value={priceDate}
      onchange={() => content && void analyse()}
    />
  </label>
  <!-- The native control speaks the browser's language: it is hidden under a French button. -->
  <label
    class="btn-secondary relative has-focus-visible:outline-2 has-focus-visible:outline-offset-2
      has-focus-visible:outline-accent has-disabled:opacity-40"
  >
    {fr.import.file}
    <input
      bind:this={input}
      type="file"
      accept=".csv,text/csv"
      class="absolute inset-0 size-full cursor-pointer opacity-0"
      disabled={busy}
      {onchange}
    />
  </label>
  {#if fileName}<p class="text-sm break-all text-muted">{fileName}</p>{/if}
  {#if busy}<p class="text-sm text-muted" role="status">{fr.import.reading}</p>{/if}
  {#if error}<p class="text-sm font-semibold text-bad" role="alert">{error}</p>{/if}

  {#if result}
    <div class="rounded-xl border border-line p-4" role="status">
      <p class="font-semibold text-ok">
        {fr.broker.done(result.created_count, result.updated_count, result.removed_line_ids.length)}
      </p>
      {#if undone}
        <p class="mt-2 text-sm">{fr.broker.undone}</p>
      {:else if result.removed_line_ids.length}
        {const ids = $derived(result.removed_line_ids)}
        <button
          type="button"
          class="btn-secondary mt-3"
          disabled={busy}
          onclick={() => void undo(ids)}
        >
          {fr.broker.undo}
        </button>
      {/if}
    </div>
  {/if}

  {#if preview}
    {#if preview.errors.length}
      <div class="text-sm text-bad" role="alert">
        <p class="font-semibold">{fr.import.fileErrors}</p>
        <ul class="list-disc pl-5">
          {#each preview.errors as message, index (index)}<li>{message}</li>{/each}
        </ul>
      </div>
    {/if}
    <p class="text-sm" data-testid="broker-counts">
      {fr.broker.counts(preview.new_count, preview.changed_count, preview.unchanged_count)}
    </p>
    <!-- Focusable: the list scrolls on its own. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <ul
      class="max-h-64 overflow-y-auto rounded-xl border border-line"
      tabindex="0"
      aria-label={fr.import.rows(preview.rows.length)}
    >
      {#each preview.rows as row (row.line_number)}
        <li class="border-b border-line px-3 py-2 last:border-b-0">
          <div class="flex items-baseline justify-between gap-3">
            <p class="min-w-0 font-semibold break-words">{row.name || '—'}</p>
            <p class="font-semibold whitespace-nowrap"><Amount cents={row.value_cents} /></p>
          </div>
          <p class="text-xs text-muted">
            {fr.import.row(row.line_number)} · {row.isin} · {fr.broker.status[row.status]}
            {#if row.quantity}· {fr.wealth.quantity} {formatDecimal(row.quantity)}{/if}
          </p>
          {#each row.warnings as message, index (index)}
            <p class="flex items-center gap-1 text-xs font-semibold text-warn">
              <Icon name="warning" class="size-4 shrink-0" />{message}
            </p>
          {/each}
          {#each row.errors as message, index (index)}
            <p class="text-sm font-semibold text-bad">{message}</p>
          {/each}
        </li>
      {/each}
    </ul>
    {#if preview.absent.length}
      <fieldset>
        <legend class="mb-1 text-sm font-semibold">{fr.broker.absent}</legend>
        {#each preview.absent as item (item.line_id)}
          <label class="flex min-h-11 cursor-pointer items-center gap-3 border-t border-line">
            <input
              type="checkbox"
              class="size-5 shrink-0 accent-accent"
              value={item.line_id}
              bind:group={removed}
            />
            <span class="min-w-0 flex-1 break-words">{fr.broker.absentLine(item.name)}</span>
            <span class="whitespace-nowrap"><Amount cents={item.value_cents} /></span>
          </label>
        {/each}
      </fieldset>
    {/if}
    <dl class="text-sm">
      <div class="flex justify-between gap-3">
        <dt class="text-muted">{fr.broker.current}</dt>
        <dd class="whitespace-nowrap"><Amount cents={preview.current_value_cents} /></dd>
      </div>
      <div class="flex justify-between gap-3">
        <dt class="text-muted">
          {preview.absent.length ? fr.broker.nextIfRemoved : fr.broker.next}
        </dt>
        <dd class="whitespace-nowrap"><Amount cents={preview.new_value_cents} /></dd>
      </div>
    </dl>
    {#if preview.replaces_manual_value}
      <p class="rounded-xl bg-soft px-4 py-3 text-sm">{fr.broker.replaces}</p>
    {/if}
    {#if !preview.valid}<p class="text-sm text-bad">{fr.import.invalid}</p>{/if}
    <div class="flex flex-wrap justify-end gap-2">
      <button type="button" class="btn-secondary" onclick={clear}>{fr.import.cancel}</button>
      <button
        type="button"
        class="btn-primary"
        disabled={busy || !preview.valid}
        onclick={() => void confirm()}
      >
        {fr.import.confirm}
      </button>
    </div>
  {/if}
</div>
