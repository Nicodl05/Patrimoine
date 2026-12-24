<script lang="ts">
  import { inScope } from '../../lib/scope.svelte';
  import { canReorder, orderedLines, pendingLines } from '../../lib/budget.svelte';
  import { colorClass, iconOf, natureOf } from '../../lib/boxes';
  import { formatPercent, formatShare } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { Box, Budget, Line } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import AddLine from '../budget/AddLine.svelte';
  import LineRow from '../budget/LineRow.svelte';
  import Icon from '../Icon.svelte';
  import IconTile from '../IconTile.svelte';
  import BoxChart from './BoxChart.svelte';

  let { box, budget, onmenu }: { box: Box; budget: Budget; onmenu: () => void } = $props();

  const pending = $derived(pendingLines(box.id));
  const lines = $derived(orderedLines(box));
  const ids = $derived(lines.map((line) => line.id));
  const enabled = $derived(canReorder(box));
  const nature = $derived(natureOf(box.special_kind));
  const nameOf = (id: number) => budget.members.find((member) => member.id === id)?.name ?? '';
</script>

<section
  id="detail-box-{box.id}"
  aria-labelledby="detail-title-{box.id}"
  class={['card min-w-0 scroll-mt-20 !px-4 sm:!px-5 lg:scroll-mt-4', colorClass(box.color)]}
>
  <header class="flex items-center gap-3">
    <span class="text-(--c)"><IconTile icon={iconOf(box.icon)} /></span>
    <div class="flex min-w-0 flex-1 flex-wrap items-center gap-x-3">
      <h2 id="detail-title-{box.id}" class="card-title min-w-0 flex-1 basis-32 break-words">
        {box.name}
      </h2>
      <p class={['figure ml-auto text-xl', box.monthly_cents === 0 && 'text-muted']}>
        <span data-testid="box-total"><Amount cents={box.monthly_cents} /></span>
      </p>
    </div>
    <button
      type="button"
      class="btn-icon -mr-2"
      aria-label={fr.budget.menu(box.name)}
      onclick={onmenu}
    >
      <Icon name="more" class="size-5" />
    </button>
  </header>

  <dl class="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-sm">
    {#if box.share_bp !== null}
      <div>
        <dt class="sr-only">{fr.budget.ofSpending}</dt>
        <dd class="text-muted">{fr.detail.share(formatPercent(box.share_bp))}</dd>
      </div>
    {/if}
    {#each box.member_totals.filter((item) => inScope(item.member_id)) as total (total.member_id)}
      <div class="flex min-w-0 gap-1.5" data-testid="member-total">
        <dt class="break-all text-muted">{fr.detail.memberShare(nameOf(total.member_id))}</dt>
        <dd class="whitespace-nowrap"><Amount cents={total.amount_cents} /></dd>
      </div>
    {/each}
  </dl>

  <div class="mt-3 grid gap-x-8 gap-y-4 xl:grid-cols-[minmax(0,1fr)_18rem]">
    <div class="min-w-0">
      {#if box.lines.length || pending.length}
        <ul class="divide-y divide-line">
          {#each lines as line, index (line.id)}
            <LineRow
              {line}
              {nature}
              nextId={ids[index + 1]}
              members={budget.members}
              order={{ index, ids, enabled }}
            >
              {#snippet extra()}{@render detail(line)}{/snippet}
            </LineRow>
          {/each}
          {#each pending as line, index (index)}
            <li class="flex min-h-11 items-center justify-between gap-2 text-muted">
              <span class="min-w-0 break-words">
                {line.name} <span class="text-xs">({fr.budget.pending})</span>
              </span>
              {#if line.amount_cents !== undefined}
                <span class="whitespace-nowrap">
                  <Amount cents={line.amount_cents} />{fr.budget.per[line.frequency]}
                </span>
              {/if}
            </li>
          {/each}
        </ul>
      {:else}
        <p class="py-1 text-sm text-muted">{fr.budget.emptyBox}</p>
      {/if}
      <AddLine {box} members={budget.members} />
    </div>
    <BoxChart {box} />
  </div>
</section>

{#snippet detail(line: Line)}
  <div class="pb-3 text-[0.8125rem] text-muted" data-testid="line-detail">
    <dl class="flex flex-wrap gap-x-4 gap-y-1">
      <div class="flex gap-1">
        <dt>{fr.detail.monthly}</dt>
        <dd class="whitespace-nowrap text-text"><Amount cents={line.monthly_cents} /></dd>
      </div>
      <div class="flex gap-1">
        <dt>{fr.line.split}</dt>
        <dd class="text-text">
          {line.owner_id === null ? fr.line.splits[line.split_mode] : fr.detail.personal}
          {#if line.owner_id === null && line.split_mode === 'percent' && line.percent_shares}
            ({budget.members
              .map((member) =>
                formatShare(
                  line.percent_shares?.find((item) => item.member_id === member.id)?.share_bp ?? 0,
                ),
              )
              .join(' / ')})
          {/if}
        </dd>
      </div>
      {#each line.shares as share (share.member_id)}
        <div class="flex min-w-0 gap-1">
          <dt class="break-all">{nameOf(share.member_id)}</dt>
          <dd class="whitespace-nowrap text-text"><Amount cents={share.amount_cents} /></dd>
        </div>
      {/each}
    </dl>
    {#if line.is_provision}
      <p class="mt-1">
        <span class="rounded-[4px] bg-soft px-1.5 py-0.5">{fr.budget.provision}</span>
      </p>
    {/if}
    {#if line.note}
      <p class="mt-1 break-words whitespace-pre-line">{fr.line.note} : {line.note}</p>
    {/if}
  </div>
{/snippet}
