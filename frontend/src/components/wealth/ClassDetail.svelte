<script lang="ts">
  import { isHalved } from '../../lib/scope.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { session } from '../../lib/session.svelte';
  import type { HoldingLine, Investment, Loan, Portfolio, WealthClass } from '../../lib/types';
  import { quotaHint, takesImport, WEALTH_TONES } from '../../lib/wealth';
  import Amount from '../Amount.svelte';
  import InvestmentRow from '../invest/InvestmentRow.svelte';

  let {
    portfolio,
    selected,
    onadd,
    ondetails,
    online,
    onimport,
    onloan,
  }: {
    portfolio: Portfolio;
    selected: WealthClass;
    onadd: () => void;
    ondetails: (investment: Investment) => void;
    online: (investment: Investment, line: HoldingLine | null) => void;
    onimport: (investment: Investment) => void;
    onloan: (loan: Loan | null) => void;
  } = $props();

  const investments = $derived(
    portfolio.investments.filter((item) => item.wealth_class === selected),
  );
  const loan = $derived(selected === 'loan');
  const empty = $derived(loan ? !portfolio.loans.length : !investments.length);
  const ownerName = (id: number | null) =>
    portfolio.members.find((member) => member.id === id)?.name ?? fr.budget.common;
</script>

<section
  class={['mt-4 rounded-lg bg-card px-4 py-4 sm:px-6', WEALTH_TONES[selected]]}
  aria-labelledby="class-detail-title"
  data-testid="class-detail"
>
  <h2 id="class-detail-title" class="card-title !text-lg !font-bold">
    {fr.wealth.classes[selected]}
  </h2>
  {#if empty}
    <p class="mt-2 text-muted">{fr.wealth.emptyClass}</p>
  {/if}
  <ul class="mt-2 divide-y divide-line border-t border-line">
    {#if loan}
      {#each portfolio.loans as item (item.id)}
        {const quota = $derived(quotaHint(item, portfolio.members))}
        <li data-testid="loan">
          <button
            type="button"
            class="flex min-h-11 w-full cursor-pointer items-center justify-between gap-3 rounded-md px-1 py-2 text-left enabled:hover:bg-soft disabled:cursor-default"
            disabled={isHalved(item.owner_id)}
            aria-label={fr.wealth.editLoan(item.name)}
            aria-describedby="loan-{item.id}"
            onclick={() => {
              onloan(item);
            }}
          >
            <span class="min-w-0" id="loan-{item.id}">
              <span class="block break-words">{item.name}</span>
              <span class="block text-xs text-muted">
                {ownerName(item.owner_id)}
                {#if quota}· <span data-testid="quota-hint">{fr.invest.quotaHint(quota)}</span>{/if}
                {#if isHalved(item.owner_id)}· {fr.wealth.halfShown}{/if}
                {#if item.monthly_payment_cents !== null}
                  · {fr.wealth.paymentOf}
                  <Amount cents={item.monthly_payment_cents} />{fr.budget.perMonth}
                {/if}
              </span>
              {#if item.note}
                <span class="block text-xs break-words text-muted">{item.note}</span>
              {/if}
            </span>
            <span class="shrink-0 font-bold whitespace-nowrap">
              {#if item.remaining_cents}−{/if}<Amount cents={item.remaining_cents} />
            </span>
            {#if !isHalved(item.owner_id)}
              <span class="shrink-0 text-sm text-accent underline" aria-hidden="true">
                {fr.wealth.edit}
              </span>
            {/if}
          </button>
        </li>
      {/each}
    {:else}
      {#each investments as investment (investment.id)}
        <InvestmentRow
          {investment}
          members={portfolio.members}
          ondetails={() => {
            ondetails(investment);
          }}
          online={(line: HoldingLine | null) => {
            online(investment, line);
          }}
          onimport={() => {
            onimport(investment);
          }}
        />
      {/each}
    {/if}
  </ul>
  <div class="mt-3 flex flex-wrap items-center gap-3">
    {#if loan}
      <button
        type="button"
        class="btn-primary"
        onclick={() => {
          onloan(null);
        }}
      >
        {fr.wealth.addLoan}
      </button>
    {:else}
      <button type="button" class="btn-primary" onclick={onadd}>{fr.invest.add}</button>
      {#if session.demo && investments.some((item) => takesImport(item.type))}
        <p class="text-sm text-muted">{fr.wealth.importDemo}</p>
      {/if}
    {/if}
  </div>
</section>
