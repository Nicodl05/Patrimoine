<script lang="ts">
  import { onMount } from 'svelte';
  import Amount from '../components/Amount.svelte';
  import type BrokerImport from '../components/wealth/BrokerImport.svelte';
  import type AddInvestment from '../components/invest/AddInvestment.svelte';
  import type Deposit from '../components/invest/Deposit.svelte';
  import type PropertySheet from '../components/invest/PropertySheet.svelte';
  import type LoanSheet from '../components/wealth/LoanSheet.svelte';
  import Placements from '../components/invest/Placements.svelte';
  import BottomSheet from '../components/BottomSheet.svelte';
  import UndoToast from '../components/budget/UndoToast.svelte';
  import Donut from '../components/charts/Donut.svelte';
  import Evolution from '../components/invest/Evolution.svelte';
  import InvestmentSheet from '../components/invest/InvestmentSheet.svelte';
  import ClassDetail from '../components/wealth/ClassDetail.svelte';
  import ClassList from '../components/wealth/ClassList.svelte';
  import LineForm from '../components/wealth/LineForm.svelte';
  import LoanBar from '../components/wealth/LoanBar.svelte';
  import Treemap from '../components/wealth/Treemap.svelte';
  import ScopeSelector from '../components/ScopeSelector.svelte';
  import WealthHeader from '../components/wealth/WealthHeader.svelte';
  import { loadPortfolio, retry, store } from '../lib/budget.svelte';
  import { fr } from '../lib/i18n/fr';
  import { classTone, ownerTone, zoneTone } from '../lib/invest';
  import { inScope } from '../lib/scope.svelte';
  import { readPreference, writePreference } from '../lib/storage';
  import type {
    HoldingLine,
    Investment,
    InvestmentType,
    Loan,
    Pie,
    Portfolio,
    Slice,
    WealthClass,
  } from '../lib/types';
  import { view } from '../lib/ui.svelte';
  import { isListed, wealthClassOf } from '../lib/wealth';

  const portfolio = $derived(store.portfolio);
  let adding = $state(false);
  let addPanel = $state<Promise<typeof AddInvestment> | null>(null);
  function openAdd() {
    addPanel ??= import('../components/invest/AddInvestment.svelte').then(
      (module) => module.default,
    );
    adding = true;
  }
  let depositOf = $state<number | null>(null);
  let depositPanel = $state<Promise<typeof Deposit> | null>(null);
  function openDeposit(id: number) {
    depositPanel ??= import('../components/invest/Deposit.svelte').then((module) => module.default);
    depositOf = id;
  }
  let detailsOf = $state<number | null>(null);
  const detailed = $derived(portfolio?.investments.find((item) => item.id === detailsOf));
  let sheetOf = $state<number | null>(null);
  const sheet = $derived(portfolio?.investments.find((item) => item.id === sheetOf));
  /** Loaded on first opening, to keep it out of the main bundle. */
  let propertySheet = $state<Promise<typeof PropertySheet> | null>(null);
  function openSheet(id: number) {
    propertySheet ??= import('../components/invest/PropertySheet.svelte').then(
      (module) => module.default,
    );
    sheetOf = id;
  }
  /** Line panel: the holder, and the line (null for a new one). */
  let lineOf = $state<{ investment: number; line: number | null } | null>(null);
  let importInto = $state<number | null>(null);
  let brokerImport = $state<Promise<typeof BrokerImport> | null>(null);
  function openImport(id: number) {
    brokerImport ??= import('../components/wealth/BrokerImport.svelte').then(
      (module) => module.default,
    );
    importInto = id;
  }
  /** Loan sheet; a new loan goes through the add panel. */
  let loanOf = $state<number | null>(null);
  let loanSheet = $state<Promise<typeof LoanSheet> | null>(null);
  function openLoan(id: number) {
    loanSheet ??= import('../components/wealth/LoanSheet.svelte').then((module) => module.default);
    loanOf = id;
  }
  const byId = (id: number | null | undefined) =>
    portfolio?.investments.find((item) => item.id === id);
  const lineHolder = $derived(byId(lineOf?.investment));
  const editedLine = $derived(lineHolder?.lines.find((line) => line.id === lineOf?.line) ?? null);
  const depositHolder = $derived(byId(depositOf));
  const importHolder = $derived(byId(importInto));
  const editedLoan = $derived(portfolio?.loans.find((loan) => loan.id === loanOf) ?? null);

  // One selection for the tiles, the list, the loan bar and the detail.
  const CLASS_KEY = 'foyer.wealthClass';
  let chosen = $state(readPreference(CLASS_KEY));
  const listed = $derived(portfolio?.wealth.classes.filter(isListed) ?? []);
  const selected = $derived<WealthClass>(
    (portfolio?.wealth.classes.find((item) => item.wealth_class === chosen) ?? listed[0])
      ?.wealth_class ?? 'cash',
  );
  function pick(wealthClass: WealthClass) {
    chosen = wealthClass;
    writePreference(CLASS_KEY, wealthClass);
  }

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
    return { data, toneOf: (slice: Slice) => parts[slice.box_id]?.tone ?? 'c-muted' };
  }

  function rings(all: Portfolio) {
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

<WealthHeader wealth={portfolio?.wealth ?? null} />

<ScopeSelector onchange={() => void loadPortfolio()} />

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
{:else}
  {const wealth = $derived(portfolio.wealth)}
  <p class="mb-4 text-sm text-muted">
    {#if wealth.assets_cents}
      {fr.wealth.assets} <Amount cents={wealth.assets_cents} /> · {fr.wealth.areaHint}
    {:else}
      {fr.wealth.empty}
    {/if}
  </p>
  <div
    class={[
      'grid grid-cols-1 items-start gap-4 lg:gap-6',
      wealth.assets_cents > 0 && 'lg:grid-cols-[minmax(0,1fr)_280px]',
    ]}
  >
    {#if wealth.assets_cents}
      <Treemap classes={wealth.classes} {selected} onpick={pick} />
    {/if}
    <ClassList classes={listed} {selected} onpick={pick} />
  </div>
  {#if portfolio.loans.length}
    <LoanBar
      {wealth}
      selected={selected === 'loan'}
      onpick={() => {
        pick('loan');
      }}
    />
  {/if}
  <ClassDetail
    {portfolio}
    {selected}
    ondeposit={(investment: Investment) => {
      openDeposit(investment.id);
    }}
    ondetails={(investment: Investment) => (detailsOf = investment.id)}
    online={(investment: Investment, line: HoldingLine | null) =>
      (lineOf = { investment: investment.id, line: line?.id ?? null })}
    onimport={(investment: Investment) => {
      openImport(investment.id);
    }}
    onloan={(loan: Loan) => {
      openLoan(loan.id);
    }}
  />

  <Placements
    {portfolio}
    onadd={openAdd}
    onopen={(investment: Investment) => {
      if (investment.type === 'real_estate') openSheet(investment.id);
      else detailsOf = investment.id;
    }}
    onloan={(loan: Loan) => {
      openLoan(loan.id);
    }}
  />

  <div class="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,8fr)_minmax(0,17fr)]">
    <section class="card flex min-w-0 flex-col" data-testid="invest-members">
      <h2 class="card-title">{fr.invest.perMember}</h2>
      <p class="mt-1 mb-3 text-sm text-muted" data-testid="invest-monthly">
        {fr.invest.monthly} :
        <span class="whitespace-nowrap text-text">
          <Amount cents={portfolio.total_monthly_contribution_cents} />{fr.budget.perMonth}
        </span>
      </p>
      <dl>
        {#each portfolio.member_totals.filter( (item) => inScope(item.member_id) ) as totals (totals.member_id)}
          {const worth = $derived(
            wealth.members.find((item) => item.member_id === totals.member_id),
          )}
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
              {#if worth?.debt_cents}
                <span class="block text-sm text-muted">
                  {fr.wealth.net}
                  <Amount cents={worth.net_cents} />
                </span>
              {/if}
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
{/if}

<UndoToast />

<BottomSheet bind:open={adding} title={fr.invest.newTitle}>
  {#if adding && portfolio && addPanel}
    {#await addPanel}
      <p class="text-muted" role="status">{fr.login.loading}</p>
    {:then Panel}
      <Panel
        members={portfolio.members}
        options={portfolio.repayment_line_options}
        oncreated={(id: number | null, choice: { type: InvestmentType | 'loan' }) => {
          adding = false;
          if (choice.type === 'loan') {
            pick('loan');
            return;
          }
          // Show what was added: its class, and the sheet of a property.
          pick(wealthClassOf(choice.type));
          if (id !== null && choice.type === 'real_estate') openSheet(id);
        }}
      />
    {:catch}
      <p class="text-bad" role="alert">{fr.invest.loadFailed}</p>
    {/await}
  {/if}
</BottomSheet>

<BottomSheet
  bind:open={() => depositHolder !== undefined, (open) => !open && (depositOf = null)}
  title={depositHolder ? fr.wealth.topUpOf(depositHolder.name) : ''}
>
  {#if depositHolder && depositPanel}
    {#await depositPanel}
      <p class="text-muted" role="status">{fr.login.loading}</p>
    {:then Panel}
      {#key depositHolder.id}
        <Panel investment={depositHolder} onclose={() => (depositOf = null)} />
      {/key}
    {:catch}
      <p class="text-bad" role="alert">{fr.invest.loadFailed}</p>
    {/await}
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

<BottomSheet
  bind:open={() => sheet !== undefined, (open) => !open && (sheetOf = null)}
  title={fr.wealth.sheetShort}
>
  {#if sheet && portfolio && propertySheet}
    {#await propertySheet}
      <p class="text-muted" role="status">{fr.login.loading}</p>
    {:then Sheet}
      {#key sheet.id}
        <Sheet
          investment={sheet}
          members={portfolio.members}
          onother={() => {
            detailsOf = sheetOf;
            sheetOf = null;
          }}
        />
      {/key}
    {:catch}
      <p class="text-bad" role="alert">{fr.invest.loadFailed}</p>
    {/await}
  {/if}
</BottomSheet>

<BottomSheet
  bind:open={() => lineHolder !== undefined, (open) => !open && (lineOf = null)}
  title={lineOf?.line === null ? fr.wealth.newLine : (editedLine?.name ?? '')}
>
  {#if lineOf && lineHolder && (lineOf.line === null || editedLine)}
    {#key `${lineOf.investment}:${lineOf.line}`}
      <LineForm investment={lineHolder} line={editedLine} onclose={() => (lineOf = null)} />
    {/key}
  {/if}
</BottomSheet>

<BottomSheet
  bind:open={() => importHolder !== undefined, (open) => !open && (importInto = null)}
  title={fr.broker.title}
>
  {#if importHolder && brokerImport}
    {#await brokerImport}
      <p class="text-muted" role="status">{fr.login.loading}</p>
    {:then Panel}
      {#key importHolder.id}
        <Panel investment={importHolder} />
      {/key}
    {:catch}
      <p class="text-bad" role="alert">{fr.invest.loadFailed}</p>
    {/await}
  {/if}
</BottomSheet>

<BottomSheet
  bind:open={() => editedLoan !== null, (open) => !open && (loanOf = null)}
  title={editedLoan?.name ?? ''}
>
  {#if portfolio && editedLoan && loanSheet}
    {#await loanSheet}
      <p class="text-muted" role="status">{fr.login.loading}</p>
    {:then Sheet}
      {#key editedLoan.id}
        <Sheet
          loan={editedLoan}
          members={portfolio.members}
          options={portfolio.repayment_line_options}
          onclose={() => (loanOf = null)}
        />
      {/key}
    {:catch}
      <p class="text-bad" role="alert">{fr.invest.loadFailed}</p>
    {/await}
  {/if}
</BottomSheet>
