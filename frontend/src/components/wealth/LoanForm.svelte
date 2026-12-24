<script lang="ts">
  import { parseAmount } from '../../lib/amount';
  import { write } from '../../lib/budget.svelte';
  import { amountInput } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { Loan, Member, PercentShare } from '../../lib/types';
  import { removeLoan } from '../../lib/wealth';
  import Quota from '../invest/Quota.svelte';
  import SaveStatus from '../budget/SaveStatus.svelte';
  import Icon from '../Icon.svelte';

  /** `loan` null: a new one. */
  let { loan, members, onclose }: { loan: Loan | null; members: Member[]; onclose: () => void } =
    $props();

  const initial = (() => ({
    name: loan?.name ?? '',
    remaining: loan ? amountInput(loan.remaining_cents) : '',
    payment: loan?.monthly_payment_cents != null ? amountInput(loan.monthly_payment_cents) : '',
    owner: loan?.owner_id ?? null,
    note: loan?.note ?? '',
  }))();

  // Computed by the server: neither typed nor sent.
  const auto = $derived(loan?.balance_mode === 'auto');
  let name = $state(initial.name);
  let remaining = $state(initial.remaining);
  let payment = $state(initial.payment);
  let ownerId = $state<number | null>(initial.owner);
  let note = $state(initial.note);
  // Untouched, the split is not sent: the server keeps what it has.
  let ownership = $state<PercentShare[] | null | undefined>(undefined);
  let error = $state('');
  let busy = $state(false);

  const owners = $derived<{ id: number | null; name: string }[]>([
    { id: null, name: fr.budget.common },
    ...members,
  ]);

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    const remaining_cents = parseAmount(remaining);
    const monthly_payment_cents = payment.trim() ? parseAmount(payment) : null;
    if (!name.trim()) error = fr.budget.nameRequired;
    else if (
      !auto &&
      (remaining_cents === null || (payment.trim() && monthly_payment_cents === null))
    )
      error = fr.budget.invalidAmount;
    else if (!busy) {
      error = '';
      busy = true;
      const body = {
        name: name.trim(),
        ...(auto ? {} : { remaining_cents, monthly_payment_cents }),
        owner_id: ownerId,
        note: note.trim(),
        ...(ownerId === null && ownership !== undefined ? { ownership } : {}),
      };
      const result = loan
        ? await write('PATCH', `/api/loans/${loan.id}`, body)
        : await write('POST', '/api/loans', body);
      busy = false;
      if (result.ok) onclose();
      else error = result.message;
    }
  }
</script>

<div class="mt-2"><SaveStatus /></div>
<form class="mt-2 grid gap-4" onsubmit={submit} novalidate>
  <label class="grid gap-1 text-sm text-muted">
    {fr.wealth.loanName}
    <input class="field" bind:value={name} maxlength="80" autocomplete="off" />
  </label>
  {#if auto}
    <p class="text-sm text-muted">{fr.wealth.autoBalance}</p>
  {/if}
  <div class={['grid grid-cols-2 gap-2', auto && 'hidden']}>
    <label class="grid content-end gap-1 text-sm text-muted">
      {fr.wealth.remaining}
      <input
        class="field text-right"
        bind:value={remaining}
        inputmode="decimal"
        maxlength="20"
        autocomplete="off"
      />
    </label>
    <label class="grid content-end gap-1 text-sm text-muted">
      {fr.wealth.payment}
      <input
        class="field text-right"
        bind:value={payment}
        inputmode="decimal"
        maxlength="20"
        autocomplete="off"
      />
    </label>
  </div>
  <fieldset>
    <legend class="mb-2 text-sm text-muted">{fr.invest.owner}</legend>
    <div class="flex flex-wrap gap-2">
      {#each owners as owner (owner.id)}
        <label class="choice flex-1 text-sm break-all">
          <input
            type="radio"
            class="cover"
            name="loan-owner"
            checked={owner.id === ownerId}
            onchange={() => (ownerId = owner.id)}
          />
          {owner.name}
        </label>
      {/each}
    </div>
  </fieldset>
  {#if ownerId === null && members.length === 2}
    <Quota
      {members}
      value={ownership === undefined ? (loan?.ownership ?? null) : ownership}
      effective={ownership === undefined ? (loan?.effective_ownership ?? undefined) : undefined}
      onchange={(next: PercentShare[] | null) => (ownership = next)}
    />
  {/if}
  <label class="grid gap-1 text-sm text-muted">
    {fr.invest.note}
    <textarea class="field py-2" rows="2" maxlength="500" bind:value={note}></textarea>
  </label>
  {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
  <button type="submit" class="btn-primary" disabled={busy}>
    {loan ? fr.wealth.saveChanges : fr.wealth.addLoan}
  </button>
  {#if loan}
    <button
      type="button"
      class="btn-secondary text-bad"
      onclick={() => {
        // Read before closing: the panel then no longer has a loan.
        const { id, name: title } = loan;
        onclose();
        void removeLoan(id, title);
      }}
    >
      <Icon name="trash" class="size-5" />{fr.wealth.removeLoan}
    </button>
  {/if}
</form>
