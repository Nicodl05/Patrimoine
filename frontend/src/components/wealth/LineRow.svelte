<script lang="ts">
  import { formatDate, formatDecimal, formatGain } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { preferences } from '../../lib/preferences.svelte';
  import type { HoldingLine } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import Icon from '../Icon.svelte';

  /** No `onedit`: the line can only be read here. */
  let { line, onedit }: { line: HoldingLine; onedit?: (() => void) | undefined } = $props();

  let open = $state(false);

  // Quantities and prices give the amounts away: masked with them.
  const hidden = '••••';
  const quantity = (text: string) => (preferences.hideAmounts ? hidden : formatDecimal(text));
  const price = (text: string) =>
    preferences.hideAmounts ? `${hidden}\u00a0€` : `${formatDecimal(text, 2)}\u00a0€`;
</script>

<li data-testid="holding-line">
  <button
    type="button"
    class="flex min-h-11 w-full cursor-pointer items-center gap-3 rounded-md px-1 py-2 text-left hover:bg-soft"
    aria-expanded={open}
    onclick={() => (open = !open)}
  >
    <span class="min-w-0 flex-1 break-words">{line.name}</span>
    <span class="shrink-0 font-bold whitespace-nowrap"><Amount cents={line.value_cents} /></span>
    <Icon name="down" class="size-4 shrink-0 text-muted {open ? 'rotate-180' : ''}" />
  </button>
  {#if open}
    <div class="flex flex-wrap items-center justify-between gap-x-3 px-1 pb-2">
      <div class="min-w-0 text-sm text-muted">
        {#if line.kind === 'security' && line.quantity && line.unit_cost && line.last_price}
          <p>
            {quantity(line.quantity)} × {fr.wealth.unitCostShort}
            {price(line.unit_cost)} · {fr.wealth.price}
            {price(line.last_price)}
            {#if line.price_date}· {fr.wealth.priceOn(formatDate(line.price_date))}{/if}
          </p>
        {/if}
        {#if line.gain_cents !== null}
          <p>
            {fr.wealth.gain} :
            <span
              class={[
                'whitespace-nowrap',
                line.gain_cents > 0 && 'text-ok',
                line.gain_cents < 0 && 'text-bad',
              ]}
            >
              <Amount cents={line.gain_cents} signed />
              {#if line.gain_bp !== null}({formatGain(line.gain_bp)}){/if}
            </span>
          </p>
        {/if}
      </div>
      {#if onedit}
        <button
          type="button"
          class="btn-secondary ml-auto text-sm"
          aria-label={fr.wealth.editLine(line.name)}
          onclick={onedit}
        >
          {fr.wealth.edit}
        </button>
      {/if}
    </div>
  {/if}
</li>
