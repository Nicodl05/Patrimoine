<script lang="ts">
  import { scaleLinear } from 'd3-scale';
  import { formatMonth } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { amountText } from '../../lib/money.svelte';
  import type { Portfolio } from '../../lib/types';
  import Amount from '../Amount.svelte';

  /** Neutral bars, the current month in the accent colour (charter §4). */
  let { evolution, compact = false }: { evolution: Portfolio['evolution']; compact?: boolean } =
    $props();

  const months = $derived(evolution.slice(-12));
  const highest = $derived(Math.max(0, ...months.map((item) => item.total_cents)));
  const scale = $derived(
    scaleLinear()
      .domain([0, Math.max(1, highest)])
      .range([0, 100]),
  );
  const slot = $derived(100 / Math.max(1, months.length));
</script>

{#if !compact}
  <p class="text-sm text-muted">{fr.invest.evolutionHint}</p>
  <p class="mt-2 text-right text-sm text-muted">
    {fr.invest.highest}
    <Amount cents={highest} />
  </p>
{/if}
<svg class={['rise mt-1 block w-full', compact ? 'h-20' : 'min-h-40 flex-1']} aria-hidden="true">
  {#each months as item, index (item.month)}
    <rect
      data-testid="evolution-bar"
      data-cents={item.total_cents}
      class={index === months.length - 1 ? 'fill-accent' : 'fill-muted opacity-40'}
      x="{index * slot + slot * 0.18}%"
      y="{100 - scale(item.total_cents)}%"
      width="{slot * 0.64}%"
      height="{scale(item.total_cents)}%"
      rx="4"
    >
      <title>{formatMonth(item.month)} : {amountText(item.total_cents)}</title>
    </rect>
  {/each}
</svg>
<div class="mt-1 flex text-xs text-muted" aria-hidden="true">
  {#each months as item, index (item.month)}
    <span
      class={[
        'flex min-w-0 flex-1 justify-center whitespace-nowrap',
        // Every other label on narrow screens, always keeping the current month.
        months.length > 6 && (months.length - 1 - index) % 3 !== 0 && 'max-sm:invisible',
        months.length > 8 && (months.length - 1 - index) % 2 !== 0 && 'invisible',
      ]}
    >
      {formatMonth(item.month).split(' ')[0]}
    </span>
  {/each}
</div>
<!-- Text equivalent. -->
<ul class="sr-only">
  {#each months as item (item.month)}
    <li>{formatMonth(item.month)} : {amountText(item.total_cents)}</li>
  {/each}
</ul>
