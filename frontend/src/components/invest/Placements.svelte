<script lang="ts">
  import { fr } from '../../lib/i18n/fr';
  import { isHalved } from '../../lib/scope.svelte';
  import type { Investment, InvestmentType, Loan, Portfolio } from '../../lib/types';
  import { isPassbook } from '../../lib/wealth';
  import Amount from '../Amount.svelte';

  /** Everything held and owed, by kind; each entry opens its own sheet. */
  let {
    portfolio,
    onadd,
    onopen,
    onloan,
  }: {
    portfolio: Portfolio;
    onadd: () => void;
    onopen: (investment: Investment) => void;
    onloan: (loan: Loan) => void;
  } = $props();

  const groups = fr.placements.groups;
  const KINDS: [string, (type: InvestmentType) => boolean][] = [
    [groups.passbooks, isPassbook],
    [groups.market, (type) => type === 'pea' || type === 'cto'],
    [groups.life, (type) => type === 'assurance_vie'],
    [groups.scpi, (type) => type === 'scpi'],
    [groups.realEstate, (type) => type === 'real_estate'],
    [groups.other, (type) => type === 'crypto' || type === 'other'],
  ];

  interface Entry {
    key: string;
    name: string;
    owner: number | null;
    cents: number;
    debt: boolean;
    label: string;
    open: () => void;
  }

  const listed = $derived(
    [
      ...KINDS.map(([title, holds]) => ({
        title,
        entries: portfolio.investments
          .filter((item) => holds(item.type))
          .map((item): Entry => ({
            key: `investment-${item.id}`,
            name: item.name,
            owner: item.owner_id,
            cents: item.value_cents,
            debt: false,
            label:
              item.type === 'real_estate'
                ? fr.wealth.editProperty(item.name)
                : fr.placements.open(item.name),
            open: () => {
              onopen(item);
            },
          })),
      })),
      {
        title: groups.loans,
        entries: portfolio.loans.map((item): Entry => ({
          key: `loan-${item.id}`,
          name: item.name,
          owner: item.owner_id,
          cents: item.remaining_cents,
          debt: true,
          label: fr.wealth.editLoan(item.name),
          open: () => {
            onloan(item);
          },
        })),
      },
    ].filter((group) => group.entries.length),
  );

  const ownerName = (id: number | null) =>
    portfolio.members.find((member) => member.id === id)?.name ?? fr.budget.common;
</script>

<section
  class="mt-4 rounded-lg bg-card px-4 py-4 sm:px-6"
  aria-labelledby="placements-title"
  data-testid="placements"
>
  <div class="flex flex-wrap items-center justify-between gap-3">
    <h2 id="placements-title" class="card-title !text-lg !font-bold">{fr.placements.title}</h2>
    <button type="button" class="btn-primary max-sm:w-full" onclick={onadd}>
      {fr.invest.add}
    </button>
  </div>
  {#if !listed.length}
    <p class="mt-2 text-muted">{fr.placements.empty}</p>
  {/if}
  <div class="grid items-start gap-x-6 md:grid-cols-2">
    {#each listed as group (group.title)}
      <div class="mt-3 min-w-0" data-testid="placement-group">
        <h3 class="text-sm font-semibold text-muted">{group.title}</h3>
        <ul class="mt-1 divide-y divide-line border-t border-line">
          {#each group.entries as entry (entry.key)}
            {const halved = $derived(isHalved(entry.owner))}
            <li data-testid="placement">
              <button
                type="button"
                class="flex min-h-11 w-full cursor-pointer items-center justify-between gap-3 rounded-md px-1 py-2 text-left enabled:hover:bg-soft disabled:cursor-default"
                disabled={halved}
                aria-label={entry.label}
                aria-describedby="placement-{entry.key}"
                onclick={entry.open}
              >
                <span class="min-w-0" id="placement-{entry.key}">
                  <span class="block break-words">{entry.name}</span>
                  <span class="block text-xs text-muted">
                    {ownerName(entry.owner)}
                    {#if halved}· {fr.wealth.halfShown}{/if}
                  </span>
                </span>
                <span
                  class={[
                    'shrink-0 font-bold whitespace-nowrap',
                    entry.debt && entry.cents && 'text-bad',
                  ]}
                >
                  {#if entry.debt && entry.cents}−{/if}<Amount cents={entry.cents} />
                </span>
              </button>
            </li>
          {/each}
        </ul>
      </div>
    {/each}
  </div>
</section>
