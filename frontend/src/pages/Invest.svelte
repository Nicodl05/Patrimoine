<script lang="ts">
  import { onMount } from 'svelte';
  import Amount from '../components/Amount.svelte';
  import BottomSheet from '../components/BottomSheet.svelte';
  import SaveStatus from '../components/budget/SaveStatus.svelte';
  import UndoToast from '../components/budget/UndoToast.svelte';
  import Donut from '../components/charts/Donut.svelte';
  import IconTile from '../components/IconTile.svelte';
  import Evolution from '../components/invest/Evolution.svelte';
  import InvestmentRow from '../components/invest/InvestmentRow.svelte';
  import InvestmentSheet from '../components/invest/InvestmentSheet.svelte';
  import NewInvestment from '../components/invest/NewInvestment.svelte';
  import PageHeader from '../components/PageHeader.svelte';
  import { loadPortfolio, retry, store } from '../lib/budget.svelte';
  import { fr } from '../lib/i18n/fr';
  import { classTone, ownerTone, typeTone, zoneTone } from '../lib/invest';
  import type { Pie, Portfolio, Slice } from '../lib/types';
  import { view } from '../lib/ui.svelte';

  const portfolio = $derived(store.portfolio);
  let adding = $state(false);
  let detailsOf = $state<number | null>(null);
  const detailed = $derived(portfolio?.investments.find((item) => item.id === detailsOf));
  /** Lit slices of each donut, by its key. */
  let lit = $state<Record<string, number[]>>({});

  interface Part {
    name: string;
    cents: number;
    share: number;
    tone: string;
  }

  /** The server's breakdown in the shape the donut draws. */
  function ring(parts: Part[], total: number) {
    const data: Pie = {
      scope: 'household',
      member_id: null,
      total_cents: total,
      slices: parts.map((part, index) => ({
        box_id: index,
        box_ids: [index],
        name: part.name,
        icon: null,
        color: null,
        amount_cents: part.cents,
        share_bp: part.share,
      })),
    };
    return { data, toneOf: (slice: Slice) => parts[slice.box_id ?? 0]?.tone ?? 'c-muted' };
  }

  function rings(all: Portfolio) {
    const byType = all.by_type.map((item) => ({
      name: fr.invest.types[item.type],
      cents: item.value_cents,
      share: item.share_bp,
      tone: typeTone(item.type),
    }));
    const byOwner = all.by_owner.map((item) => {
      const index = all.members.findIndex((member) => member.id === item.owner_id);
      return {
        name: all.members[index]?.name ?? fr.budget.common,
        cents: item.value_cents,
        share: item.share_bp,
        tone: ownerTone(index < 0 ? null : index),
      };
    });
    const byZone = all.by_zone.map((item) => ({
      name: fr.invest.zones[item.zone],
      cents: item.value_cents,
      share: item.share_bp,
      tone: zoneTone[item.zone],
    }));
    const byClass = all.by_asset_class.map((item) => ({
      name: fr.invest.classes[item.asset_class],
      cents: item.value_cents,
      share: item.share_bp,
      tone: classTone[item.asset_class],
    }));
    return [
      { key: 'type', title: fr.invest.byType, ...ring(byType, all.total_value_cents) },
      { key: 'owner', title: fr.invest.byOwner, ...ring(byOwner, all.total_value_cents) },
      { key: 'zone', title: fr.invest.byZone, ...ring(byZone, all.total_value_cents) },
      { key: 'class', title: fr.invest.byClass, ...ring(byClass, all.total_value_cents) },
    ];
  }

  function toggle(key: string, ids: number[]) {
    lit[key] = lit[key]?.[0] === ids[0] ? [] : ids;
  }

  onMount(() => {
    if (store.status === 'failed') retry();
    else void loadPortfolio();
    return () => (view.undo = null);
  });
</script>

<svelte:window
  onbeforeunload={(event: BeforeUnloadEvent) => {
    if (store.status === 'saving' || store.status === 'failed') event.preventDefault();
  }}
/>

<PageHeader title={fr.nav.invest} intro={fr.invest.intro}>
  {#snippet status()}<SaveStatus />{/snippet}
</PageHeader>

{#if !portfolio}
  {#if store.portfolioFailed}
    <div class="card" role="alert">
      <p>{fr.invest.loadFailed}</p>
      <button type="button" class="btn-secondary mt-3" onclick={() => void loadPortfolio()}>
        {fr.save.retry}
      </button>
    </div>
  {:else}
    <p class="text-muted" role="status">{fr.login.loading}</p>
  {/if}
{:else if portfolio.investments.length === 0}
  <section class="card flex flex-col items-center gap-3 !py-16 text-center">
    <span class="text-muted"><IconTile icon="invest" /></span>
    <h2 class="card-title">{fr.invest.emptyTitle}</h2>
    <p class="max-w-prose text-muted">{fr.invest.emptyBody}</p>
    <button type="button" class="btn-primary mt-2" onclick={() => (adding = true)}>
      {fr.invest.add}
    </button>
  </section>
{:else}
  <div class="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,8fr)_minmax(0,17fr)]">
    <section class="card flex min-w-0 flex-col" data-testid="invest-summary">
      <h2 class="font-sans text-sm font-normal text-muted">{fr.invest.total}</h2>
      <p
        class="figure mt-1 text-[2rem] sm:text-[3.5rem] lg:max-xl:text-[2.5rem]"
        data-testid="invest-total"
      >
        <Amount cents={portfolio.total_value_cents} />
      </p>
      <p class="mt-1 text-sm text-muted" data-testid="invest-monthly">
        {fr.invest.monthly} :
        <span class="whitespace-nowrap text-text">
          <Amount cents={portfolio.total_monthly_contribution_cents} />{fr.budget.perMonth}
        </span>
      </p>
      <h3 class="mt-auto pt-6 pb-1 text-sm font-semibold">{fr.invest.perMember}</h3>
      <dl>
        {#each portfolio.member_totals as totals (totals.member_id)}
          {const name = $derived(
            portfolio.members.find((member) => member.id === totals.member_id)?.name ?? '',
          )}
          <div
            class="flex flex-wrap items-baseline justify-between gap-x-3 border-t border-line py-2"
            data-testid="invest-member"
          >
            <dt class="min-w-0 break-words text-muted">{name}</dt>
            <dd class="ml-auto text-right">
              <span class="figure block text-xl"><Amount cents={totals.value_cents} /></span>
              <span class="text-sm whitespace-nowrap text-muted">
                +<Amount cents={totals.monthly_contribution_cents} />{fr.budget.perMonth}
              </span>
            </dd>
          </div>
        {/each}
      </dl>
      <p class="text-xs text-muted">{fr.invest.halfCommon}</p>
    </section>
    <section class="card flex min-w-0 flex-col">
      <h2 class="card-title">{fr.invest.evolution}</h2>
      <Evolution evolution={portfolio.evolution} />
    </section>
  </div>

  <div class="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
    {#each rings(portfolio) as chart (chart.key)}
      <section class="card min-w-0" data-testid="invest-by-{chart.key}">
        <h2 class="card-title mb-4">{chart.title}</h2>
        <Donut
          data={chart.data}
          toneOf={chart.toneOf}
          label={fr.invest.totalShort}
          totalId="donut-{chart.key}-total"
          emptyTitle={fr.invest.emptyChartTitle}
          emptyBody={fr.invest.emptyChart}
          selected={lit[chart.key] ?? []}
          onpick={(ids: number[]) => {
            toggle(chart.key, ids);
          }}
        />
      </section>
    {/each}
  </div>

  <section class="card mt-4 min-w-0 !px-4 sm:!px-5">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h2 class="card-title">{fr.invest.list}</h2>
      <button type="button" class="btn-primary" onclick={() => (adding = true)}>
        {fr.invest.add}
      </button>
    </div>
    <ul class="mt-2 divide-y divide-line">
      {#each portfolio.investments as investment (investment.id)}
        <InvestmentRow
          {investment}
          members={portfolio.members}
          ondetails={() => (detailsOf = investment.id)}
        />
      {/each}
    </ul>
  </section>
{/if}

<UndoToast />

<BottomSheet bind:open={adding} title={fr.invest.newTitle}>
  {#if adding && portfolio}
    <NewInvestment members={portfolio.members} onclose={() => (adding = false)} />
  {/if}
</BottomSheet>

<BottomSheet
  bind:open={() => detailed !== undefined, (open) => !open && (detailsOf = null)}
  title={detailed?.name ?? ''}
>
  {#if detailed && portfolio}
    {#key detailed.id}
      <InvestmentSheet
        investment={detailed}
        members={portfolio.members}
        onclose={() => (detailsOf = null)}
      />
    {/key}
  {/if}
</BottomSheet>
