<script lang="ts">
  import { parseAmount } from '../../lib/amount';
  import { write } from '../../lib/budget.svelte';
  import { amountInput } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { today } from '../../lib/invest';
  import type { HoldingLine, Investment, LineKind } from '../../lib/types';
  import { parseDecimal, removeLine } from '../../lib/wealth';
  import Amount from '../Amount.svelte';
  import SaveStatus from '../budget/SaveStatus.svelte';
  import Icon from '../Icon.svelte';

  /** `line` null: a new one. */
  let {
    investment,
    line,
    onclose,
  }: { investment: Investment; line: HoldingLine | null; onclose: () => void } = $props();

  const typed = (value: string | null | undefined) => (value ?? '').replace('.', ',');
  // The form starts from the line as it was opened.
  const initial = (() => ({
    kind: line?.kind ?? 'security',
    name: line?.name ?? '',
    isin: line?.isin ?? '',
    quantity: typed(line?.quantity),
    unit_cost: typed(line?.unit_cost),
    last_price: typed(line?.last_price),
    price_date: line?.price_date ?? today(),
    cash: line?.cash_cents != null ? amountInput(line.cash_cents) : '',
  }))();

  let kind = $state<LineKind>(initial.kind);
  let name = $state(initial.name);
  let isin = $state(initial.isin);
  let quantity = $state(initial.quantity);
  let unitCost = $state(initial.unit_cost);
  let lastPrice = $state(initial.last_price);
  let priceDate = $state(initial.price_date);
  let cash = $state(initial.cash);
  let error = $state('');
  let confirming = $state(false);
  let busy = $state(false);

  /** The fields to send, or null with `error` set. */
  function fields(): Record<string, unknown> | null {
    const title = name.trim();
    if (!title) {
      error = fr.budget.nameRequired;
      return null;
    }
    if (kind === 'cash') {
      const cash_cents = parseAmount(cash);
      if (cash_cents === null) error = fr.budget.invalidAmount;
      return cash_cents === null ? null : { name: title, cash_cents };
    }
    const count = parseDecimal(quantity, 8);
    const cost = parseDecimal(unitCost, 6);
    const price = parseDecimal(lastPrice, 6);
    if (count === null) error = fr.wealth.invalidQuantity;
    else if (cost === null || price === null) error = fr.wealth.invalidPrice;
    else
      return {
        name: title,
        isin: isin.trim() || null,
        quantity: count,
        unit_cost: cost,
        last_price: price,
        price_date: priceDate || null,
      };
    return null;
  }

  /** Only what changed, so that an untouched price keeps its date and source. */
  function changes(all: Record<string, unknown>): Record<string, unknown> {
    const same: Record<string, boolean> = {
      name: name.trim() === initial.name,
      isin: isin.trim() === initial.isin,
      quantity: quantity === initial.quantity,
      unit_cost: unitCost === initial.unit_cost,
      last_price: lastPrice === initial.last_price,
      price_date: priceDate === initial.price_date,
      cash_cents: cash === initial.cash,
    };
    return Object.fromEntries(Object.entries(all).filter(([key]) => !same[key]));
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    error = '';
    const all = fields();
    if (!all || busy) return;
    if (!line && !investment.lines.length && investment.value_cents && !confirming) {
      confirming = true;
      return;
    }
    busy = true;
    const result = line
      ? await write('PATCH', `/api/holding-lines/${line.id}`, changes(all))
      : await write('POST', `/api/investments/${investment.id}/lines`, {
          kind,
          ...all,
        });
    busy = false;
    if (result.ok) onclose();
    else error = result.message;
  }
</script>

<div class="mt-2"><SaveStatus /></div>
<form class="mt-2 grid gap-4" onsubmit={submit} novalidate>
  {#if !line}
    <fieldset>
      <legend class="mb-2 text-sm text-muted">{fr.wealth.kind}</legend>
      <div class="grid grid-cols-2 gap-2">
        {#each ['security', 'cash'] as const as key (key)}
          <label class="choice text-sm">
            <input type="radio" class="cover" name="line-kind" value={key} bind:group={kind} />
            {fr.wealth.kinds[key]}
          </label>
        {/each}
      </div>
    </fieldset>
  {/if}
  <label class="grid gap-1 text-sm text-muted">
    {fr.wealth.lineName}
    <input class="field" bind:value={name} maxlength="120" autocomplete="off" />
  </label>
  {#if kind === 'cash'}
    <label class="grid gap-1 text-sm text-muted">
      {fr.wealth.cashAmount}
      <input
        class="field text-right"
        bind:value={cash}
        inputmode="decimal"
        maxlength="20"
        autocomplete="off"
      />
    </label>
  {:else}
    <label class="grid gap-1 text-sm text-muted">
      {fr.wealth.isin}
      <input class="field" bind:value={isin} maxlength="20" autocomplete="off" />
    </label>
    <div class="grid grid-cols-2 gap-2">
      <label class="grid content-end gap-1 text-sm text-muted">
        {fr.wealth.quantity}
        <input
          class="field text-right"
          bind:value={quantity}
          inputmode="decimal"
          maxlength="20"
          autocomplete="off"
        />
      </label>
      <label class="grid content-end gap-1 text-sm text-muted">
        {fr.wealth.unitCost}
        <input
          class="field text-right"
          bind:value={unitCost}
          inputmode="decimal"
          maxlength="20"
          autocomplete="off"
        />
      </label>
      <label class="grid content-end gap-1 text-sm text-muted">
        {fr.wealth.lastPrice}
        <input
          class="field text-right"
          bind:value={lastPrice}
          inputmode="decimal"
          maxlength="20"
          autocomplete="off"
        />
      </label>
      <label class="grid content-end gap-1 text-sm text-muted">
        {fr.wealth.priceDate}
        <input class="field" type="date" min="2000-01-01" max={today()} bind:value={priceDate} />
      </label>
    </div>
  {/if}
  {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
  {#if confirming}
    <p class="rounded-xl bg-soft px-4 py-3 text-sm" role="alert">
      {fr.wealth.firstLine} (<Amount cents={investment.value_cents} />)
    </p>
  {/if}
  <button type="submit" class="btn-primary" disabled={busy}>
    {line ? fr.wealth.saveChanges : confirming ? fr.wealth.confirmFirstLine : fr.wealth.addLine}
  </button>
  {#if line}
    <button
      type="button"
      class="btn-secondary text-bad"
      onclick={() => {
        // Read before closing: the panel then no longer has a line.
        const { id, name: title } = line;
        onclose();
        void removeLine(id, title);
      }}
    >
      <Icon name="trash" class="size-5" />{fr.wealth.removeLine}
    </button>
  {/if}
</form>
