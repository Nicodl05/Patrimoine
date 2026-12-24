<script lang="ts">
  import { tick } from 'svelte';
  import { parseAmount } from '../../lib/amount';
  import { write } from '../../lib/budget.svelte';
  import { add, type Choice } from '../../lib/i18n/add';
  import { fr } from '../../lib/i18n/fr';
  import { scope } from '../../lib/scope.svelte';
  import type { InvestmentType, Member, PercentShare } from '../../lib/types';
  import { isPassbook, isPersonal } from '../../lib/wealth';
  import SaveStatus from '../budget/SaveStatus.svelte';
  import Quota from './Quota.svelte';
  import TypeAndOwner from './TypeAndOwner.svelte';

  let {
    members,
    choice,
    onclose,
  }: {
    members: Member[];
    choice: Choice & { type: InvestmentType };
    onclose: (id: number | null) => void;
  } = $props();

  // The form is made anew for each choice.
  const { type, name: prefill } = (() => choice)();
  const passbook = isPassbook(type);

  let name = $state(prefill);
  let value = $state('');
  let monthly = $state('');
  let note = $state('');
  let purchase = $state('');
  // A personal passbook starts with the member on screen, or the first one.
  let ownerId = $state<number | null>(
    isPersonal(type) ? (scope.member ?? (() => members)()[0]?.id ?? null) : null,
  );
  let ownership = $state<PercentShare[] | null>(null);
  let error = $state('');
  let busy = $state(false);
  let nameInput = $state<HTMLInputElement>();

  // The dialog focuses its close button first: move on to the name.
  $effect(() => {
    if (nameInput) void tick().then(() => nameInput?.select());
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    const value_cents = parseAmount(value);
    const monthly_contribution_cents = monthly.trim() ? parseAmount(monthly) : 0;
    const bought = type === 'real_estate' && purchase.trim();
    const purchase_price_cents = bought ? parseAmount(purchase) : null;
    if (!name.trim()) error = fr.budget.nameRequired;
    else if (
      value_cents === null ||
      monthly_contribution_cents === null ||
      (bought && purchase_price_cents === null)
    )
      error = fr.budget.invalidAmount;
    else if (!busy) {
      error = '';
      busy = true;
      const result = await write('POST', '/api/investments', {
        name: name.trim(),
        type,
        owner_id: ownerId,
        value_cents,
        monthly_contribution_cents,
        note: note.trim(),
        purchase_price_cents,
        ...(ownerId === null && ownership ? { ownership } : {}),
      });
      busy = false;
      if (result.ok) onclose(result.id);
      else error = result.message;
    }
  }
</script>

<div class="mt-2"><SaveStatus /></div>
<form class="mt-2 grid gap-4" onsubmit={submit} novalidate>
  <label class="grid gap-1 text-sm text-muted">
    {fr.invest.name}
    <input
      class="field"
      bind:this={nameInput}
      bind:value={name}
      maxlength="80"
      autocomplete="off"
    />
  </label>
  <div class={['grid gap-2', type !== 'real_estate' && 'grid-cols-2']}>
    <label class="grid content-end gap-1 text-sm text-muted">
      {passbook ? add.balance : fr.invest.value}
      <input
        class="field text-right"
        bind:value
        inputmode="decimal"
        maxlength="20"
        autocomplete="off"
      />
    </label>
    {#if type !== 'real_estate'}
      <label class="grid content-end gap-1 text-sm text-muted">
        {fr.invest.monthly}
        <input
          class="field text-right"
          bind:value={monthly}
          inputmode="decimal"
          maxlength="20"
          placeholder="0"
          autocomplete="off"
        />
      </label>
    {/if}
  </div>
  <TypeAndOwner {members} {type} {ownerId} onowner={(next: number | null) => (ownerId = next)} />
  {#if ownerId === null && members.length === 2}
    <Quota
      {members}
      value={ownership}
      onchange={(next: PercentShare[] | null) => (ownership = next)}
    />
  {/if}
  {#if type === 'real_estate'}
    <label class="grid gap-1 text-sm text-muted">
      {fr.wealth.purchasePrice}
      <input
        class="field text-right"
        bind:value={purchase}
        inputmode="decimal"
        maxlength="20"
        autocomplete="off"
      />
    </label>
  {/if}
  <label class="grid gap-1 text-sm text-muted">
    {fr.invest.note}
    <textarea class="field py-2" rows="2" maxlength="500" bind:value={note}></textarea>
  </label>
  {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
  <button type="submit" class="btn-primary" disabled={busy}>{fr.invest.add}</button>
</form>
