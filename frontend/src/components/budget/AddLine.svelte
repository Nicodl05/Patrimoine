<script lang="ts">
  import { tick } from 'svelte';
  import { parseAmount } from '../../lib/amount';
  import { natureOf } from '../../lib/boxes';
  import { write } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { splitPatch, splitValues } from '../../lib/split';
  import type { Box, Frequency, Member, SplitMode } from '../../lib/types';
  import { view } from '../../lib/ui.svelte';
  import FrequencySelect from './FrequencySelect.svelte';
  import SplitChoice from './SplitChoice.svelte';
  import SplitFields from './SplitFields.svelte';

  let { box, members }: { box: Box; members: Member[] } = $props();

  const open = $derived(view.addingIn === box.id);
  const label = $derived(
    {
      income: fr.budget.addIncome,
      tax: fr.budget.addTax,
      saving: fr.budget.addSaving,
      housing: null,
    }[box.special_kind ?? 'housing'] ?? fr.budget.addLine,
  );

  let name = $state('');
  let amount = $state('');
  let frequency = $state<Frequency>('monthly');
  const periodic = $derived(['spending', 'saving'].includes(natureOf(box.special_kind)));
  let error = $state('');
  let split = $state<SplitMode>('equal');
  let shares = $state<string[]>([]);
  let sharesBox = $state<HTMLDivElement>();
  const choosable = $derived(periodic && members.length === 2);

  function choose(mode: 'equal' | 'percent' | 'fixed') {
    if (mode !== split && mode !== 'equal') shares = splitValues(mode, members);
    split = mode;
    if (mode === 'fixed') amount = '';
  }
  let nameInput = $state<HTMLInputElement>();
  let amountField = $state<HTMLInputElement>();
  let trigger = $state<HTMLButtonElement>();

  $effect(() => {
    if (open) nameInput?.focus();
  });

  async function close() {
    view.addingIn = null;
    name = amount = error = '';
    frequency = 'monthly';
    split = 'equal';
    await tick();
    trigger?.focus();
  }

  function submit(event: SubmitEvent) {
    event.preventDefault();
    const label = name.trim();
    if (!label) {
      error = fr.budget.nameRequired;
      nameInput?.focus();
      return;
    }
    const byAmounts = split === 'fixed';
    const entry = byAmounts ? sharesBox?.querySelector('input') : amountField;
    const empty = byAmounts ? shares.every((text) => !text.trim()) : !amount.trim();
    if (empty && document.activeElement === nameInput) {
      entry?.focus();
      return;
    }
    const detail =
      split === 'equal' ? {} : splitPatch(split as 'percent' | 'fixed', shares, members);
    if (typeof detail === 'string') {
      error = detail;
      return;
    }
    const cents = byAmounts ? null : parseAmount(amount);
    if (!byAmounts && cents === null) {
      error = fr.budget.invalidAmount;
      amountField?.focus();
      return;
    }
    const typed = { amount, split, shares };
    const line = {
      box_id: box.id,
      name: label,
      ...(cents !== null && { amount_cents: cents }),
      frequency,
      ...(split !== 'equal' && { split_mode: split }),
      ...(detail.fixed_shares && { fixed_shares: detail.fixed_shares }),
      ...(detail.percent_shares && { percent_shares: detail.percent_shares }),
    };
    void write('POST', '/api/lines', line, { newLine: line }).then((result) => {
      if (result.ok || !result.message) return;
      // Refused: give the input back.
      view.addingIn = line.box_id;
      name = label;
      ({ amount, split, shares } = typed);
      frequency = line.frequency;
      error = result.message;
    });
    // Ready for the next line at once.
    name = amount = error = '';
    frequency = 'monthly';
    split = 'equal';
    nameInput?.focus();
  }

  function onkeydown(event: KeyboardEvent) {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    void close();
  }
</script>

{#if open}
  <form class="mt-2 grid gap-2 border-t border-line pt-3" onsubmit={submit} novalidate>
    <div class="flex flex-wrap gap-2">
      <input
        class="field !w-auto flex-1 basis-32"
        bind:this={nameInput}
        bind:value={name}
        aria-label={fr.budget.lineName}
        placeholder={fr.budget.lineName}
        maxlength="80"
        autocomplete="off"
        enterkeyhint="next"
        {onkeydown}
      />
      <div class="ml-auto flex gap-1">
        <input
          class="field !w-26 text-right"
          bind:this={amountField}
          bind:value={amount}
          aria-label={fr.budget.amount}
          placeholder={split === 'fixed' ? fr.line.total : fr.budget.amount}
          readonly={split === 'fixed'}
          tabindex={split === 'fixed' ? -1 : undefined}
          inputmode="decimal"
          maxlength="20"
          autocomplete="off"
          enterkeyhint="done"
          {onkeydown}
        />
        {#if periodic}
          <FrequencySelect
            value={frequency}
            label={fr.line.frequency}
            onchange={(value: Frequency) => (frequency = value)}
            {onkeydown}
          />
        {/if}
      </div>
    </div>
    {#if choosable}
      <div><SplitChoice value={split} label={fr.line.split} onchoose={choose} /></div>
      {#if split === 'percent' || split === 'fixed'}
        <div bind:this={sharesBox}>
          <SplitFields mode={split} {members} bind:values={shares} {onkeydown} />
        </div>
      {/if}
    {/if}
    {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
    <div class="flex justify-end gap-2">
      <button type="button" class="btn-secondary" onclick={() => void close()}>
        {fr.budget.cancel}
      </button>
      <button type="submit" class="btn-secondary !border-accent text-accent">
        {fr.budget.add}
      </button>
    </div>
  </form>
{:else}
  <button
    type="button"
    data-add
    bind:this={trigger}
    class="btn-quiet mt-1 w-full text-left text-sm sm:pointer-fine:min-h-[34px]"
    onclick={() => (view.addingIn = box.id)}
  >
    + {label}
  </button>
{/if}
