<script lang="ts">
  import { tick } from 'svelte';
  import { parseAmount } from '../../lib/amount';
  import { write } from '../../lib/budget.svelte';
  import { amountInput } from '../../lib/format';
  import { fiche } from '../../lib/i18n/fiche';
  import type { Investment, Member, PercentShare } from '../../lib/types';
  import { parseDecimal } from '../../lib/wealth';
  import Amount from '../Amount.svelte';
  import SaveStatus from '../budget/SaveStatus.svelte';
  import Quota from './Quota.svelte';
  import SheetField from './SheetField.svelte';

  /** A property and its home insurance. Nothing is written before "Enregistrer". */
  let {
    investment,
    members,
    onother,
  }: { investment: Investment; members: Member[]; onother: () => void } = $props();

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

  // The fields are read once: later answers must not overwrite what is being typed.
  let form = $state(propertyForm());
  // Untouched, a split is not sent: the server keeps what it has.
  let ownership = $state<PercentShare[] | null | undefined>(undefined);
  let errors = $state<Record<string, string>>({});
  let message = $state('');
  let done = $state(false);
  let busy = $state(false);
  let element: HTMLFormElement;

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

    errors = found;
    if (Object.keys(found).length) return null;
    return {
      ...(name !== investment.name ? { name } : {}),
      ...(value !== investment.value_cents ? { value_cents: value } : {}),
      purchase_price_cents: price,
      ...(ownership === undefined ? {} : { ownership }),
      property,
    };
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
    const result = await write('PATCH', `/api/investments/${investment.id}`, body);
    busy = false;
    if (result.ok) {
      done = true;
      ownership = undefined;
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
  key: Exclude<keyof typeof form, 'homeFrequency'>,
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
