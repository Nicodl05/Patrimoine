<script lang="ts">
  import { onMount } from 'svelte';
  import { store } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { sorting } from '../../lib/sort.svelte';
  import type { Budget } from '../../lib/types';
  import { closeEdits, view, type BoxPanel } from '../../lib/ui.svelte';
  import BottomSheet from '../BottomSheet.svelte';
  import BoxSheet from './BoxSheet.svelte';
  import LineSheet from './LineSheet.svelte';
  import UndoToast from './UndoToast.svelte';

  /** Editing panels shared by the Budget and Detail pages. */
  let { budget, boxPanel = $bindable() }: { budget: Budget; boxPanel: BoxPanel } = $props();

  const panelBox = $derived(budget.boxes.find((box) => box.id === boxPanel) ?? null);
  const panelOpen = $derived(boxPanel === 'new' || panelBox !== null);
  const detailed = $derived(
    budget.boxes.flatMap((box) => box.lines).find((line) => line.id === view.detailsOf),
  );

  onMount(() => closeEdits);
</script>

<svelte:window
  onbeforeunload={(event: BeforeUnloadEvent) => {
    if (store.status === 'saving' || store.status === 'failed') event.preventDefault();
  }}
/>

<UndoToast />

<p class="sr-only" aria-live="polite" data-testid="sort-announcement">{sorting.announcement}</p>

<BottomSheet
  bind:open={() => panelOpen, (open) => !open && (boxPanel = null)}
  title={panelBox?.name ?? fr.box.createTitle}
>
  {#if panelOpen}
    {#key boxPanel}
      <BoxSheet box={panelBox} {budget} onclose={() => (boxPanel = null)} />
    {/key}
  {/if}
</BottomSheet>

<BottomSheet
  bind:open={() => detailed !== undefined, (open) => !open && (view.detailsOf = null)}
  title={fr.line.title}
>
  {#if detailed}
    {#key detailed.id}
      <LineSheet line={detailed} {budget} onclose={() => (view.detailsOf = null)} />
    {/key}
  {/if}
</BottomSheet>
