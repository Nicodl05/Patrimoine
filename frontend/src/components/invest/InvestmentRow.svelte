<script lang="ts">
  import { pendingInvestment, write } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { removeInvestment } from '../../lib/invest';
  import { isHalved } from '../../lib/scope.svelte';
  import { session } from '../../lib/session.svelte';
  import type { HoldingLine, Investment, InvestmentPatch, Member } from '../../lib/types';
  import { holdsLines, isPassbook, isPersonal, quotaHint, takesImport } from '../../lib/wealth';
  import Amount from '../Amount.svelte';
  import OwnerTag from '../budget/OwnerTag.svelte';
  import Icon from '../Icon.svelte';
  import InlineValue from '../InlineValue.svelte';
  import LineRow from '../wealth/LineRow.svelte';

  /** One holding of the selected class, with its lines. */
  let {
    investment,
    members,
    ondetails,
    online,
    onimport,
    ondeposit,
  }: {
    investment: Investment;
    members: Member[];
    ondetails: () => void;
    online: (line: HoldingLine | null) => void;
    onimport: () => void;
    ondeposit: () => void;
  } = $props();

  // What is still waiting to be saved stays on screen.
  const shown = $derived({ ...investment, ...pendingInvestment(investment.id) });

  const quota = $derived(quotaHint(investment, members));
  const halved = $derived(isHalved(investment.owner_id));

  const send = (patch: InvestmentPatch) =>
    write('PATCH', `/api/investments/${investment.id}`, patch, {
      investmentId: investment.id,
      investment: patch,
    });
</script>

<li class="py-2" data-testid="investment">
  {#if halved}
    <div class="flex items-baseline justify-between gap-3 px-1">
      <span class="min-w-0 font-semibold break-words">{investment.name}</span>
      <span class="font-bold whitespace-nowrap"><Amount cents={investment.value_cents} /></span>
    </div>
    <p class="px-1 text-sm text-muted">{fr.wealth.halfShown}</p>
    {#if investment.lines.length}
      <ul class="divide-y divide-line border-t border-line">
        {#each investment.lines as line (line.id)}
          <LineRow {line} />
        {/each}
      </ul>
    {/if}
  {:else}
    <div class="grid grid-cols-[minmax(0,1fr)_minmax(6rem,auto)_auto] items-center gap-x-2">
      <InlineValue
        value={shown.name}
        label={fr.invest.editName(shown.name)}
        save={(name) => send({ name: String(name) })}
      >
        <span class="font-semibold">{shown.name}</span>
      </InlineValue>
      <div class="justify-self-end">
        {#if investment.lines.length}
          <p class="px-1 text-right font-bold whitespace-nowrap" title={fr.wealth.fromLines}>
            <Amount cents={investment.value_cents} />
          </p>
        {:else}
          <InlineValue
            align="right"
            value={shown.value_cents}
            label={fr.invest.editValue(shown.name)}
            save={(cents) => send({ value_cents: Number(cents) })}
          >
            <span class="font-bold whitespace-nowrap"><Amount cents={shown.value_cents} /></span>
          </InlineValue>
        {/if}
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
      <OwnerTag
        ownerId={shown.owner_id}
        {members}
        lineName={shown.name}
        common={!isPersonal(shown.type)}
        onchange={(owner_id: number | null) => void send({ owner_id })}
      />
      {#if quota}<span data-testid="quota-hint">{fr.invest.quotaHint(quota)}</span>{/if}
      {#if shown.type !== 'real_estate' || shown.monthly_contribution_cents}
        <span class="flex items-center gap-1">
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
      {/if}
      {#if investment.purchase_price_cents !== null}
        <span>{fr.wealth.boughtFor} <Amount cents={investment.purchase_price_cents} /></span>
      {/if}
    </div>
    {#if investment.note}
      <p class="px-1 text-sm break-words whitespace-pre-line text-muted">{investment.note}</p>
    {/if}
    {#if investment.lines.length}
      <ul class="divide-y divide-line border-t border-line">
        {#each investment.lines as line (line.id)}
          <LineRow
            {line}
            onedit={() => {
              online(line);
            }}
          />
        {/each}
      </ul>
    {/if}
    {#if isPassbook(shown.type) && !investment.lines.length}
      <div class="pt-2">
        <button
          type="button"
          class="btn-secondary text-sm"
          aria-label={fr.wealth.topUpOf(shown.name)}
          onclick={ondeposit}
        >
          {fr.wealth.topUp}
        </button>
      </div>
    {/if}
    {#if holdsLines(shown.type)}
      <div class="flex flex-wrap gap-2 pt-2">
        <button
          type="button"
          class="btn-secondary text-sm"
          aria-label={fr.wealth.addLineTo(shown.name)}
          onclick={() => {
            online(null);
          }}
        >
          {fr.wealth.addLine}
        </button>
        {#if takesImport(shown.type) && !session.demo}
          <button
            type="button"
            class="btn-secondary text-sm"
            aria-label={fr.wealth.importCsvTo(shown.name)}
            onclick={onimport}
          >
            {fr.wealth.importCsv}
          </button>
        {/if}
      </div>
    {/if}
  {/if}
</li>
