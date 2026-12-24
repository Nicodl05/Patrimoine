<script lang="ts">
  import { fr } from '../../lib/i18n/fr';
  import type { Wealth } from '../../lib/types';
  import Amount from '../Amount.svelte';

  /** Property, what is still owed on it, and the part owned: all computed by the server. */
  let {
    estate,
    hasLoan,
    onadd,
    onloan,
  }: {
    estate: Wealth['real_estate'];
    hasLoan: boolean;
    onadd: () => void;
    onloan: () => void;
  } = $props();

  const figures = $derived([
    { key: 'value', label: fr.wealth.propertyValue, cents: estate.value_cents },
    { key: 'debt', label: fr.wealth.loanLeftShort, cents: estate.debt_cents },
    { key: 'equity', label: fr.wealth.equity, cents: estate.equity_cents },
  ]);
  const none = $derived(!estate.value_cents && !estate.debt_cents);
</script>

<section
  class="mt-4 rounded-lg bg-card px-4 py-4 sm:px-6"
  aria-labelledby="real-estate-title"
  data-testid="real-estate"
>
  <h2 id="real-estate-title" class="card-title !text-lg !font-bold">
    {fr.wealth.estateTitle}
  </h2>
  {#if none}
    <p class="mt-2 text-muted">{fr.wealth.noProperty}</p>
  {/if}
  <dl class="mt-2 grid gap-x-6 border-t border-line sm:grid-cols-3">
    {#each figures as figure (figure.key)}
      <div class="flex items-baseline justify-between gap-3 py-2 sm:block">
        <dt class="text-sm text-muted">{figure.label}</dt>
        <dd
          class={['figure text-xl', figure.cents < 0 && 'text-bad']}
          data-testid="estate-{figure.key}"
        >
          <Amount cents={figure.cents} />
        </dd>
      </div>
    {/each}
  </dl>
  {#if estate.purchase_price_cents !== null}
    <p class="text-sm text-muted">
      {fr.wealth.boughtFor}
      <Amount cents={estate.purchase_price_cents} />
    </p>
  {/if}
  <div class="mt-3 flex flex-wrap items-center gap-2">
    <button type="button" class="btn-secondary !border-accent text-accent" onclick={onadd}>
      {fr.wealth.addProperty}
    </button>
    {#if !hasLoan}
      <button type="button" class="btn-secondary" onclick={onloan}>{fr.wealth.addLoan}</button>
    {/if}
  </div>
</section>
