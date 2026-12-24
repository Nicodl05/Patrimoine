<script lang="ts">
  import { tick } from 'svelte';
  import { parseAmount } from '../../lib/amount';
  import { write } from '../../lib/budget.svelte';
  import { amountInput, formatDate, formatShare, parseShare } from '../../lib/format';
  import { fiche } from '../../lib/i18n/fiche';
  import { fr } from '../../lib/i18n/fr';
  import type { Investment, Loan, Member, PercentShare } from '../../lib/types';
  import { parseDecimal } from '../../lib/wealth';
  import Amount from '../Amount.svelte';
  import SaveStatus from '../budget/SaveStatus.svelte';
  import Quota from './Quota.svelte';

  /** The apartment, its loan and their insurances. Nothing is written before "Enregistrer". */
  let {
    investment,
    loans,
    members,
    onother,
  }: { investment: Investment; loans: Loan[]; members: Member[]; onother: () => void } = $props();

  const euros = (cents: number | null | undefined) => (cents == null ? '' : amountInput(cents));

  const propertyForm = () => {
    const info = investment.property;
    return {
      name: investment.name,
      value: euros(investment.value_cents),
      price: euros(investment.purchase_price_cents),
      purchaseDate: info?.purchase_date ?? '',
      notaryFees: euros(info?.notary_fees_cents),
      surface: info?.surface_m2?.replace('.', ',') ?? '',
      homeInsurer: info?.home_insurer ?? '',
      homeAmount: euros(info?.home_insurance_cents),
      homeFrequency: info?.home_insurance_frequency ?? 'annual',
    };
  };
  const loanForm = (loan: Loan | undefined) => ({
    loanName: loan?.name ?? fr.wealth.classes.loan,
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
  });

  // The fields are read once: later answers must not overwrite what is being typed.
  const start = (() => ({ loan: loans[0], property: propertyForm() }))();
  let loanId = $state<number | null>(start.loan?.id ?? null);
  const loan = $derived(loans.find((item) => item.id === loanId));
  let form = $state({ ...start.property, ...loanForm(start.loan) });
  /** The loan fields as last read: a new loan is only created once one of them changed. */
  let untouched = JSON.stringify(loanForm(start.loan));
  // Untouched, a split is not sent: the server keeps what it has.
  let ownership = $state<PercentShare[] | null | undefined>(undefined);
  let loanOwnership = $state<PercentShare[] | null | undefined>(undefined);
  let errors = $state<Record<string, string>>({});
  let message = $state('');
  let done = $state(false);
  let busy = $state(false);
  let element: HTMLFormElement;

  const computed = $derived(loan?.balance_mode === 'auto' ? loan.computed : null);

  function choose(id: number) {
    loanId = id;
    const next = loanForm(loans.find((item) => item.id === id));
    untouched = JSON.stringify(next);
    Object.assign(form, next);
    loanOwnership = undefined;
    errors = {};
  }

  // Server field name to the input that carries it.
  const SERVER_FIELDS: Record<string, string> = {
    name: 'name',
    value_cents: 'value',
    purchase_price_cents: 'price',
    purchase_date: 'purchaseDate',
    notary_fees_cents: 'notaryFees',
    surface_m2: 'surface',
    home_insurer: 'homeInsurer',
    home_insurance_cents: 'homeAmount',
    lender: 'lender',
    principal_cents: 'principal',
    rate_bp: 'rate',
    start_date: 'startDate',
    duration_months: 'duration',
    remaining_cents: 'remaining',
    monthly_payment_cents: 'payment',
    borrower_insurer: 'borrowerInsurer',
    borrower_insurance_cents: 'borrowerAmount',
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

    const name = form.name.trim();
    if (!name) found.name = fiche.invalid.name;
    const value = amount('value');
    if (value === null) found.value = fiche.invalid.amount;
    const property = {
      purchase_date: form.purchaseDate || null,
      notary_fees_cents: amount('notaryFees'),
      surface_m2: optional('surface', (text) => parseDecimal(text, 2), fiche.invalid.surface),
      home_insurer: form.homeInsurer.trim(),
      home_insurance_cents: amount('homeAmount'),
      home_insurance_frequency: form.homeFrequency,
    };
    const price = amount('price');

    const withLoan = loanId !== null || JSON.stringify(loanFields()) !== untouched;
    let body = null;
    if (withLoan) {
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
      if (!form.loanName.trim()) found.loanName = fiche.invalid.name;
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
      body = {
        name: form.loanName.trim(),
        lender: form.lender.trim(),
        ...terms,
        balance_mode: form.mode,
        borrower_insurer: form.borrowerInsurer.trim(),
        borrower_insurance_cents: amount('borrowerAmount'),
        // In automatic mode the server computes the capital and the payment.
        ...(auto ? {} : { remaining_cents: remaining, monthly_payment_cents: amount('payment') }),
        ...(loanOwnership === undefined ? {} : { ownership: loanOwnership }),
      };
    }
    errors = found;
    if (Object.keys(found).length) return null;
    return {
      investment: {
        ...(name !== investment.name ? { name } : {}),
        ...(value !== investment.value_cents ? { value_cents: value } : {}),
        purchase_price_cents: price,
        ...(ownership === undefined ? {} : { ownership }),
        property,
      },
      loan: body,
    };
  }

  function loanFields() {
    const keys = Object.keys(loanForm(undefined)) as (keyof ReturnType<typeof loanForm>)[];
    return Object.fromEntries(keys.map((key) => [key, form[key]]));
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
    const bodies = read();
    if (!bodies) {
      message = fiche.fix;
      void focusError();
      return;
    }
    busy = true;
    let result = await write('PATCH', `/api/investments/${investment.id}`, bodies.investment);
    let onLoan = false;
    if (result.ok && bodies.loan) {
      onLoan = true;
      result =
        loanId === null
          ? await write('POST', '/api/loans', bodies.loan)
          : await write('PATCH', `/api/loans/${loanId}`, bodies.loan);
      if (result.ok) loanId = result.id;
    }
    busy = false;
    if (result.ok) {
      done = true;
      ownership = loanOwnership = undefined;
      // The capital the server computed is the starting point of a later manual entry.
      const kept = loans.find((item) => item.id === loanId);
      form.remaining = euros(kept?.remaining_cents);
      form.payment = euros(kept?.monthly_payment_cents);
      untouched = JSON.stringify(loanFields());
      return;
    }
    const field = SERVER_FIELDS[result.field?.split('.').pop() ?? ''];
    const key = onLoan && field === 'name' ? 'loanName' : field;
    if (key) {
      errors = { [key]: result.message };
      message = fiche.fix;
      void focusError();
    } else message = result.message;
  }
</script>

{#snippet field(
  key: Exclude<keyof typeof form, 'mode' | 'homeFrequency'>,
  label: string,
  options: { mode?: 'decimal' | 'numeric'; type?: 'date'; wide?: boolean } = {},
)}
  <div class={['grid content-end gap-1', options.wide && 'col-span-full']}>
    <label class="grid gap-1 text-sm text-muted">
      {label}
      <input
        class={['field text-base text-text', options.mode && 'text-right']}
        type={options.type ?? 'text'}
        inputmode={options.mode}
        maxlength={options.mode ? 20 : 80}
        autocomplete="off"
        aria-invalid={errors[key] ? true : undefined}
        aria-describedby={errors[key] ? `fiche-${key}` : undefined}
        bind:value={form[key]}
      />
    </label>
    {#if errors[key]}<p id="fiche-{key}" class="text-sm text-bad">{errors[key]}</p>{/if}
  </div>
{/snippet}

<form
  bind:this={element}
  class="mt-2 grid gap-5"
  onsubmit={submit}
  oninput={() => (done = false)}
  novalidate
>
  <p class="text-sm text-muted">{fiche.unsaved}</p>

  <section class="grid gap-3 border-t border-line pt-3" aria-labelledby="fiche-property">
    <h3 id="fiche-property" class="font-semibold">{fiche.property}</h3>
    <div class="grid gap-2 min-[360px]:grid-cols-2">
      {@render field('name', fiche.name, { wide: true })}
      {@render field('value', fiche.value, { mode: 'decimal' })}
      {@render field('price', fiche.price, { mode: 'decimal' })}
      {@render field('purchaseDate', fiche.purchaseDate, { type: 'date' })}
      {@render field('notaryFees', fiche.notaryFees, { mode: 'decimal' })}
      {@render field('surface', fiche.surface, { mode: 'decimal' })}
    </div>
    {#if investment.owner_id === null && members.length === 2}
      <Quota
        {members}
        value={ownership === undefined ? investment.ownership : ownership}
        onchange={(next: PercentShare[] | null) => (ownership = next)}
      />
    {/if}
  </section>

  <section class="grid gap-3 border-t border-line pt-3" aria-labelledby="fiche-loan">
    <h3 id="fiche-loan" class="font-semibold">{fiche.loan}</h3>
    {#if loans.length > 1}
      <label class="grid gap-1 text-sm text-muted">
        {fiche.chooseLoan}
        <select
          class="field text-base text-text"
          value={loanId}
          onchange={(event) => {
            choose(Number(event.currentTarget.value));
          }}
        >
          {#each loans as item (item.id)}<option value={item.id}>{item.name}</option>{/each}
        </select>
      </label>
    {/if}
    <div class="grid gap-2 min-[360px]:grid-cols-2">
      {@render field('loanName', fiche.loanName, { wide: true })}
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
    {#if loan && loan.owner_id === null && members.length === 2}
      {#key loan.id}
        <Quota
          {members}
          value={loanOwnership === undefined ? loan.ownership : loanOwnership}
          effective={loanOwnership === undefined ? loan.effective_ownership : undefined}
          onchange={(next: PercentShare[] | null) => (loanOwnership = next)}
        />
      {/key}
    {/if}
  </section>

  <section class="grid gap-3 border-t border-line pt-3" aria-labelledby="fiche-insurance">
    <h3 id="fiche-insurance" class="font-semibold">{fiche.insurance}</h3>
    <fieldset class="grid gap-2">
      <legend class="mb-2 text-sm font-medium">{fiche.home}</legend>
      <div class="grid gap-2 min-[360px]:grid-cols-2">
        {@render field('homeInsurer', fiche.insurer)}
        {@render field('homeAmount', fiche.homeAmount, { mode: 'decimal' })}
        <label class="col-span-full grid gap-1 text-sm text-muted">
          {fiche.frequency}
          <select class="field text-base text-text" bind:value={form.homeFrequency}>
            {#each ['monthly', 'quarterly', 'annual'] as const as key (key)}
              <option value={key}>{fiche.frequencies[key]}</option>
            {/each}
          </select>
        </label>
      </div>
      {#if investment.home_insurance_monthly_cents}
        <p class="text-sm text-muted" data-testid="home-monthly">
          {fiche.monthly} :
          <span class="text-text">
            <Amount cents={investment.home_insurance_monthly_cents} />
          </span>
        </p>
      {/if}
    </fieldset>
    <fieldset class="grid gap-2">
      <legend class="mb-2 text-sm font-medium">{fiche.borrower}</legend>
      <div class="grid gap-2 min-[360px]:grid-cols-2">
        {@render field('borrowerInsurer', fiche.insurer)}
        {@render field('borrowerAmount', fiche.borrowerAmount, { mode: 'decimal' })}
      </div>
    </fieldset>
  </section>

  <div class="sticky bottom-0 -mx-5 grid gap-2 border-t border-line bg-card px-5 py-3">
    <SaveStatus />
    {#if message}<p class="text-sm text-bad" role="alert">{message}</p>{/if}
    {#if done}<p class="text-sm font-semibold text-ok" role="status">{fiche.saved}</p>{/if}
    <button type="submit" class="btn-primary" disabled={busy}>{fiche.save}</button>
  </div>
  <button type="button" class="btn-quiet justify-center text-sm" onclick={onother}>
    {fiche.other}
  </button>
</form>
