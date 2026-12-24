<script lang="ts">
  import { tick, untrack } from 'svelte';
  import { write } from '../../lib/budget.svelte';
  import {
    BOX_COLORS,
    BOX_ICONS,
    colorClass,
    colorOf,
    iconOf,
    moveBox,
    natureOf,
  } from '../../lib/boxes';
  import { fr } from '../../lib/i18n/fr';
  import type { Box, Budget } from '../../lib/types';
  import { remove, view } from '../../lib/ui.svelte';
  import Icon from '../Icon.svelte';
  import SaveStatus from './SaveStatus.svelte';

  /** Content of the panel: `box` null creates a new one. */
  let { box, budget, onclose }: { box: Box | null; budget: Budget; onclose: () => void } = $props();

  // The form starts from the box as it was when the panel opened.
  const initial = untrack(() => box);
  let step = $state<'menu' | 'form' | 'delete'>(initial ? 'menu' : 'form');
  let name = $state(initial?.name ?? '');
  let icon = $state<string>(iconOf(initial?.icon ?? 'other'));
  let color = $state<string>(colorOf(initial?.color ?? 'blue'));
  let lines = $state<'move' | 'delete'>('move');
  let error = $state('');
  let busy = $state(false);
  let nameInput = $state<HTMLInputElement>();

  const ordinary = $derived(budget.boxes.filter((item) => item.special_kind === null));
  const place = $derived(ordinary.findIndex((item) => item.id === box?.id));
  // Its lines can only go to a box of the same nature.
  const targets = $derived(
    budget.boxes.filter(
      (item) =>
        item.id !== box?.id && natureOf(item.special_kind) === natureOf(box?.special_kind ?? null),
    ),
  );
  let target = $state(
    untrack(() => targets.find((item) => item.name === 'Autres')?.id ?? targets[0]?.id ?? 0),
  );

  // The dialog focuses its close button first: move on to the name.
  $effect(() => {
    if (nameInput) void tick().then(() => nameInput?.focus());
  });

  async function save(event: SubmitEvent) {
    event.preventDefault();
    if (!name.trim()) {
      error = fr.budget.nameRequired;
      return;
    }
    if (busy) return;
    busy = true;
    const body = { name: name.trim(), icon, color };
    const result = box
      ? await write('PATCH', `/api/boxes/${box.id}`, body)
      : await write('POST', '/api/boxes', body);
    busy = false;
    if (!result.ok) {
      error = result.message;
      return;
    }
    onclose();
    // A new box asks for its first line at once.
    if (!initial && result.id !== null) {
      await tick();
      view.addingIn = result.id;
    }
  }

  async function duplicate() {
    if (!box) return;
    const result = await write('POST', `/api/boxes/${box.id}/duplicate`);
    if (result.ok) onclose();
  }

  function move(delta: -1 | 1) {
    const other = ordinary[place + delta];
    if (box && other) {
      void write('PUT', '/api/boxes/order', { box_ids: moveBox(budget.boxes, box.id, other.id) });
    }
  }

  async function destroy() {
    if (!box) return;
    const { id, name: label, lines: content } = box;
    const query = !content.length
      ? ''
      : lines === 'move'
        ? `?lines=move&target_box_id=${target}`
        : '?lines=delete';
    onclose();
    await remove(`/api/boxes/${id}${query}`, `/api/boxes/${id}/restore`, fr.box.removed(label));
  }

  const MENU_ITEM =
    'flex min-h-12 w-full cursor-pointer items-center gap-3 rounded-xl px-2 text-left ' +
    'hover:bg-soft disabled:cursor-default disabled:opacity-40';
</script>

<div class="mt-2"><SaveStatus /></div>

{#if step === 'menu' && box}
  <ul class="mt-2">
    <li>
      <button type="button" class={MENU_ITEM} onclick={() => (step = 'form')}>
        <Icon name="edit" />{fr.box.edit}
      </button>
    </li>
    {#if box.special_kind === null}
      <li>
        <button type="button" class={MENU_ITEM} onclick={() => void duplicate()}>
          <Icon name="copy" />{fr.box.duplicate}
        </button>
      </li>
      <li>
        <button
          type="button"
          class={MENU_ITEM}
          disabled={place <= 0}
          onclick={() => {
            move(-1);
          }}
        >
          <Icon name="up" />{fr.box.moveBefore}
        </button>
      </li>
      <li>
        <button
          type="button"
          class={MENU_ITEM}
          disabled={place >= ordinary.length - 1}
          onclick={() => {
            move(1);
          }}
        >
          <Icon name="down" />{fr.box.moveAfter}
        </button>
      </li>
      <li>
        <button
          type="button"
          class="{MENU_ITEM} text-bad"
          onclick={() => {
            if (box.lines.length) step = 'delete';
            else void destroy();
          }}
        >
          <Icon name="trash" />{fr.box.remove}
        </button>
      </li>
    {/if}
  </ul>
{:else if step === 'form'}
  <form class="mt-2 grid gap-4" onsubmit={save} novalidate>
    <label class="grid gap-1 text-sm text-muted">
      {fr.box.name}
      <input
        class="field"
        bind:this={nameInput}
        bind:value={name}
        maxlength="50"
        autocomplete="off"
        enterkeyhint="done"
      />
    </label>
    <fieldset class={colorClass(color)}>
      <legend class="mb-2 text-sm text-muted">{fr.box.icon}</legend>
      <div class="grid grid-cols-5 gap-2">
        {#each BOX_ICONS as key (key)}
          <label class="choice !px-0 has-checked:!border-(--c) has-checked:text-(--c)">
            <input type="radio" class="cover" value={key} bind:group={icon} />
            <Icon name={key} />
            <span class="sr-only">{fr.box.icons[key]}</span>
          </label>
        {/each}
      </div>
    </fieldset>
    <fieldset>
      <legend class="mb-2 text-sm text-muted">{fr.box.color}</legend>
      <div class="grid grid-cols-4 justify-items-center gap-2">
        {#each BOX_COLORS as key (key)}
          <label
            class="{colorClass(
              key,
            )} relative flex size-11 cursor-pointer items-center justify-center
              rounded-xl border-2 border-transparent has-checked:border-text has-focus-visible:outline-2
              has-focus-visible:outline-accent"
          >
            <input type="radio" class="cover" value={key} bind:group={color} />
            <span class="flex size-8 items-center justify-center rounded-[10px] bg-(--c) text-card">
              {#if color === key}<Icon name="check" class="size-5" />{/if}
            </span>
            <span class="sr-only">{fr.box.colors[key]}</span>
          </label>
        {/each}
      </div>
    </fieldset>
    {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
    <button type="submit" class="btn-primary" disabled={busy}>
      {initial ? fr.box.save : fr.box.create}
    </button>
  </form>
{:else if box}
  <fieldset class="mt-2 grid gap-2">
    <legend class="mb-2">{fr.box.hasLines}</legend>
    <label class="choice !justify-start">
      <input type="radio" class="size-4 accent-accent" value="move" bind:group={lines} />
      {fr.box.moveLines}
    </label>
    {#if lines === 'move'}
      <label class="grid gap-1 text-sm text-muted">
        {fr.box.target}
        <select class="field" bind:value={target}>
          {#each targets as item (item.id)}<option value={item.id}>{item.name}</option>{/each}
        </select>
      </label>
    {/if}
    <label class="choice !justify-start">
      <input type="radio" class="size-4 accent-accent" value="delete" bind:group={lines} />
      {fr.box.deleteLines}
    </label>
  </fieldset>
  <div class="mt-4 flex justify-end gap-2">
    <button type="button" class="btn-secondary" onclick={() => (step = 'menu')}>
      {fr.budget.cancel}
    </button>
    <button type="button" class="btn-primary" onclick={() => void destroy()}>
      {fr.box.confirmDelete}
    </button>
  </div>
{/if}
