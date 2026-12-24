<script lang="ts">
  import { pendingInvestment, write } from '../../lib/budget.svelte';
  import { formatPercent } from '../../lib/format';
  import { typeTone, removeInvestment } from '../../lib/invest';
  import { fr } from '../../lib/i18n/fr';
  import type { Investment, InvestmentPatch, Member } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import OwnerTag from '../budget/OwnerTag.svelte';
  import Icon from '../Icon.svelte';
  import InlineValue from '../InlineValue.svelte';

  let {
    investment,
    members,
    ondetails,
  }: { investment: Investment; members: Member[]; ondetails: () => void } = $props();

  // What is still waiting to be saved stays on screen.
  const shown = $derived({ ...investment, ...pendingInvestment(investment.id) });

  const send = (patch: InvestmentPatch) =>
    write('PATCH', `/api/investments/${investment.id}`, patch, {
      investmentId: investment.id,
      investment: patch,
    });
</script>

<li class={['py-2', typeTone(shown.type)]} data-testid="investment">
  <div class="grid grid-cols-[minmax(0,1fr)_minmax(6rem,auto)_auto] items-center gap-x-2">
    <InlineValue
      value={shown.name}
      label={fr.invest.editName(shown.name)}
      save={(name) => send({ name: String(name) })}
    >
      <span class="font-semibold">{shown.name}</span>
    </InlineValue>
    <div class="justify-self-end">
      <InlineValue
        align="right"
        value={shown.value_cents}
        label={fr.invest.editValue(shown.name)}
        save={(cents) => send({ value_cents: Number(cents) })}
      >
        <span class="figure text-lg"><Amount cents={shown.value_cents} /></span>
      </InlineValue>
    </div>
    <div class="flex">
      <button
        type="button"
        class="btn-icon"
        aria-label={fr.invest.details(shown.name)}
        onclick={ondetails}
      >
        <Icon name="more" class="size-5" />
      </button>
      <button
        type="button"
        class="btn-icon max-sm:hidden"
        aria-label={fr.invest.remove(shown.name)}
        onclick={() => void removeInvestment(investment.id, shown.name)}
      >
        <Icon name="close" class="size-4" />
      </button>
    </div>
  </div>
  <div class="flex flex-wrap items-center gap-x-4 text-sm text-muted">
    <span class="flex items-center gap-2 px-1">
      <span class="size-2.5 rounded-[3px] bg-(--c)"></span>
      {fr.invest.types[shown.type]} · {formatPercent(investment.share_bp)}
    </span>
    <OwnerTag
      ownerId={shown.owner_id}
      {members}
      lineName={shown.name}
      onchange={(owner_id: number | null) => void send({ owner_id })}
    />
    <span class="ml-auto flex items-center gap-1">
      {fr.invest.monthly}
      <span class="min-w-20 text-text">
        <InlineValue
          align="right"
          value={shown.monthly_contribution_cents}
          label={fr.invest.editMonthly(shown.name)}
          save={(cents) => send({ monthly_contribution_cents: Number(cents) })}
        >
          <Amount cents={shown.monthly_contribution_cents} />
        </InlineValue>
      </span>
    </span>
  </div>
  {#if investment.note}
    <p class="px-1 text-sm break-words whitespace-pre-line text-muted">{investment.note}</p>
  {/if}
</li>
