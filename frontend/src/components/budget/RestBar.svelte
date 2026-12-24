<script lang="ts">
  import { inScope, scope } from '../../lib/scope.svelte';
  import { isBlank } from '../../lib/boxes';
  import { fr } from '../../lib/i18n/fr';
  import type { Budget, Totals } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import Icon from '../Icon.svelte';

  /** Always visible at the bottom of the budget, from 640px up. */
  let { budget }: { budget: Budget } = $props();

  // Nothing typed yet: a zero remainder is neither comfortable nor worrying.
  const blank = $derived(isBlank(budget));
  const household = $derived(budget.household);
  const flows = $derived([
    { label: fr.summary.income, cents: household.income_cents },
    ...(household.taxes_cents ? [{ label: fr.summary.taxes, cents: household.taxes_cents }] : []),
    { label: fr.summary.spending, cents: household.spending_cents },
    { label: fr.summary.savings, cents: household.savings_cents },
  ]);
  const own = $derived(budget.members.find((member) => member.id === scope.member));
  const people = $derived(
    budget.member_totals
      .filter((totals) => scope.member === null && inScope(totals.member_id))
      .map((totals) => ({
        name: budget.members.find((member) => member.id === totals.member_id)?.name ?? '',
        totals,
      })),
  );
</script>

{#snippet remainder(label: string, name: string, totals: Totals, big: boolean)}
  <div class="min-w-0 text-right">
    <dt class="text-[0.8125rem] break-words text-muted">{label}</dt>
    <dd
      class={[
        'figure flex items-center justify-end gap-1',
        big ? 'text-2xl' : 'text-lg',
        !blank && { green: 'text-ok', orange: 'text-warn', red: 'text-bad' }[totals.status],
      ]}
      data-testid="remainder-{name}"
      data-status={blank ? 'blank' : totals.status}
    >
      {#if !blank && totals.status !== 'green'}
        <Icon name={totals.status === 'red' ? 'alert' : 'warning'} class="size-4" />
      {/if}
      <Amount cents={totals.remainder_cents} />
      <span class="sr-only">{blank ? fr.summary.blank : fr.summary.status[totals.status]}</span>
    </dd>
  </div>
{/snippet}

<section
  aria-label={fr.summary.label}
  class="rest-bar card sticky bottom-4 z-10 mt-4 flex flex-wrap items-end justify-between gap-x-6 gap-y-2 !py-3"
>
  <dl class="flex flex-wrap gap-x-6 gap-y-1">
    {#each flows as flow (flow.label)}
      <div>
        <dt class="text-[0.8125rem] text-muted">{flow.label}</dt>
        <dd class="figure text-lg"><Amount cents={flow.cents} /></dd>
      </div>
    {/each}
  </dl>
  <dl class="ml-auto flex flex-wrap items-end justify-end gap-x-6 gap-y-1">
    {#each people as person (person.totals.member_id)}
      {@render remainder(fr.summary.remainderOf(person.name), person.name, person.totals, false)}
    {/each}
    {@render remainder(
      own ? fr.summary.remainderOf(own.name) : fr.summary.householdRemainder,
      own?.name ?? fr.summary.household,
      household,
      true,
    )}
  </dl>
</section>
