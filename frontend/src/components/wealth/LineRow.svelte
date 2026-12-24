<script lang="ts">
  import { formatDate, formatDecimal, formatGain } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { preferences } from '../../lib/preferences.svelte';
  import type { HoldingLine } from '../../lib/types';
  import Amount from '../Amount.svelte';

  let { line, onedit }: { line: HoldingLine; onedit: () => void } = $props();

  // Quantities and prices give the amounts away: masked with them.
  const hidden = '••••';
  const quantity = (text: string) => (preferences.hideAmounts ? hidden : formatDecimal(text));
  const price = (text: string) =>
    preferences.hideAmounts ? `${hidden}\u00a0€` : `${formatDecimal(text, 2)}\u00a0€`;
</script>

<li data-testid="holding-line">
  <button
    type="button"
    class="flex min-h-11 w-full cursor-pointer items-center justify-between gap-3 rounded-md px-1 py-2 text-left hover:bg-soft"
    aria-label={fr.wealth.editLine(line.name)}
    aria-describedby="line-{line.id}"
    onclick={onedit}
  >
    <span class="min-w-0" id="line-{line.id}">
      <span class="block break-words">{line.name}</span>
      {#if line.kind === 'security' && line.quantity && line.unit_cost && line.last_price}
        <span class="block text-xs text-muted">
          {quantity(line.quantity)} × {fr.wealth.unitCostShort}
          {price(line.unit_cost)} · {fr.wealth.price}
          {price(line.last_price)}
          {#if line.price_date}· {fr.wealth.priceOn(formatDate(line.price_date))}{/if}
        </span>
      {/if}
    </span>
    <span class="shrink-0 text-right">
      <span class="block font-bold whitespace-nowrap"><Amount cents={line.value_cents} /></span>
      {#if line.gain_cents !== null}
        <span
          class={[
            'block text-xs whitespace-nowrap',
            line.gain_cents > 0 ? 'text-ok' : line.gain_cents < 0 ? 'text-bad' : 'text-muted',
          ]}
        >
          <span class="sr-only">{fr.wealth.gain} : </span>
          <Amount cents={line.gain_cents} signed />
          {#if line.gain_bp !== null}({formatGain(line.gain_bp)}){/if}
        </span>
      {/if}
    </span>
  </button>
</li>
