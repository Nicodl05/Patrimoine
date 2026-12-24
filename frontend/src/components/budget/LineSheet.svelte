<script lang="ts">
  import { untrack } from 'svelte';
  import { parseAmount } from '../../lib/amount';
  import { colorClass, natureOf } from '../../lib/boxes';
  import { write } from '../../lib/budget.svelte';
  import { amountInput, formatShare, parseShare } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type {
    Budget,
    Frequency,
    Line,
    LinePatch,
    PercentShare,
    Share,
    SplitMode,
  } from '../../lib/types';
  import { remove } from '../../lib/ui.svelte';
  import Amount from '../Amount.svelte';
  import Icon from '../Icon.svelte';
  import SaveStatus from './SaveStatus.svelte';

  let { line, budget, onclose }: { line: Line; budget: Budget; onclose: () => void } = $props();

  // The form starts from the line as it was when the panel opened.
  const initial = untrack(() => line);
  const members = untrack(() => budget.members);
  const kind = untrack(
    () => budget.boxes.find((box) => box.id === line.box_id)?.special_kind ?? null,
  );
  const incomeLine = kind === 'income';
  const targets = $derived(
    budget.boxes.filter((box) => natureOf(box.special_kind) === natureOf(kind)),
  );

  let name = $state(initial.name);
  let amount = $state(amountInput(initial.amount_cents));
  let boxId = $state(initial.box_id);
  // 0 stands for "common": radio values cannot be null.
  let owner = $state(initial.owner_id ?? 0);
  let frequency = $state<Frequency>(initial.frequency);
  let split = $state<SplitMode>(initial.split_mode);
  let fixed = $state(
    members.map((member) => {
      const share = initial.fixed_shares?.find((item) => item.member_id === member.id);
      return share ? amountInput(share.amount_cents) : '';
    }),
  );
  let percents = $state(
    members.map((member) =>
      formatShare(
        initial.percent_shares?.find((item) => item.member_id === member.id)?.share_bp ?? 5000,
      ),
    ),
  );

  // Two members: typing one share fills the other up to 100.
  function complement(index: number) {
    const bp = parseShare(percents[index] ?? '');
    if (bp !== null && members.length === 2) percents[1 - index] = formatShare(10_000 - bp);
  }

  let countsInSplit = $state(initial.counts_in_split);
  let provision = $state(initial.is_provision);
  let note = $state(initial.note);
  let error = $state('');
  let busy = $state(false);

  async function save(event: SubmitEvent) {
    event.preventDefault();
    error = '';
    const cents = parseAmount(amount);
    if (!name.trim()) error = fr.budget.nameRequired;
    else if (cents === null) error = fr.budget.invalidAmount;
    if (error || cents === null || busy) return;

    const patch: LinePatch = {
      name: name.trim(),
      amount_cents: cents,
      box_id: boxId,
      owner_id: owner || null,
      frequency,
      is_provision: provision,
      note,
    };
    if (incomeLine) patch.counts_in_split = countsInSplit;
    if (!owner) {
      patch.split_mode = split;
      if (split === 'fixed') {
        const shares: Share[] = [];
        members.forEach((member, index) => {
          const value = parseAmount(fixed[index] ?? '');
          if (value !== null) shares.push({ member_id: member.id, amount_cents: value });
        });
        if (shares.length !== members.length) {
          error = fr.budget.invalidAmount;
          return;
        }
        patch.fixed_shares = shares;
      }
      if (split === 'percent') {
        const shares = members.map((member, index) => ({
          member_id: member.id,
          share_bp: parseShare(percents[index] ?? ''),
        }));
        const valid = shares.filter((item): item is PercentShare => item.share_bp !== null);
        if (valid.length !== members.length) {
          error = fr.line.invalidShare;
          return;
        }
        patch.percent_shares = valid;
      }
    }
    busy = true;
    const result = await write('PATCH', `/api/lines/${initial.id}`, patch, {
      lineId: initial.id,
      patch,
    });
    busy = false;
    if (result.ok) onclose();
    else error = result.message;
  }

  async function destroy() {
    onclose();
    await remove(
      `/api/lines/${initial.id}`,
      `/api/lines/${initial.id}/restore`,
      fr.line.removed(initial.name),
    );
  }
</script>

<div class="mt-2"><SaveStatus /></div>

<form class="mt-2 grid gap-4" onsubmit={save} novalidate>
  <div class="grid grid-cols-[minmax(0,1fr)_8rem] gap-2">
    <label class="grid gap-1 text-sm text-muted">
      {fr.budget.lineName}
      <input
        class="field text-base text-text"
        bind:value={name}
        maxlength="80"
        autocomplete="off"
      />
    </label>
    <label class="grid gap-1 text-sm text-muted">
      {fr.budget.amount}
      <input
        class="field text-base text-text text-right"
        bind:value={amount}
        inputmode="decimal"
        maxlength="20"
        autocomplete="off"
      />
    </label>
  </div>
  <fieldset>
    <legend class="mb-2 text-sm text-muted">{fr.line.box}</legend>
    <div class="flex flex-wrap gap-2">
      {#each targets as box (box.id)}
        <label class={['choice !px-3 break-words', colorClass(box.color)]}>
          <input type="radio" class="cover" value={box.id} bind:group={boxId} />
          <span class="size-2.5 shrink-0 rounded-[3px] bg-(--c)"></span>
          <span class="min-w-0">{box.name}</span>
        </label>
      {/each}
    </div>
  </fieldset>
  <fieldset>
    <legend class="mb-2 text-sm text-muted">{fr.line.owner}</legend>
    <div class="flex flex-wrap gap-2">
      <label class="choice">
        <input type="radio" class="cover" value={0} bind:group={owner} />{fr.budget.common}
      </label>
      {#each members as member (member.id)}
        <label class="choice">
          <input type="radio" class="cover" value={member.id} bind:group={owner} />{member.name}
        </label>
      {/each}
    </div>
  </fieldset>
  <fieldset>
    <legend class="mb-2 text-sm text-muted">{fr.line.frequency}</legend>
    <div class="flex flex-wrap gap-2">
      {#each ['monthly', 'quarterly', 'annual'] as const as value (value)}
        <label class="choice">
          <input type="radio" class="cover" {value} bind:group={frequency} />
          {fr.line.frequencies[value]}
        </label>
      {/each}
    </div>
  </fieldset>
  {#if !owner}
    <fieldset>
      <legend class="mb-2 text-sm text-muted">{fr.line.split}</legend>
      <div class="flex flex-wrap gap-2">
        {#each ['equal', 'percent', 'income', 'fixed'] as const as value (value)}
          <label class="choice">
            <input type="radio" class="cover" {value} bind:group={split} />
            {fr.line.splits[value]}
          </label>
        {/each}
      </div>
      {#if split === 'percent'}
        <div class="mt-3 grid grid-cols-2 gap-2">
          {#each members as member, index (member.id)}
            <label class="grid content-end gap-1 text-sm">
              {fr.line.percentShare(member.name)}
              <input
                class="field text-base text-text text-right"
                bind:value={percents[index]}
                oninput={() => {
                  complement(index);
                }}
                inputmode="decimal"
                maxlength="6"
                autocomplete="off"
              />
            </label>
          {/each}
        </div>
        <p class="mt-1 text-xs text-muted">{fr.line.percentHint}</p>
      {/if}
      {#if split === 'fixed'}
        <div class="mt-3 grid grid-cols-2 gap-2">
          {#each members as member, index (member.id)}
            <label class="grid gap-1 text-sm">
              {fr.line.fixedShare(member.name)}
              <input
                class="field text-base text-text text-right"
                bind:value={fixed[index]}
                inputmode="decimal"
                maxlength="20"
                autocomplete="off"
              />
            </label>
          {/each}
        </div>
        <p class="mt-1 text-xs text-muted">{fr.line.fixedHint}</p>
      {/if}
      {#if initial.owner_id === null}
        <p class="mt-2 text-xs text-muted">
          {fr.line.currentShares} :
          {#each line.shares as share, index (share.member_id)}
            {index ? ' · ' : ''}{members.find((m) => m.id === share.member_id)?.name}
            <Amount cents={share.amount_cents} />
          {/each}
        </p>
      {/if}
    </fieldset>
  {/if}
  {#if incomeLine}
    <label class="flex min-h-11 cursor-pointer items-center gap-3">
      <input type="checkbox" class="size-5 accent-accent" bind:checked={countsInSplit} />
      {fr.line.countsInSplit}
    </label>
  {/if}
  <label class="flex min-h-11 cursor-pointer items-center gap-3">
    <input type="checkbox" class="size-5 accent-accent" bind:checked={provision} />
    {fr.line.provision}
  </label>
  <label class="grid gap-1 text-sm text-muted">
    {fr.line.note}
    <textarea class="field text-base text-text py-2" rows="2" maxlength="500" bind:value={note}
    ></textarea>
  </label>
  {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
  <div class="flex flex-wrap-reverse justify-between gap-2">
    <button type="button" class="btn-quiet text-bad" onclick={() => void destroy()}>
      <Icon name="trash" class="size-5" />{fr.line.remove}
    </button>
    <button type="submit" class="btn-primary" disabled={busy}>{fr.line.save}</button>
  </div>
</form>
