<script lang="ts">
  import { onMount } from 'svelte';
  import { MediaQuery } from 'svelte/reactivity';
  import Amount from '../components/Amount.svelte';
  import Donut from '../components/charts/Donut.svelte';
  import Alerts from '../components/home/Alerts.svelte';
  import FlowChart from '../components/home/FlowChart.svelte';
  import Investments from '../components/home/Investments.svelte';
  import PerBox from '../components/home/PerBox.svelte';
  import Icon from '../components/Icon.svelte';
  import PageHeader from '../components/PageHeader.svelte';
  import ScopeSelector from '../components/ScopeSelector.svelte';
  import { isBlank } from '../lib/boxes';
  import { loadBudget, loadPortfolio, retry, store } from '../lib/budget.svelte';
  import { fr } from '../lib/i18n/fr';
  import { LEVEL_ICON, LEVEL_TEXT } from '../lib/remainder';
  import { followLink, navigate, PATHS } from '../lib/router.svelte';
  import { scope } from '../lib/scope.svelte';
  import { session } from '../lib/session.svelte';
  import { view } from '../lib/ui.svelte';

  const budget = $derived(store.budget);
  const blank = $derived(budget !== null && isBlank(budget));
  const household = $derived(budget?.household);
  const short = $derived(household?.remainder_level === 'negative');
  const people = $derived(
    budget?.member_totals.map((totals) => ({
      ...totals,
      name: budget.members.find((member) => member.id === totals.member_id)?.name ?? '',
    })) ?? [],
  );
  const phone = new MediaQuery('max-width: 39.99rem');
  const flows = $derived(
    household
      ? [
          { label: fr.summary.income, cents: household.income_cents },
          { label: fr.summary.taxes, cents: household.taxes_cents },
          { label: fr.home.spending, cents: household.spending_cents },
          { label: fr.summary.savings, cents: household.savings_cents },
        ]
      : [],
  );

  // A slice opens its box on the Budget screen.
  function pick(boxIds: number[]) {
    view.highlighted = boxIds;
    navigate('budget');
  }

  onMount(() => {
    if (store.status === 'failed') retry();
    else void loadBudget();
    void loadPortfolio();
  });
</script>

<PageHeader title={fr.nav.home} />

<ScopeSelector
  onchange={() => {
    void loadBudget();
    void loadPortfolio();
  }}
/>

{#if !budget}
  {#if store.loadFailed}
    <div class="card" role="alert">
      <p>{fr.save.loadFailed}</p>
      <button type="button" class="btn-secondary mt-3" onclick={() => void loadBudget()}>
        {fr.save.retry}
      </button>
    </div>
  {:else}
    <p class="text-muted" role="status">{fr.login.loading}</p>
  {/if}
{:else if household}
  <div class="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,8fr)_minmax(0,17fr)]">
    <section class="card flex min-w-0 flex-col" data-testid="tile-rest">
      <h2 class="font-sans text-sm font-normal text-muted">{fr.home.rest}</h2>
      {#if short}
        <p class="figure mt-1 !whitespace-normal text-[2rem] text-bad sm:text-[2.75rem]">
          {fr.home.missing}
          <span class="whitespace-nowrap">
            <Amount cents={Math.abs(household.remainder_cents)} />
          </span>
        </p>
      {:else}
        <p
          class={[
            'figure mt-1 text-[2rem] sm:text-[3.5rem]',
            !blank && LEVEL_TEXT[household.remainder_level],
          ]}
        >
          <Amount cents={blank ? null : household.remainder_cents} />
        </p>
      {/if}
      {#if !blank}
        {const level = $derived(household.remainder_level)}
        <p
          class={['mt-1 flex items-center gap-2 text-sm font-semibold', LEVEL_TEXT[level]]}
          data-testid="home-level"
          data-level={level}
        >
          <Icon name={LEVEL_ICON[level]} class="size-4 shrink-0" />{fr.summary.level[level]}
        </p>
        <p class="text-xs text-muted">{fr.summary.assumption}</p>
      {/if}
      <dl class="mt-4 flex flex-wrap gap-x-8 gap-y-2">
        {#each scope.member === null ? people : [] as person (person.member_id)}
          <div class="min-w-0">
            <dt class="text-sm break-words text-muted">{person.name}</dt>
            <dd class={['figure text-xl', !blank && LEVEL_TEXT[person.remainder_level]]}>
              <Amount cents={blank ? null : person.remainder_cents} />
            </dd>
            {#if !blank}
              <dd class={['text-xs', LEVEL_TEXT[person.remainder_level]]}>
                {fr.summary.level[person.remainder_level]}
              </dd>
            {/if}
          </div>
        {/each}
      </dl>
      <dl class="mt-auto pt-6">
        {#each flows as flow (flow.label)}
          <div class="flex justify-between gap-3 border-t border-line py-2">
            <dt class="text-sm text-muted">{flow.label}</dt>
            <dd class="whitespace-nowrap"><Amount cents={blank ? null : flow.cents} /></dd>
          </div>
        {/each}
      </dl>
    </section>

    <section class="card min-w-0" data-testid="flow">
      {#if blank}
        <div class="flex h-full flex-col items-start justify-center" data-testid="flow-empty">
          <h2 class="card-title">{fr.home.blankTitle}</h2>
          <p class="mt-2 max-w-prose text-muted">{fr.home.blankBody}</p>
          <div class="mt-4 flex flex-wrap gap-2">
            <a
              class="btn-secondary !border-accent text-accent"
              href={PATHS.budget}
              onclick={(event) => {
                followLink(event, 'budget');
              }}
            >
              {fr.home.start}
            </a>
            {#if !session.demo}
              <a
                class="btn-secondary"
                href={PATHS.settings}
                onclick={(event) => {
                  followLink(event, 'settings');
                }}
              >
                {fr.home.importBudget}
              </a>
            {/if}
          </div>
        </div>
      {:else}
        <h2 class="card-title">{phone.current ? fr.home.flowPhone : fr.home.flow}</h2>
        <p class="mt-1 text-sm text-muted">{fr.home.planned}</p>
        <div class="mt-3">
          {#if phone.current}
            {#if budget.pies[0]}<Donut data={budget.pies[0]} onpick={pick} />{/if}
            <p class="mt-3 flex justify-between gap-3 border-t border-line pt-3 text-sm">
              <span class="text-muted">{fr.home.income}</span>
              <Amount cents={household.income_cents} />
            </p>
          {:else}
            <FlowChart {budget} />
          {/if}
          {#if short}
            <p class="mt-3 flex items-center gap-2 font-semibold text-bad">
              <Icon name="alert" class="size-5 shrink-0" />
              <span>
                {fr.home.missing}
                <Amount cents={Math.abs(household.remainder_cents)} />
              </span>
            </p>
          {/if}
        </div>
      {/if}
    </section>
  </div>

  <div class="mt-4 grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,17fr)_minmax(0,8fr)]">
    <section class="card min-w-0">
      <h2 class="card-title">{fr.home.perBox}</h2>
      <PerBox {budget} />
    </section>
    <div class="flex min-w-0 flex-col gap-4">
      <section class="card min-w-0" data-testid="home-invest">
        <Investments />
      </section>
      <section class="card min-w-0" data-testid="alerts">
        <h2 class="card-title">{fr.home.alerts}</h2>
        <Alerts {budget} {blank} />
      </section>
    </div>
  </div>
{/if}
