<script lang="ts">
  import { loadPortfolio, store } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { followLink, PATHS } from '../../lib/router.svelte';
  import Amount from '../Amount.svelte';
  import Evolution from '../invest/Evolution.svelte';

  const portfolio = $derived(store.portfolio);
  // The four default investments exist from the start, at zero.
  const empty = $derived(
    portfolio !== null &&
      portfolio.total_value_cents === 0 &&
      portfolio.total_monthly_contribution_cents === 0,
  );
</script>

<h2 class="card-title">{fr.home.investments}</h2>
{#if !portfolio}
  {#if store.portfolioFailed}
    <div role="alert">
      <p class="mt-2">{fr.invest.loadFailed}</p>
      <button type="button" class="btn-secondary mt-3" onclick={() => void loadPortfolio()}>
        {fr.save.retry}
      </button>
    </div>
  {:else}
    <p class="mt-2 text-muted" role="status">{fr.login.loading}</p>
  {/if}
{:else}
  {#if empty}
    <p class="mt-2 text-muted">{fr.home.investmentsEmpty}</p>
  {:else}
    <p class="figure mt-2 text-2xl" data-testid="home-invest-total">
      <Amount cents={portfolio.total_value_cents} />
    </p>
    <p class="mt-1 text-sm text-muted" data-testid="home-invest-monthly">
      {fr.invest.monthly} :
      <span class="whitespace-nowrap text-text">
        <Amount cents={portfolio.total_monthly_contribution_cents} />{fr.budget.perMonth}
      </span>
    </p>
    <div class="mt-3">
      <Evolution evolution={portfolio.evolution} compact />
    </div>
  {/if}
  <a
    class="btn-secondary mt-3"
    href={PATHS.invest}
    onclick={(event) => {
      followLink(event, 'invest');
    }}
  >
    {empty ? fr.home.investmentsStart : fr.home.investmentsLink}
  </a>
{/if}
