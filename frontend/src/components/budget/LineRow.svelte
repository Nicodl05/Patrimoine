<script lang="ts">
  import { tick, type Snippet } from 'svelte';
  import { pendingPatch, write } from '../../lib/budget.svelte';
  import { parseAmount } from '../../lib/amount';
  import { amountInput, formatShare } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { TypedSplit } from '../../lib/split';
  import type { Frequency, Line, LinePatch, Member } from '../../lib/types';
  import { scope } from '../../lib/scope.svelte';
  import { dropMark, sorting, sortKey, sortStart, type Handle } from '../../lib/sort.svelte';
  import { remove, view } from '../../lib/ui.svelte';
  import Amount from '../Amount.svelte';
  import Icon from '../Icon.svelte';
  import FrequencySelect from './FrequencySelect.svelte';
  import OwnerTag from './OwnerTag.svelte';
  import SplitChoice from './SplitChoice.svelte';
  import SplitEditor from './SplitEditor.svelte';

  type Field = 'name' | 'amount';

  /** `extra`: full detail of the line, shown below it (Detail page: no move to another box). */
  let {
    line,
    nature,
    nextId,
    members,
    extra,
    order,
  }: {
    line: Line;
    nature: string;
    nextId: number | undefined;
    members: Member[];
    extra?: Snippet;
    /** Place of the line in its box, for reordering. */
    order: { index: number; ids: number[]; enabled: boolean };
  } = $props();

  const patch = $derived(pendingPatch(line.id));
  const name = $derived(patch.name ?? line.name);
  const amount = $derived(patch.amount_cents ?? line.amount_cents);
  const frequency = $derived(patch.frequency ?? line.frequency);
  const periodic = $derived(nature === 'spending' || nature === 'saving');
  // The server's monthly figure is stale while an edit of this line is on its way.
  const computed = $derived(patch.amount_cents === undefined && patch.frequency === undefined);
  const ownerId = $derived(patch.owner_id === undefined ? line.owner_id : patch.owner_id);
  const editing = $derived(view.editing?.lineId === line.id ? view.editing.field : null);

  const mark = $derived(dropMark(line.box_id, order.index));
  const handle = (): Handle => ({
    boxId: line.box_id,
    lineId: line.id,
    ids: order.ids,
    name,
  });

  const splitMode = $derived(patch.split_mode ?? line.split_mode);
  const choosable = $derived(periodic && ownerId === null && members.length === 2);
  // The members' amounts are typed: the line's total is the server's.
  const byAmounts = $derived(ownerId === null && splitMode === 'fixed');
  let asked = $state<TypedSplit | null>(null);
  const editor = $derived(asked ?? (byAmounts && editing === 'amount' ? 'fixed' : null));

  function choose(mode: 'equal' | TypedSplit) {
    if (view.editing?.lineId === line.id) view.editing = null;
    error = '';
    asked = mode === 'equal' ? null : mode;
    if (mode === 'equal' && splitMode !== 'equal') send({ split_mode: 'equal' });
  }

  async function closeEditor() {
    const mode = editor;
    asked = null;
    if (view.editing?.lineId === line.id) view.editing = null;
    await tick();
    const pressed = row.querySelector<HTMLElement>('[role="group"] [aria-pressed="true"]');
    (mode === 'fixed' && byAmounts
      ? row.querySelector<HTMLElement>('[data-edit="amount"]')
      : pressed
    )?.focus();
  }

  const save = (change: LinePatch) =>
    write('PATCH', `/api/lines/${line.id}`, change, { lineId: line.id, patch: change });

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
    ownerId === null && amount !== 0 && computed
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
  class={[
    'group/line relative flex items-start',
    !extra && 'pointer-fine:cursor-grab',
    sorting.drag?.lineId === line.id && 'opacity-50',
  ]}
  draggable={!extra && !editing}
  ondragstart={(event) => {
    event.stopPropagation();
    // The handle reorders inside the box: it must not also carry the line elsewhere.
    if (sorting.drag) {
      event.preventDefault();
      return;
    }
    event.dataTransfer?.setData('application/x-foyer-line', String(line.id));
    event.dataTransfer?.setData(`application/x-foyer-line-${nature}`, '');
  }}
>
  {#if mark}
    <span
      class={[
        'pointer-events-none absolute inset-x-0 h-0.5 rounded-full bg-accent',
        mark === 'before' ? '-top-px' : '-bottom-px',
      ]}
      data-testid="drop-indicator"
    ></span>
  {/if}
  {#if order.ids.length > 1}
    <button
      type="button"
      class="btn-icon -ml-3 cursor-grab touch-none select-none disabled:cursor-default
        disabled:opacity-40 sm:pointer-fine:-ml-1 sm:pointer-fine:h-[34px] sm:pointer-fine:w-5"
      aria-label={fr.budget.reorder(name)}
      title={order.enabled ? undefined : fr.budget.reorderOff}
      disabled={!order.enabled}
      onpointerdown={(event) => {
        sortStart(event, handle());
      }}
      onkeydown={(event) => {
        sortKey(event, handle());
      }}
    >
      <Icon name="grip" class="size-4" />
    </button>
  {/if}
  <div class="@container min-w-0 flex-1">
    <!-- Narrow box: name and amount, then owner and frequency. One row when there is room. -->
    <div
      class={[
        'grid grid-cols-[minmax(0,1fr)_auto_auto] items-center gap-x-1.5 text-[0.9375rem]',
        periodic
          ? '@[24rem]:grid-cols-[minmax(0,1fr)_auto_minmax(4rem,auto)_5rem_auto]'
          : '@[17rem]:grid-cols-[minmax(0,1fr)_auto_minmax(4rem,auto)_auto]',
      ]}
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
        class={[
          'col-start-1 row-start-2 flex min-w-0 items-center justify-self-start',
          periodic
            ? '@[24rem]:col-start-2 @[24rem]:row-start-1 @[24rem]:justify-self-center'
            : '@[17rem]:col-start-2 @[17rem]:row-start-1 @[17rem]:justify-self-center',
        ]}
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
      <div
        class={[
          'col-start-2 row-start-1 justify-self-end',
          periodic ? '@[24rem]:col-start-3' : '@[17rem]:col-start-3',
        ]}
      >
        {#if editing === 'amount' && !byAmounts}
          <div class="w-24">{@render input('amount', fr.budget.editAmount(line.name))}</div>
        {:else}
          <button
            type="button"
            data-edit="amount"
            data-empty={amount === 0 ? '' : undefined}
            class="min-h-11 w-full min-w-11 cursor-text rounded-[10px] px-1 text-right whitespace-nowrap
            hover:bg-soft sm:pointer-fine:min-h-[34px]"
            aria-label={byAmounts ? fr.line.typeShares(name) : fr.budget.editAmount(name)}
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
      {#if periodic}
        <FrequencySelect
          value={frequency}
          label={fr.budget.frequencyOf(name)}
          class="col-start-2 row-start-2 justify-self-end sm:pointer-fine:min-h-[34px]
            @[24rem]:col-start-4 @[24rem]:row-start-1 @[24rem]:justify-self-start"
          onchange={(value: Frequency) => {
            send({ frequency: value });
          }}
        />
      {/if}
      <div
        class={[
          'col-start-3 row-start-1 flex justify-end',
          periodic ? '@[24rem]:col-start-5' : '@[17rem]:col-start-4',
        ]}
      >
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
      {#if choosable || split || viewer || (frequency !== 'monthly' && amount !== 0) || (!extra && line.is_provision)}
        <div
          class={[
            'col-span-3 row-start-3 flex flex-wrap items-center gap-x-2 text-xs text-muted',
            periodic
              ? '@[24rem]:col-span-5 @[24rem]:row-start-2'
              : '@[17rem]:col-span-4 @[17rem]:row-start-2',
          ]}
        >
          {#if choosable}
            <SplitChoice value={splitMode} label={fr.line.splitFor(name)} onchoose={choose} />
          {/if}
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
          {#if frequency !== 'monthly' && amount !== 0}
            <span data-testid="monthly-equivalent">
              <span class="whitespace-nowrap">
                <Amount cents={amount} />{fr.budget.per[frequency]}{#if computed && !viewer},{/if}
              </span>
              <!-- In a member's view, a common line's monthly figure is their share, shown above. -->
              {#if computed && !viewer}
                <span class="whitespace-nowrap">
                  {fr.budget.thatIs}
                  <Amount cents={line.monthly_cents} />{fr.budget.perMonth}
                </span>
              {/if}
            </span>
          {/if}
          {#if !extra && line.is_provision}
            <span class="rounded-[4px] bg-soft px-1.5 py-0.5">{fr.budget.provision}</span>
          {/if}
        </div>
      {/if}
    </div>
    {#if editor && ownerId === null}
      {#key editor}
        <SplitEditor mode={editor} {line} {members} {save} onclose={() => void closeEditor()} />
      {/key}
    {/if}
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
  </div>
</li>
