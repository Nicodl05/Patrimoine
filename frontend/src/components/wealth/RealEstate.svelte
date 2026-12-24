<script lang="ts">
  import { formatShare } from '../../lib/format';
  import { isHalved, scope } from '../../lib/scope.svelte';
  import { fr } from '../../lib/i18n/fr';
  import type { Investment, Loan, Wealth } from '../../lib/types';
  import Amount from '../Amount.svelte';

  /** Property, what is still owed on it, and the part owned: all computed by the server. */
  let {
    estate,
    properties,
    loans,
    onadd,
    onloan,
    onedit,
    oneditloan,
  }: {
    estate: Wealth['real_estate'];
    properties: Investment[];
    loans: Loan[];
    onadd: () => void;
    onloan: () => void;
    onedit: (property: Investment) => void;
    oneditloan: (loan: Loan) => void;
  } = $props();

  const owner = $derived(scope.members.find((member) => member.id === scope.member)?.name);
  // The member's percentage of each property; a common one with no quota is half each.
  const percent = (item: Investment) => {
    const common = item.ownership?.find((share) => share.member_id === scope.member)?.share_bp;
    const own = item.owner_id === scope.member ? 10_000 : 0;
    return `${formatShare(item.owner_id === null ? (common ?? 5_000) : own)}\u00a0%`;
  };
  const percents = $derived(
    properties.length === 1
      ? properties.map(percent).join('')
      : properties.map((item) => `${item.name} ${percent(item)}`).join(', '),
  );
  const figures = $derived([
    { key: 'value', label: fr.wealth.propertyValue, cents: estate.value_cents },
    { key: 'debt', label: fr.wealth.loanLeftShort, cents: estate.debt_cents },
    {
      key: 'equity',
      // In a member's view the server's figure is that member's part.
      label: owner ? fr.wealth.ownedBy(owner) : fr.wealth.equity,
      cents: estate.equity_cents,
      note: owner ? percents : '',
    },
  ]);
  // Common items are changed in the household view only.
  const editable = $derived([
    ...properties
      .filter((item) => !isHalved(item.owner_id))
      .map((item) => ({
        key: `property-${item.id}`,
        name: item.name,
        label: fr.wealth.editProperty(item.name),
        action: fr.wealth.sheetShort,
        edit: () => {
          onedit(item);
        },
      })),
    // With a property, its sheet holds the loan.
    ...(properties.length ? [] : loans)
      .filter((item) => !isHalved(item.owner_id))
      .map((item) => ({
        key: `loan-${item.id}`,
        name: item.name,
        label: fr.wealth.editEstateLoan(item.name),
        action: fr.wealth.edit,
        edit: () => {
          oneditloan(item);
        },
      })),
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
        <dt class="text-sm text-muted">
          {figure.label}
          {#if figure.note}
            <span class="break-words" data-testid="estate-percent">({figure.note})</span>
          {/if}
        </dt>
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
  {#if editable.length}
    <ul class="mt-2 divide-y divide-line border-t border-line">
      {#each editable as item (item.key)}
        <li class="flex items-center justify-between gap-3 py-1">
          <span class="min-w-0 break-words">{item.name}</span>
          <button
            type="button"
            class="btn-secondary text-sm"
            aria-label={item.label}
            onclick={item.edit}
          >
            {item.action}
          </button>
        </li>
      {/each}
    </ul>
  {/if}
  <div class="mt-3 flex flex-wrap items-center gap-2">
    <button type="button" class="btn-secondary !border-accent text-accent" onclick={onadd}>
      {fr.wealth.addProperty}
    </button>
    {#if !loans.length}
      <button type="button" class="btn-secondary" onclick={onloan}>{fr.wealth.addLoan}</button>
    {/if}
  </div>
</section>
