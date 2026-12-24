<script lang="ts">
  import { tick } from 'svelte';
  import { parseAmount } from '../../lib/amount';
  import { write } from '../../lib/budget.svelte';
  import { add } from '../../lib/i18n/add';
  import { fr } from '../../lib/i18n/fr';
  import type { Investment } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import SaveStatus from '../budget/SaveStatus.svelte';

  /** Money put on a passbook or taken from it: the server computes the new balance. */
  let { investment, onclose }: { investment: Investment; onclose: () => void } = $props();

  const group = $props.id();
  let withdraw = $state(false);
  let amount = $state('');
  let error = $state('');
  let busy = $state(false);
  let input = $state<HTMLInputElement>();

  $effect(() => {
    if (input) void tick().then(() => input?.focus());
  });

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    const cents = parseAmount(amount);
    if (!cents) error = fr.budget.invalidAmount;
    else if (!busy) {
      error = '';
      busy = true;
      const result = await write('POST', `/api/investments/${investment.id}/deposits`, {
        amount_cents: withdraw ? -cents : cents,
      });
      busy = false;
      if (result.ok) onclose();
      else error = result.message;
    }
  }
</script>

<p class="text-muted">{add.current} <Amount cents={investment.value_cents} /></p>
<div class="mt-2"><SaveStatus /></div>
<form class="mt-2 grid gap-4" onsubmit={submit} novalidate>
  <fieldset>
    <legend class="mb-2 text-sm text-muted">{add.direction}</legend>
    <div class="flex gap-2">
      {#each [false, true] as value (value)}
        <label class="choice flex-1 text-sm">
          <input
            type="radio"
            class="cover"
            name="{group}-direction"
            checked={value === withdraw}
            onchange={() => (withdraw = value)}
          />
          {value ? add.withdraw : add.deposit}
        </label>
      {/each}
    </div>
  </fieldset>
  <label class="grid gap-1 text-sm text-muted">
    {add.amount}
    <input
      class="field text-right"
      bind:this={input}
      bind:value={amount}
      inputmode="decimal"
      maxlength="20"
      autocomplete="off"
    />
  </label>
  {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
  <button type="submit" class="btn-primary" disabled={busy}>{add.submit}</button>
</form>
