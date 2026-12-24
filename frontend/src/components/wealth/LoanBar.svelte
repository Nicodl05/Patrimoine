<script lang="ts">
  import { formatPercent } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { Wealth } from '../../lib/types';
  import Amount from '../Amount.svelte';

  let { wealth, selected, onpick }: { wealth: Wealth; selected: boolean; onpick: () => void } =
    $props();

  // Geometry only: the share comes from the server, the bar is full above 100 %.
  const filled = $derived(
    wealth.debt_share_bp === null ? 100 : Math.min(100, wealth.debt_share_bp / 100),
  );
</script>

<button
  type="button"
  class="wc-loan mt-4 block w-full cursor-pointer rounded-md py-1 text-left"
  aria-pressed={selected}
  data-testid="loan-bar"
  onclick={onpick}
>
  <span class="flex flex-wrap items-baseline justify-between gap-x-3 text-sm">
    <span class={[selected && 'font-semibold underline underline-offset-4']}>
      {fr.wealth.loanLeft}
    </span>
    <span class="ml-auto font-bold whitespace-nowrap">
      {#if wealth.debt_cents}−{/if}<Amount cents={wealth.debt_cents} />
    </span>
  </span>
  <svg class="mt-1.5 block h-3.5 w-full" aria-hidden="true">
    <rect width="100%" height="100%" rx="3" class="fill-soft" />
    <rect width="{filled}%" height="100%" rx="3" class="fill-(--c)" />
  </svg>
  <span class="mt-1 block text-xs text-muted">
    {wealth.debt_share_bp === null
      ? fr.wealth.noShare
      : fr.wealth.ofAssets(formatPercent(wealth.debt_share_bp))}
  </span>
</button>
