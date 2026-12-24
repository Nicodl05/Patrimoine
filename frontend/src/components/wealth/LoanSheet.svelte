<script lang="ts">
  import { tick } from 'svelte';
  import { parseAmount } from '../../lib/amount';
  import { write } from '../../lib/budget.svelte';
  import { amountInput, formatDate, formatShare, parseShare } from '../../lib/format';
  import { fiche } from '../../lib/i18n/fiche';
  import { fr } from '../../lib/i18n/fr';
  import type { Loan, Member, PercentShare, RepaymentOption } from '../../lib/types';
  import { removeLoan } from '../../lib/wealth';
  import Amount from '../Amount.svelte';
  import SaveStatus from '../budget/SaveStatus.svelte';
  import Quota from '../invest/Quota.svelte';
  import SheetField from '../invest/SheetField.svelte';
  import Icon from '../Icon.svelte';

  /** A loan and its borrower insurance; `loan` null: a new one. */
  let {
    loan,
    members,
    options,
    onclose,
  }: {
    loan: Loan | null;
    members: Member[];
    options: RepaymentOption[];
    onclose: (id: number | null) => void;
  } = $props();

  const euros = (cents: number | null | undefined) => (cents == null ? '' : amountInput(cents));

  // The fields are read once: later answers must not overwrite what is being typed.
  const start = (() => ({
    owner: loan?.owner_id ?? null,
    line: loan?.repayment_line_id ?? null,
    form: {
      name: loan?.name ?? fiche.loan,
      lender: loan?.lender ?? '',
      principal: euros(loan?.principal_cents),
      rate: loan?.rate_bp == null ? '' : formatShare(loan.rate_bp),
      startDate: loan?.start_date ?? '',
      duration: loan?.duration_months == null ? '' : String(loan.duration_months),
      mode: loan?.balance_mode ?? 'manual',
      remaining: euros(loan?.remaining_cents),
      payment: euros(loan?.monthly_payment_cents),
      borrowerInsurer: loan?.borrower_insurer ?? '',
      borrowerAmount: euros(loan?.borrower_insurance_cents),
      note: loan?.note ?? '',
    },
  }))();
  let form = $state(start.form);
  let ownerId = $state<number | null>(start.owner);
  let lineId = $state<number | null>(start.line);
  // A chosen line since deleted stays out of the options: it is shown as automatic, not resent.
  const selectedLine = $derived(options.some((item) => item.line_id === lineId) ? lineId : null);
  const nameOf = (id: number) => members.find((member) => member.id === id)?.name ?? '';
  // Untouched, the split is not sent: the server keeps what it has.
  let ownership = $state<PercentShare[] | null | undefined>(undefined);
  let errors = $state<Record<string, string>>({});
  let message = $state('');
  let done = $state(false);
  let busy = $state(false);
  let element: HTMLFormElement;

  const computed = $derived(loan?.balance_mode === 'auto' ? loan.computed : null);
  const owners = $derived<{ id: number | null; name: string }[]>([
    { id: null, name: fr.budget.common },
    ...members,
  ]);

  // Server field name to the input that carries it.
  const SERVER_FIELDS: Record<string, string> = {
    name: 'name',
    lender: 'lender',
    principal_cents: 'principal',
    rate_bp: 'rate',
    start_date: 'startDate',
    duration_months: 'duration',
    remaining_cents: 'remaining',
    monthly_payment_cents: 'payment',
    borrower_insurer: 'borrowerInsurer',
    borrower_insurance_cents: 'borrowerAmount',
    repayment_line_id: 'repayment',
  };

  function read() {
    const found: Record<string, string> = {};
    const optional = <T,>(
      key: keyof typeof form,
      parse: (text: string) => T | null,
      invalid: string,
    ): T | null => {
      const text = form[key].trim();
      if (!text) return null;
      const result = parse(text);
      if (result === null) found[key] = invalid;
      return result;
    };
    const amount = (key: keyof typeof form) => optional(key, parseAmount, fiche.invalid.amount);

    const auto = form.mode === 'auto';
    const terms = {
      principal_cents: amount('principal'),
      rate_bp: optional('rate', parseShare, fiche.invalid.rate),
      start_date: form.startDate || null,
      duration_months: optional(
        'duration',
        (text) => (/^[1-9]\d{0,2}$/.test(text) ? Number(text) : null),
        fiche.invalid.months,
      ),
    };
    if (!form.name.trim()) found.name = fiche.invalid.name;
    if (auto) {
      for (const [key, field] of [
        ['principal', 'principal_cents'],
        ['rate', 'rate_bp'],
        ['startDate', 'start_date'],
        ['duration', 'duration_months'],
      ] as const)
        if (terms[field] === null) found[key] ??= fiche.invalid.required;
    }
    const remaining = auto ? null : amount('remaining');
    if (!auto && remaining === null) found.remaining = fiche.invalid.amount;
    const body = {
      name: form.name.trim(),
      lender: form.lender.trim(),
      ...terms,
      balance_mode: form.mode,
      borrower_insurer: form.borrowerInsurer.trim(),
      borrower_insurance_cents: amount('borrowerAmount'),
      // In automatic mode the server computes the capital and the payment.
      ...(auto ? {} : { remaining_cents: remaining, monthly_payment_cents: amount('payment') }),
      owner_id: ownerId,
      ...(lineId === (loan?.repayment_line_id ?? null) ? {} : { repayment_line_id: lineId }),
      note: form.note.trim(),
      ...(ownerId === null && ownership !== undefined ? { ownership } : {}),
    };
    errors = found;
    return Object.keys(found).length ? null : body;
  }

  async function focusError() {
    await tick();
    element.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus();
  }

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (busy) return;
    done = false;
    message = '';
    const body = read();
    if (!body) {
      message = fiche.fix;
      void focusError();
      return;
    }
    busy = true;
    const result = loan
      ? await write('PATCH', `/api/loans/${loan.id}`, body)
      : await write('POST', '/api/loans', body);
    busy = false;
    if (result.ok) {
      if (!loan) {
        onclose(result.id);
        return;
      }
      done = true;
      ownership = undefined;
      // The capital the server computed is the starting point of a later manual entry.
      form.remaining = euros(loan.remaining_cents);
      form.payment = euros(loan.monthly_payment_cents);
      return;
    }
    const key = SERVER_FIELDS[result.field?.split('.').pop() ?? ''];
    if (key) {
      errors = { [key]: result.message };
      message = fiche.fix;
      void focusError();
    } else message = result.message;
  }
</script>

{#snippet field(
  key: Exclude<keyof typeof form, 'mode' | 'note'>,
  label: string,
  options: { mode?: 'decimal' | 'numeric'; type?: 'date'; wide?: boolean } = {},
)}
  <SheetField id={key} {label} bind:value={form[key]} error={errors[key]} {...options} />
{/snippet}

<form
  bind:this={element}
  class="mt-2 grid gap-5"
  onsubmit={submit}
  oninput={() => (done = false)}
  novalidate
>
  <p class="text-sm text-muted">{fiche.unsaved}</p>

  <section class="grid gap-3 border-t border-line pt-3" aria-labelledby="fiche-loan">
    <h3 id="fiche-loan" class="font-semibold">{fiche.loan}</h3>
    <div class="grid gap-2 min-[360px]:grid-cols-2">
      {@render field('name', fiche.loanName, { wide: true })}
      {@render field('lender', fiche.lender, { wide: true })}
      {@render field('principal', fiche.principal, { mode: 'decimal' })}
      {@render field('rate', fiche.rate, { mode: 'decimal' })}
      {@render field('startDate', fiche.startDate, { type: 'date' })}
      {@render field('duration', fiche.duration, { mode: 'numeric' })}
    </div>
    <fieldset aria-describedby="fiche-mode-hint">
      <legend class="mb-2 text-sm text-muted">{fiche.mode}</legend>
      <div class="grid gap-2 min-[360px]:grid-cols-2">
        {#each ['auto', 'manual'] as const as mode (mode)}
          <label class="choice !px-2 text-sm">
            <input
              type="radio"
              class="cover"
              name="fiche-mode"
              value={mode}
              bind:group={form.mode}
            />
            {fiche.modes[mode]}
          </label>
        {/each}
      </div>
      <p id="fiche-mode-hint" class="mt-1 text-sm text-muted">{fiche.modeHints[form.mode]}</p>
    </fieldset>
    {#if form.mode === 'manual'}
      <div class="grid gap-2 min-[360px]:grid-cols-2">
        {@render field('remaining', fiche.remaining, { mode: 'decimal' })}
        {@render field('payment', fiche.payment, { mode: 'decimal' })}
      </div>
    {:else if computed}
      <dl class="rounded-xl bg-soft px-3 py-2" data-testid="fiche-computed">
        {#each ['remaining_cents', 'monthly_payment_cents', 'repaid_cents', 'interest_remaining_cents'] as const as key (key)}
          <div class="flex flex-wrap items-baseline justify-between gap-x-3 py-1">
            <dt class="text-sm text-muted">{fiche.computed[key]}</dt>
            <dd class="figure ml-auto" data-testid="computed-{key}">
              <Amount cents={computed[key]} />
            </dd>
          </div>
        {/each}
        <div class="flex flex-wrap items-baseline justify-between gap-x-3 py-1">
          <dt class="text-sm text-muted">{fiche.computed.end_date}</dt>
          <dd class="figure ml-auto">{formatDate(computed.end_date)}</dd>
        </div>
      </dl>
    {:else}
      <p class="rounded-xl bg-soft px-3 py-2 text-sm">{fiche.notComputed}</p>
    {/if}
    <fieldset>
      <legend class="mb-2 text-sm text-muted">{fiche.owner}</legend>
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
        effective={ownership === undefined ? loan?.effective_ownership : undefined}
        onchange={(next: PercentShare[] | null) => (ownership = next)}
      />
    {/if}
  </section>

  <section class="grid gap-3 border-t border-line pt-3" aria-labelledby="fiche-repayment">
    <h3 id="fiche-repayment" class="font-semibold">{fiche.repayment}</h3>
    <label class="grid gap-1 text-sm text-muted">
      {fiche.repaymentLine}
      <select
        class="field text-base text-text"
        value={selectedLine === null ? '' : String(selectedLine)}
        aria-invalid={errors.repayment ? true : undefined}
        aria-describedby={errors.repayment ? 'fiche-repayment-error' : undefined}
        onchange={(event) => {
          const value = event.currentTarget.value;
          lineId = value ? Number(value) : null;
          done = false;
        }}
      >
        <option value="">{fiche.autoLine}</option>
        {#each options as option (option.line_id)}
          <option value={String(option.line_id)}>{option.label} ({option.box_name})</option>
        {/each}
      </select>
    </label>
    {#if errors.repayment}
      <p id="fiche-repayment-error" class="text-sm text-bad">{errors.repayment}</p>
    {/if}
    {#if loan}
      <div class="rounded-xl bg-soft px-3 py-2 text-sm" data-testid="loan-repayment">
        {#if loan.repayment}
          <p class="break-words">
            {fiche.linked} : <span class="font-semibold">{loan.repayment.label}</span>
            · <Amount cents={loan.repayment.monthly_cents} />{fr.budget.perMonth}
            {#if loan.repayment.automatic}· {fiche.automaticLink}{/if}
          </p>
        {:else}
          <p>{fiche.noLink}</p>
        {/if}
        {#if loan.effective_ownership.length}
          <p class="text-muted">
            {fiche.shares} :
            {loan.effective_ownership
              .map((item) => `${nameOf(item.member_id)} ${formatShare(item.share_bp)}\u00a0%`)
              .join(' · ')}
          </p>
        {/if}
      </div>
    {/if}
  </section>

  <section class="grid gap-3 border-t border-line pt-3" aria-labelledby="fiche-insurance">
    <h3 id="fiche-insurance" class="font-semibold">{fiche.borrower}</h3>
    <div class="grid gap-2 min-[360px]:grid-cols-2">
      {@render field('borrowerInsurer', fiche.insurer)}
      {@render field('borrowerAmount', fiche.borrowerAmount, { mode: 'decimal' })}
    </div>
    <label class="grid gap-1 text-sm text-muted">
      {fr.invest.note}
      <textarea class="field py-2" rows="2" maxlength="500" bind:value={form.note}></textarea>
    </label>
  </section>

  <div class="sticky bottom-0 -mx-5 grid gap-2 border-t border-line bg-card px-5 py-3">
    <SaveStatus />
    {#if message}<p class="text-sm text-bad" role="alert">{message}</p>{/if}
    {#if done}<p class="text-sm font-semibold text-ok" role="status">{fiche.saved}</p>{/if}
    <button type="submit" class="btn-primary" disabled={busy}>
      {loan ? fiche.save : fiche.create}
    </button>
  </div>
  {#if loan}
    <button
      type="button"
      class="btn-secondary text-bad"
      onclick={() => {
        // Read before closing: the panel then no longer has a loan.
        const { id, name } = loan;
        onclose(null);
        void removeLoan(id, name);
      }}
    >
      <Icon name="trash" class="size-5" />{fr.wealth.removeLoan}
    </button>
  {/if}
</form>
