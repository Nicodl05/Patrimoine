<script lang="ts">
  import { parseAmount } from '../../lib/amount';
  import { pendingInvestment, write } from '../../lib/budget.svelte';
  import { amountInput, formatDate } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { ASSET_CLASSES, removeInvestment, today, ZONES } from '../../lib/invest';
  import type {
    Allocation,
    AssetClass,
    Zone,
    Investment,
    InvestmentPatch,
    InvestmentType,
    PercentShare,
    Member,
    Snapshot,
  } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import SaveStatus from '../budget/SaveStatus.svelte';
  import Icon from '../Icon.svelte';
  import InlineValue from '../InlineValue.svelte';
  import Allocations from './Allocations.svelte';
  import Quota from './Quota.svelte';
  import TypeAndOwner from './TypeAndOwner.svelte';

  let {
    investment,
    members,
    onclose,
  }: { investment: Investment; members: Member[]; onclose: () => void } = $props();

  const shown = $derived({ ...investment, ...pendingInvestment(investment.id) });
  const history = $derived([...investment.history].reverse());
  const last = $derived(investment.history.length <= 1);

  let day = $state(today());
  let value = $state('');
  let error = $state('');
  let removed = $state<Snapshot | null>(null);

  const send = (patch: InvestmentPatch) =>
    write('PATCH', `/api/investments/${investment.id}`, patch, {
      investmentId: investment.id,
      investment: patch,
    });

  const put = (date: string, value_cents: number) =>
    write('PUT', `/api/investments/${investment.id}/snapshots/${date}`, { value_cents });

  async function add(event: SubmitEvent) {
    event.preventDefault();
    const cents = parseAmount(value);
    if (!day || day > today()) error = fr.invest.invalidDate;
    else if (cents === null) error = fr.budget.invalidAmount;
    else {
      error = '';
      const result = await put(day, cents);
      if (result.ok) value = '';
      else error = result.message;
    }
  }

  async function drop(snapshot: Snapshot) {
    const result = await write(
      'DELETE',
      `/api/investments/${investment.id}/snapshots/${snapshot.date}`,
    );
    if (result.ok) removed = snapshot;
  }

  function undo() {
    if (removed) void put(removed.date, removed.value_cents);
    removed = null;
  }

  function rename(input: HTMLInputElement) {
    const name = input.value.trim();
    if (name) void send({ name });
    else input.value = shown.name;
  }

  function revalue(input: HTMLInputElement) {
    const cents = parseAmount(input.value);
    if (cents === null) input.value = amountInput(shown.value_cents);
    else void send({ value_cents: cents });
  }

  function onnotekey(event: KeyboardEvent & { currentTarget: HTMLTextAreaElement }) {
    if (event.key !== 'Escape' || event.currentTarget.value === shown.note) return;
    event.preventDefault();
    event.currentTarget.value = shown.note;
  }
</script>

<div class="mt-2"><SaveStatus /></div>
<div class="mt-2 grid gap-4">
  <label class="grid gap-1 text-sm text-muted">
    {fr.invest.name}
    <input
      class="field text-base text-text"
      maxlength="80"
      autocomplete="off"
      value={shown.name}
      onchange={(event) => {
        rename(event.currentTarget);
      }}
    />
  </label>
  {#if !investment.lines.length}
    <label class="grid gap-1 text-sm text-muted">
      {fr.invest.value}
      <input
        class="field text-base text-text text-right"
        inputmode="decimal"
        maxlength="20"
        autocomplete="off"
        value={amountInput(shown.value_cents)}
        onchange={(event) => {
          revalue(event.currentTarget);
        }}
      />
    </label>
  {/if}
  <TypeAndOwner
    {members}
    type={shown.type}
    ownerId={shown.owner_id}
    ontype={(type: InvestmentType) => void send({ type })}
    onowner={(owner_id: number | null) => void send({ owner_id })}
  />
  {#if shown.owner_id === null && members.length === 2}
    <Quota
      {members}
      value={shown.ownership}
      onchange={(ownership: PercentShare[] | null) => void send({ ownership })}
    />
  {/if}
  {#if shown.type === 'real_estate'}
    <div class="flex items-center justify-between gap-3 text-sm">
      <span>{fr.wealth.boughtFor}</span>
      <div class="w-36">
        <InlineValue
          align="right"
          clearable
          value={shown.purchase_price_cents ?? 0}
          label={fr.wealth.boughtFor}
          save={(cents) => send({ purchase_price_cents: Number(cents) || null })}
        >
          <Amount cents={shown.purchase_price_cents} />
        </InlineValue>
      </div>
    </div>
  {/if}
  <Allocations
    title={fr.invest.zoneShares}
    keys={ZONES}
    names={fr.invest.zones}
    values={shown.zones}
    save={(zones: Allocation<Zone>) => send({ zones })}
  />
  <Allocations
    title={fr.invest.classShares}
    keys={ASSET_CLASSES}
    names={fr.invest.classes}
    values={shown.asset_classes}
    save={(asset_classes: Allocation<AssetClass>) => send({ asset_classes })}
  />
  <p class="-mt-2 text-xs text-muted">{fr.invest.allocationHint}</p>
  <label class="grid gap-1 text-sm text-muted">
    {fr.invest.note}
    <textarea
      class="field py-2"
      rows="2"
      maxlength="500"
      value={shown.note}
      onkeydown={onnotekey}
      onchange={(event) => void send({ note: event.currentTarget.value.trim() })}></textarea>
  </label>

  <section aria-label={fr.invest.history}>
    <h3 class="font-semibold">{fr.invest.history}</h3>
    <ul class="mt-1 divide-y divide-line">
      {#each history as snapshot (snapshot.date)}
        <li class="flex items-center gap-2" data-testid="snapshot">
          <span class="min-w-0 flex-1 text-sm text-muted">{formatDate(snapshot.date)}</span>
          <div class="w-32">
            <InlineValue
              align="right"
              value={snapshot.value_cents}
              label={fr.invest.editSnapshot(formatDate(snapshot.date))}
              save={(cents) => put(snapshot.date, Number(cents))}
            >
              <Amount cents={snapshot.value_cents} />
            </InlineValue>
          </div>
          <button
            type="button"
            class="btn-icon disabled:cursor-default disabled:opacity-40"
            disabled={last}
            aria-label={fr.invest.removeSnapshot(formatDate(snapshot.date))}
            onclick={() => void drop(snapshot)}
          >
            <Icon name="trash" class="size-4" />
          </button>
        </li>
      {/each}
    </ul>
    {#if last}<p class="text-sm text-muted">{fr.invest.keepOne}</p>{/if}
    <div role="status">
      {#if removed}
        <p class="flex items-center justify-between gap-2 text-sm">
          {fr.invest.removedSnapshot(formatDate(removed.date))}
          <button type="button" class="btn-secondary text-accent" onclick={undo}>
            {fr.save.undo}
          </button>
        </p>
      {/if}
    </div>
    <form class="mt-3 grid grid-cols-2 gap-2" onsubmit={add} novalidate>
      <label class="grid gap-1 text-sm text-muted">
        {fr.invest.date}
        <input class="field" type="date" min="2000-01-01" max={today()} bind:value={day} />
      </label>
      <label class="grid gap-1 text-sm text-muted">
        {fr.invest.amount}
        <input
          class="field text-right"
          inputmode="decimal"
          maxlength="20"
          autocomplete="off"
          bind:value
        />
      </label>
      {#if error}<p class="col-span-2 text-sm text-bad" role="alert">{error}</p>{/if}
      <button type="submit" class="btn-secondary col-span-2">{fr.invest.addValue}</button>
    </form>
  </section>

  <button
    type="button"
    class="btn-secondary text-bad"
    onclick={() => {
      onclose();
      void removeInvestment(investment.id, shown.name);
    }}
  >
    <Icon name="trash" class="size-5" />{fr.invest.removeThis}
  </button>
</div>
