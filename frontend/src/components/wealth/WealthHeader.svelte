<script lang="ts">
  import { formatLongMonth } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { session } from '../../lib/session.svelte';
  import type { Wealth } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import SaveStatus from '../budget/SaveStatus.svelte';
  import HeaderActions from '../HeaderActions.svelte';

  let { wealth }: { wealth: Wealth | null } = $props();

  const change = $derived(wealth?.change_cents ?? null);
</script>

<header class="mb-4 flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
  <div class="min-w-0">
    <h1 tabindex="-1" class="sr-only">{fr.nav.invest}</h1>
    <p class="text-sm text-muted">
      {session.demo ? `${fr.wealth.net} · ${fr.wealth.fictitious}` : fr.wealth.net}
    </p>
    {#if wealth}
      <p
        class={[
          'text-[2rem] leading-tight font-bold whitespace-nowrap sm:text-[3.5rem]',
          wealth.net_cents < 0 && 'text-bad',
        ]}
        data-testid="invest-total"
      >
        <Amount cents={wealth.net_cents} />
      </p>
      <p class="text-muted" data-testid="wealth-change">
        {#if change === null}
          {fr.wealth.noChange}
          {#if wealth.comparable_from}
            · {fr.wealth.historyFrom(formatLongMonth(wealth.comparable_from))}
          {/if}
        {:else}
          <span class={['font-bold', change > 0 && 'text-ok', change < 0 && 'text-bad']}>
            <Amount cents={change} signed />
          </span>
          {fr.wealth.thisMonth}
          {#if wealth.new_count}
            <span class="text-sm">· {fr.wealth.newLeftOut(wealth.new_count)}</span>
          {/if}
        {/if}
      </p>
      {#if wealth.net_cents < 0}
        <p class="text-sm text-bad">{fr.wealth.debtAboveAssets}</p>
      {/if}
    {/if}
  </div>
  <HeaderActions labelled />
  <div class="w-full"><SaveStatus /></div>
</header>
