<script lang="ts">
  import { inScope } from '../../lib/scope.svelte';
  import { isBlank } from '../../lib/boxes';
  import { fr } from '../../lib/i18n/fr';
  import { LEVEL_TEXT } from '../../lib/remainder';
  import type { Budget } from '../../lib/types';
  import { highlight } from '../../lib/ui.svelte';
  import Amount from '../Amount.svelte';
  import Charts from '../charts/Charts.svelte';
  import Donut from '../charts/Donut.svelte';
  import Icon from '../Icon.svelte';

  /** On phones the remainder bar becomes the card at the top. */
  let { budget }: { budget: Budget } = $props();

  let open = $state(false);
  const blank = $derived(isBlank(budget));
  const household = $derived(budget.household);
  const short = $derived(household.remainder_level === 'negative');
  const level = $derived(household.remainder_level);
  const people = $derived(
    budget.member_totals
      .filter((totals) => inScope(totals.member_id))
      .map((totals) => ({
        name: budget.members.find((member) => member.id === totals.member_id)?.name ?? '',
        totals,
      })),
  );
  const rows = $derived([
    [fr.summary.income, household.income_cents],
    [fr.summary.taxes, household.taxes_cents],
    [fr.summary.savings, household.savings_cents],
  ] as const);
</script>

<section aria-label={fr.summary.label} class="summary-bar card">
  <div class="flex items-center gap-4">
    <div class="w-28 shrink-0">
      {#if budget.pies[0]}<Donut data={budget.pies[0]} onpick={highlight} mini />{/if}
    </div>
    <div class="min-w-0">
      <p class="text-sm text-muted">{fr.summary.spending}</p>
      <p class="figure text-[2rem]" data-testid="donut-total">
        <Amount cents={household.spending_cents} />
      </p>
      {#if !blank}
        <p class={['text-sm', LEVEL_TEXT[level]]} data-testid="phone-rest" data-level={level}>
          {short ? fr.summary.youLack : fr.summary.youHave}
          <span class="whitespace-nowrap">
            <Amount cents={Math.abs(household.remainder_cents)} />
          </span>
          <span class="block">{fr.summary.level[level]}</span>
        </p>
        <p class="text-xs text-muted">{fr.summary.assumption}</p>
      {/if}
    </div>
  </div>
  <details bind:open class="group mt-2">
    <summary class="btn-quiet w-full list-none justify-between text-sm">
      {fr.summary.detail}
      <Icon name="down" class="size-5 group-open:rotate-180" />
    </summary>
    {#if open}
      <dl class="text-sm">
        {#each rows as [label, cents] (label)}
          <div class="flex justify-between gap-3 border-t border-line py-2">
            <dt class="text-muted">{label}</dt>
            <dd><Amount {cents} /></dd>
          </div>
        {/each}
        {#each people as person (person.totals.member_id)}
          <div class="flex justify-between gap-3 border-t border-line py-2">
            <dt class="min-w-0 break-words text-muted">{fr.summary.remainderOf(person.name)}</dt>
            <dd class={['text-right', !blank && LEVEL_TEXT[person.totals.remainder_level]]}>
              <Amount cents={person.totals.remainder_cents} />
              {blank ? '' : `· ${fr.summary.level[person.totals.remainder_level]}`}
            </dd>
          </div>
        {/each}
      </dl>
      <div class="-mx-5 grid [&>*]:!rounded-none [&>*]:!border-x-0 [&>*]:!border-b-0">
        <Charts {budget} totalId="scope-total" />
      </div>
    {/if}
  </details>
</section>
