<script lang="ts">
  import { canReorder, orderedLines, pendingLines, write } from '../../lib/budget.svelte';
  import { colorClass, iconOf, moveBox, natureOf } from '../../lib/boxes';
  import { formatPercent } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { Box, Budget } from '../../lib/types';
  import { highlight, view } from '../../lib/ui.svelte';
  import Amount from '../Amount.svelte';
  import Icon from '../Icon.svelte';
  import IconTile from '../IconTile.svelte';
  import AddLine from './AddLine.svelte';
  import LineRow from './LineRow.svelte';

  let { box, budget, onmenu }: { box: Box; budget: Budget; onmenu: () => void } = $props();

  const lit = $derived(view.highlighted.includes(box.id));
  const pending = $derived(pendingLines(box.id));
  const lines = $derived(orderedLines(box));
  const ids = $derived(lines.map((line) => line.id));
  const enabled = $derived(canReorder(box));
  let over = $state(false);
  let dragged = $state(false);
  const nature = $derived(natureOf(box.special_kind));

  const LINE = 'application/x-foyer-line';
  const BOX = 'application/x-foyer-box';

  // Drag and drop doubles the menus: a line changes box, a box changes place.
  function accepts(event: DragEvent): boolean {
    const types = event.dataTransfer?.types ?? [];
    // The line's nature travels in a type name: data is unreadable while dragging.
    return (
      types.includes(`${LINE}-${nature}`) || (types.includes(BOX) && box.special_kind === null)
    );
  }

  function ondrop(event: DragEvent) {
    over = false;
    if (!accepts(event)) return;
    event.preventDefault();
    const lineId = Number(event.dataTransfer?.getData(LINE));
    const boxId = Number(event.dataTransfer?.getData(BOX));
    if (lineId) {
      if (box.lines.some((line) => line.id === lineId)) return;
      const patch = { box_id: box.id };
      void write('PATCH', `/api/lines/${lineId}`, patch, { lineId, patch });
    } else if (boxId && boxId !== box.id) {
      void write('PUT', '/api/boxes/order', { box_ids: moveBox(budget.boxes, boxId, box.id) });
    }
  }
</script>

<section
  id="box-{box.id}"
  aria-labelledby="box-title-{box.id}"
  class={[
    'card group/box flex min-w-0 flex-col !px-4 !py-3 transition-colors',
    colorClass(box.color),
    lit && '!border-(--c)',
    over && '!border-dashed !border-accent',
    dragged && 'opacity-50',
  ]}
  ondragstart={() => (dragged = true)}
  ondragend={() => (dragged = false)}
  ondragover={(event) => {
    if (!accepts(event)) return;
    event.preventDefault();
    over = true;
  }}
  ondragleave={(event) => {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) over = false;
  }}
  {ondrop}
>
  <!-- Drag handle only: the box menu gives the same moves to the keyboard. -->
  <!-- svelte-ignore a11y_no_static_element_interactions -->
  <header
    class="flex items-center gap-2 sm:gap-3"
    draggable={box.special_kind === null}
    ondragstart={(event) => {
      event.dataTransfer?.setData(BOX, String(box.id));
    }}
  >
    <button
      type="button"
      class="flex min-h-11 min-w-11 shrink-0 cursor-pointer items-center justify-center rounded-[10px]
        text-(--c) max-sm:-mr-2 max-sm:-ml-4"
      aria-pressed={lit}
      aria-label={fr.budget.highlight(box.name)}
      onclick={() => {
        highlight([box.id]);
      }}
    >
      <span class="size-3 rounded-[3px] bg-(--c) sm:hidden"></span>
      <span class="max-sm:hidden"><IconTile icon={iconOf(box.icon)} /></span>
    </button>
    <!-- A long name keeps whole words: the total then moves under it. -->
    <div class="flex min-w-0 flex-1 flex-wrap items-center gap-x-2">
      <h3
        id="box-title-{box.id}"
        class="min-w-0 flex-1 basis-24 text-[1.0625rem] leading-snug font-semibold break-words
          hyphens-auto"
      >
        {box.name}
      </h3>
      <p
        class={['figure ml-auto text-xl', box.monthly_cents === 0 && 'text-muted']}
        data-testid="box-total"
      >
        <Amount cents={box.monthly_cents} />
      </p>
    </div>
    <button
      type="button"
      class="btn-icon -mr-3 sm:-ml-2 sm:pointer-fine:w-6 sm:pointer-fine:opacity-0
        sm:pointer-fine:group-focus-within/box:opacity-100 sm:pointer-fine:group-hover/box:opacity-100"
      aria-label={fr.budget.menu(box.name)}
      onclick={onmenu}
    >
      <Icon name="more" class="size-4" />
    </button>
  </header>

  <!-- Share of spending, drawn from the server's basis points. -->
  <svg class="mt-1 mb-2 block h-1 w-full max-sm:hidden" aria-hidden="true">
    <rect class="fill-soft" width="100%" height="4" rx="2" />
    {#if box.share_bp}
      <rect class="grow fill-(--c)" width="{box.share_bp / 100}%" height="4" rx="2" />
    {/if}
  </svg>
  {#if box.share_bp}
    <p class="sr-only">{formatPercent(box.share_bp)} {fr.budget.ofSpending}</p>
  {/if}

  {#if box.lines.length || pending.length}
    <ul>
      {#each lines as line, index (line.id)}
        <LineRow
          {line}
          {nature}
          nextId={ids[index + 1]}
          members={budget.members}
          order={{ index, ids, enabled }}
        />
      {/each}
      {#each pending as line, index (index)}
        <li class="flex min-h-11 items-center justify-between gap-2 text-muted">
          <span class="min-w-0 break-words">
            {line.name} <span class="text-xs">({fr.budget.pending})</span>
          </span>
          {#if line.amount_cents !== undefined}
            <span class="whitespace-nowrap">
              <Amount cents={line.amount_cents} />{fr.budget.per[line.frequency]}
            </span>
          {/if}
        </li>
      {/each}
    </ul>
  {:else}
    <p class="py-1 text-sm text-muted">{fr.budget.emptyBox}</p>
  {/if}
  <AddLine {box} members={budget.members} />
</section>
