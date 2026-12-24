<script lang="ts">
  import { tick, type Snippet } from 'svelte';
  import { pendingPatch, write } from '../../lib/budget.svelte';
  import { parseAmount } from '../../lib/amount';
  import { amountInput, formatShare } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { Line, LinePatch, Member } from '../../lib/types';
  import { scope } from '../../lib/scope.svelte';
  import { remove, view } from '../../lib/ui.svelte';
  import Amount from '../Amount.svelte';
  import Icon from '../Icon.svelte';
  import OwnerTag from './OwnerTag.svelte';

  type Field = 'name' | 'amount';

  /** `extra`: full detail of the line, shown below it (Detail page, no dragging there). */
  let {
    line,
    nature,
    nextId,
    members,
    extra,
  }: {
    line: Line;
    nature: string;
    nextId: number | undefined;
    members: Member[];
    extra?: Snippet;
  } = $props();

  const patch = $derived(pendingPatch(line.id));
  const name = $derived(patch.name ?? line.name);
  const amount = $derived(patch.amount_cents ?? line.amount_cents);
  const ownerId = $derived(patch.owner_id === undefined ? line.owner_id : patch.owner_id);
  const editing = $derived(view.editing?.lineId === line.id ? view.editing.field : null);

  // "60 / 40", in the order of the members.
  const split = $derived(
    ownerId === null && line.split_mode === 'percent' && line.percent_shares
      ? members.map((member) => ({
          name: member.name,
          share: formatShare(
            line.percent_shares?.find((item) => item.member_id === member.id)?.share_bp ?? 0,
          ),
        }))
      : null,
  );

  // In a member's view, what a common line costs them, as the server computed it.
  const viewer = $derived(
    ownerId === null && amount !== 0 && patch.amount_cents === undefined
      ? members.find((member) => member.id === scope.member)
      : undefined,
  );

  let text = $state('');
  let error = $state('');
  let row: HTMLElement;

  function focusInput(node: HTMLInputElement) {
    node.focus();
    node.select();
  }

  // A zero amount starts as an empty field: just type.
  function startValue(field: Field): string {
    if (field === 'name') return name;
    return amount === 0 ? '' : amountInput(amount);
  }

  function edit(field: Field) {
    // Keep what was typed when the server refused it.
    if (!error) text = startValue(field);
    view.editing = { lineId: line.id, field };
  }

  function send(change: LinePatch, field?: Field) {
    const typed = text;
    void write('PATCH', `/api/lines/${line.id}`, change, { lineId: line.id, patch: change }).then(
      (result) => {
        if (result.ok || !result.message || !field) return;
        text = typed;
        error = result.message;
        view.editing = { lineId: line.id, field };
      },
    );
  }

  /** False when what was typed cannot be saved. */
  function commit(field: Field): boolean {
    if (field === 'name') {
      const value = text.trim();
      if (!value) error = fr.budget.nameRequired;
      else {
        error = '';
        if (value !== name) send({ name: value }, field);
      }
    } else if (amount === 0 && !text.trim()) {
      // Left to fill later: nothing to save.
      error = '';
    } else {
      const cents = parseAmount(text);
      if (cents === null) error = fr.budget.invalidAmount;
      else {
        error = '';
        if (cents !== amount) send({ amount_cents: cents }, field);
      }
    }
    return !error;
  }

  async function onkeydown(event: KeyboardEvent, field: Field) {
    if (event.key === 'Escape') {
      event.preventDefault();
      error = '';
      view.editing = null;
      await tick();
      row.querySelector<HTMLElement>(`[data-edit="${field}"]`)?.focus();
    } else if (event.key === 'Enter' && !event.isComposing) {
      event.preventDefault();
      const filling = field === 'amount' && amount === 0;
      if (!commit(field)) return;
      // While filling, carry on into the following boxes.
      const next = nextId ?? (filling ? nextEmptyLine() : undefined);
      if (next !== undefined) view.editing = { lineId: next, field };
      else {
        view.editing = null;
        await tick();
        row.closest('section')?.querySelector<HTMLElement>('[data-add]')?.focus();
      }
    }
  }

  function nextEmptyLine(): number | undefined {
    const rows = [...document.querySelectorAll<HTMLElement>('[data-line]')];
    const after = rows.slice(rows.indexOf(row) + 1);
    const found = after.find((item) => item.querySelector('[data-empty]'));
    return found ? Number(found.dataset.line) : undefined;
  }

  function onblur(field: Field) {
    // Skipped when Enter or Escape already moved the editing elsewhere.
    if (view.editing?.lineId !== line.id || view.editing.field !== field) return;
    if (commit(field)) view.editing = null;
  }

  const destroy = () =>
    void remove(`/api/lines/${line.id}`, `/api/lines/${line.id}/restore`, fr.line.removed(name));

  // Focus moved here by "Enter" on the previous line: start from the current value.
  $effect.pre(() => {
    if (editing && !text) text = startValue(editing);
    if (!editing && !error) text = '';
  });
</script>

{#snippet input(field: Field, label: string)}
  <input
    class={[
      'field !rounded-[10px] !border-2 !border-accent !px-1.5 sm:pointer-fine:!min-h-[34px]',
      field === 'amount' && 'text-right',
      error && 'text-bad',
    ]}
    aria-label={label}
    aria-invalid={error ? true : undefined}
    inputmode={field === 'amount' ? 'decimal' : 'text'}
    maxlength={field === 'name' ? 80 : 20}
    placeholder={field === 'amount' ? '0' : undefined}
    autocomplete="off"
    enterkeyhint="next"
    bind:value={text}
    onkeydown={(event) => void onkeydown(event, field)}
    onblur={() => {
      onblur(field);
    }}
    {@attach focusInput}
  />
{/snippet}

<li
  bind:this={row}
  data-line={line.id}
  class={['group/line @container', !extra && 'pointer-fine:cursor-grab']}
  draggable={!extra && !editing}
  ondragstart={(event) => {
    event.stopPropagation();
    event.dataTransfer?.setData('application/x-foyer-line', String(line.id));
    event.dataTransfer?.setData(`application/x-foyer-line-${nature}`, '');
  }}
>
  <div
    class="grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-x-1.5 text-[0.9375rem]
      @[17rem]:grid-cols-[minmax(0,1fr)_auto_minmax(4rem,auto)_auto]"
  >
    <div class="min-w-0">
      {#if editing === 'name'}
        {@render input('name', fr.budget.editName(line.name))}
      {:else}
        <button
          type="button"
          data-edit="name"
          class="min-h-11 w-full min-w-11 cursor-text rounded-[10px] text-left break-words hyphens-auto
            hover:bg-soft sm:pointer-fine:min-h-[34px]"
          aria-label={fr.budget.editName(name)}
          onclick={() => {
            edit('name');
          }}
        >
          {name}
        </button>
      {/if}
    </div>
    <div
      class="col-start-1 row-start-2 flex min-w-0 items-center justify-self-start
        @[17rem]:col-start-2 @[17rem]:row-start-1 @[17rem]:justify-self-center"
    >
      <OwnerTag
        {ownerId}
        {members}
        lineName={name}
        onchange={(owner_id: number | null) => {
          send({ owner_id });
        }}
      />
    </div>
    <div class="col-start-2 row-start-1 justify-self-end @[17rem]:col-start-3">
      {#if editing === 'amount'}
        <div class="w-24">{@render input('amount', fr.budget.editAmount(line.name))}</div>
      {:else}
        <button
          type="button"
          data-edit="amount"
          data-empty={amount === 0 ? '' : undefined}
          class="min-h-11 w-full min-w-11 cursor-text rounded-[10px] px-1 text-right whitespace-nowrap
            hover:bg-soft sm:pointer-fine:min-h-[34px]"
          aria-label={fr.budget.editAmount(name)}
          aria-describedby="amount-{line.id}"
          onclick={() => {
            edit('amount');
          }}
        >
          <span id="amount-{line.id}">
            <span class={[amount === 0 && 'text-muted']}><Amount cents={amount} /></span>
          </span>
        </button>
      {/if}
    </div>
    <div class="col-start-3 row-start-1 flex justify-end @[17rem]:col-start-4">
      <button
        type="button"
        class="btn-icon -mr-2 sm:mr-0 sm:pointer-fine:h-[34px] sm:pointer-fine:w-6
          sm:pointer-fine:opacity-0 sm:pointer-fine:group-focus-within/line:opacity-100
          sm:pointer-fine:group-hover/line:opacity-100"
        aria-label={fr.budget.details(name)}
        onclick={() => (view.detailsOf = line.id)}
      >
        <Icon name="more" class="size-4" />
      </button>
      <button
        type="button"
        class="btn-icon max-sm:hidden pointer-fine:h-[34px] pointer-fine:w-6"
        aria-label={fr.budget.remove(name)}
        onclick={destroy}
      >
        <Icon name="close" class="size-3.5" />
      </button>
    </div>
    {#if split || viewer || (!extra && ((line.frequency !== 'monthly' && amount !== 0) || line.is_provision))}
      <p class="col-span-3 row-start-3 text-xs text-muted @[17rem]:col-span-4 @[17rem]:row-start-2">
        {#if split}
          <span class="whitespace-nowrap" data-testid="split-hint">
            <span class="sr-only">
              {fr.line.splitOf(split.map((part) => `${part.name} ${part.share} %`).join(', '))}
            </span>
            <span aria-hidden="true">{split.map((part) => part.share).join(' / ')}</span>
          </span>
        {/if}
        {#if viewer}
          <span class="whitespace-nowrap text-text" data-testid="viewer-share">
            {split ? '· ' : ''}{fr.detail.memberShare(viewer.name)} :
            <Amount cents={line.monthly_cents} />{fr.budget.perMonth}
          </span>
        {/if}
        {#if !extra && line.frequency !== 'monthly' && amount !== 0}
          <span class="whitespace-nowrap">
            <Amount cents={amount} />{fr.budget.per[line.frequency]}
          </span>
          {#if patch.amount_cents === undefined}
            ·
            <span class="whitespace-nowrap">
              <Amount cents={line.monthly_cents} />{fr.budget.perMonth}
            </span>
          {/if}
        {/if}
        {#if !extra && line.is_provision}
          <span class="rounded-[4px] bg-soft px-1.5 py-0.5">{fr.budget.provision}</span>
        {/if}
      </p>
    {/if}
  </div>
  {@render extra?.()}
  {#if error && editing}
    <p class="pb-2 text-sm text-bad" role="alert">
      {error}
      <button
        type="button"
        class="min-h-11 cursor-pointer px-2 font-semibold underline"
        onmousedown={(event) => {
          event.preventDefault();
        }}
        onclick={() => {
          error = '';
          view.editing = null;
          view.detailsOf = line.id;
        }}
      >
        {fr.budget.openDetails}
      </button>
    </p>
  {/if}
</li>
