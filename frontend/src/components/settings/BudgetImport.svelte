<script lang="ts">
  import { ApiError, request } from '../../lib/api';
  import { adopt, store } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { followLink, PATHS } from '../../lib/router.svelte';
  import { session, signedOut } from '../../lib/session.svelte';
  import { simulation } from '../../lib/simulation.svelte';
  import type { ImportPreview, ImportResult } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import Icon from '../Icon.svelte';

  // Above the server's own limit, which it explains itself.
  const MAX_CHARS = 250_000;

  let content = '';
  let fileName = $state('');
  let preview = $state.raw<ImportPreview | null>(null);
  let result = $state.raw<ImportResult | null>(null);
  let create = $state(false);
  let error = $state('');
  let busy = $state(false);
  let input = $state<HTMLInputElement>();

  const members = $derived(store.budget?.members ?? []);
  const nameOf = (id: number | null) =>
    members.find((member) => member.id === id)?.name ?? fr.budget.common;

  function clear() {
    preview = result = null;
    content = error = fileName = '';
    create = false;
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
    await run(async () => {
      // Member names for the preview.
      store.budget ??= await request('GET', '/api/budget');
      preview = await request<ImportPreview>(
        'POST',
        '/api/budget/import/preview',
        { content },
        session.csrf,
      );
    });
  }

  function onchange() {
    const file = input?.files?.[0];
    // Emptied so that choosing the corrected file again is noticed.
    if (file) void read(file).then(() => input && (input.value = ''));
  }

  const confirm = () =>
    run(async () => {
      const done = await request<ImportResult>(
        'POST',
        '/api/budget/import/confirm',
        { content, create_missing_boxes: create },
        session.csrf,
      );
      clear();
      result = done;
      await adopt({ budget: done.budget });
    });
</script>

<section class="card">
  <h2 class="card-title">{fr.import.title}</h2>
  <p class="mt-1 text-sm text-muted">{fr.import.intro}</p>
  <p class="mt-3 rounded-xl bg-soft px-4 py-3 text-sm">{fr.import.warning}</p>
  <div class="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1">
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
        disabled={busy || simulation.active}
        {onchange}
      />
    </label>
    <p class="min-w-0 text-sm break-all text-muted">{fileName}</p>
  </div>
  {#if simulation.active}<p class="mt-3 text-sm text-warn">{fr.sim.noImport}</p>{/if}
  {#if busy}<p class="mt-3 text-sm text-muted" role="status">{fr.import.reading}</p>{/if}
  {#if error}<p class="mt-3 text-sm font-semibold text-bad" role="alert">{error}</p>{/if}

  {#if result}
    <div class="mt-4 rounded-xl border border-line p-4" role="status">
      <p class="font-semibold text-ok">
        {fr.import.done(result.imported_count, result.replaced_count)}
      </p>
      {#if result.created_boxes.length}
        <p class="mt-1 text-sm">{fr.import.created} {result.created_boxes.join(', ')}</p>
      {/if}
      <a
        class="btn-secondary mt-3"
        href={PATHS.budget}
        onclick={(event) => {
          followLink(event, 'budget');
        }}
      >
        {fr.import.seeBudget}
      </a>
    </div>
  {/if}

  {#if preview}
    {#if preview.errors.length}
      <div class="mt-4 text-sm text-bad" role="alert">
        <p class="font-semibold">{fr.import.fileErrors}</p>
        <ul class="list-disc pl-5">
          {#each preview.errors as message, index (index)}<li>{message}</li>{/each}
        </ul>
      </div>
    {/if}
    <h3 class="card-title mt-5">{fr.import.rows(preview.rows.length)}</h3>
    <!-- Focusable: the list scrolls on its own. -->
    <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
    <ul
      class="mt-2 max-h-[26rem] overflow-y-auto rounded-xl border border-line"
      tabindex="0"
      aria-label={fr.import.rows(preview.rows.length)}
    >
      {#each preview.rows as row (row.line_number)}
        <li class="border-b border-line px-3 py-2 last:border-b-0">
          <div class="flex items-baseline justify-between gap-3">
            <p class="min-w-0 font-semibold break-words">{row.label || '—'}</p>
            <p class="font-semibold whitespace-nowrap">
              <Amount cents={row.amount_cents} />{fr.budget.per[row.frequency]}
            </p>
          </div>
          <p
            class="flex flex-wrap text-xs text-muted [&>span+span]:before:mx-1 [&>span+span]:before:content-['·']"
          >
            <span>{fr.import.row(row.line_number)}</span>
            <span>
              {row.box_name}
              {#if row.box_id === null && !row.errors.length}({fr.import.newBox}){/if}
            </span>
            <span>{nameOf(row.owner_id)}</span>
            {#if row.owner_id === null}<span>{fr.line.splits[row.split_mode]}</span>{/if}
            {#each row.fixed_shares ?? [] as share (share.member_id)}
              <span>{nameOf(share.member_id)} <Amount cents={share.amount_cents} /></span>
            {/each}
            {#if row.frequency !== 'monthly'}
              <span><Amount cents={row.monthly_cents} />{fr.budget.perMonth}</span>
            {/if}
            {#if row.is_provision}<span>{fr.budget.provision}</span>{/if}
            {#if row.note}<span class="break-all">{row.note}</span>{/if}
          </p>
          {#if row.replaces_line_id !== null}
            <p class="text-xs font-semibold text-accent">{fr.import.replaces}</p>
          {/if}
          {#if row.duplicates_line_id !== null}
            <p class="flex items-center gap-1 text-xs font-semibold text-warn">
              <Icon name="warning" class="size-4 shrink-0" />{fr.import.duplicate}
            </p>
          {/if}
          {#each row.errors as message, index (index)}
            <p class="text-sm font-semibold text-bad">{message}</p>
          {/each}
        </li>
      {/each}
    </ul>
    {#if preview.replaced_count}
      <p class="mt-3 text-sm">{fr.import.replaced(preview.replaced_count)}</p>
    {/if}
    {#if preview.duplicate_count}
      <p class="mt-3 text-sm font-semibold text-warn">
        {fr.import.duplicates(preview.duplicate_count)}
      </p>
    {/if}
    {#if preview.missing_boxes.length}
      <p class="mt-3 text-sm">
        {fr.import.missing} <strong>{preview.missing_boxes.join(', ')}</strong>
      </p>
      <label class="flex min-h-11 cursor-pointer items-center gap-3">
        <input type="checkbox" class="size-5 accent-accent" bind:checked={create} />
        {fr.import.createMissing}
      </label>
    {/if}
    {#if !preview.valid}<p class="mt-3 text-sm text-bad">{fr.import.invalid}</p>{/if}
    <div class="mt-4 flex flex-wrap justify-end gap-2">
      <button type="button" class="btn-secondary" onclick={clear}>{fr.import.cancel}</button>
      <button
        type="button"
        class="btn-secondary !border-accent text-accent"
        disabled={busy ||
          !preview.valid ||
          (preview.missing_boxes.length > 0 && !create) ||
          simulation.active}
        onclick={() => void confirm()}
      >
        {fr.import.confirm}
      </button>
    </div>
  {/if}
</section>
