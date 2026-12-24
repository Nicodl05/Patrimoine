<script lang="ts">
  import { onMount } from 'svelte';
  import BoxCard from '../components/budget/BoxCard.svelte';
  import Panels from '../components/budget/Panels.svelte';
  import PhoneSummary from '../components/budget/PhoneSummary.svelte';
  import RestBar from '../components/budget/RestBar.svelte';
  import SaveStatus from '../components/budget/SaveStatus.svelte';
  import Charts from '../components/charts/Charts.svelte';
  import PageHeader from '../components/PageHeader.svelte';
  import ScopeSelector from '../components/ScopeSelector.svelte';
  import SimToggle from '../components/budget/SimToggle.svelte';
  import { MediaQuery } from 'svelte/reactivity';
  import { isBlank } from '../lib/boxes';
  import { loadBudget, retry, shownBudget, store } from '../lib/budget.svelte';
  import { fr } from '../lib/i18n/fr';
  import type { BoxPanel } from '../lib/ui.svelte';

  let boxPanel = $state<BoxPanel>(null);

  const budget = $derived(shownBudget());
  const phone = new MediaQuery('max-width: 39.99rem');
  onMount(() => {
    // After signing in again, send what was waiting, then refresh.
    if (store.status === 'failed') retry();
    else void loadBudget();
  });
</script>

<PageHeader title={fr.nav.budget} intro={fr.budget.intro}>
  {#snippet status()}<SaveStatus />{/snippet}
</PageHeader>

<div class="flex flex-wrap items-start justify-between gap-x-4">
  <ScopeSelector onchange={() => void loadBudget()} />
  <SimToggle />
</div>

{#if !budget}
  {#if store.loadFailed}
    <div class="card" role="alert">
      <p>{fr.save.loadFailed}</p>
      <button type="button" class="btn-secondary mt-3" onclick={() => void loadBudget()}>
        {fr.save.retry}
      </button>
    </div>
  {:else}
    <p class="text-muted" role="status">{fr.login.loading}</p>
  {/if}
{:else}
  {#if isBlank(budget)}
    <p class="card mb-4 !py-3 text-sm">
      <strong class="font-semibold">{fr.budget.blankTitle}.</strong>
      <span class="text-muted">{fr.budget.blankBody}</span>
    </p>
  {/if}
  <div
    class="grid grid-cols-1 items-start gap-4 lg:max-xl:gap-3 lg:grid-cols-[minmax(0,1fr)_15rem] xl:grid-cols-[minmax(0,1fr)_23.25rem]"
  >
    {#if phone.current}
      <PhoneSummary {budget} />
    {:else}
      <aside
        aria-label={fr.charts.title}
        class="grid min-w-0 items-start gap-4 sm:max-lg:grid-cols-2 lg:sticky lg:top-[calc(var(--sim-h,0px)+1rem)] lg:col-start-2
          lg:row-start-1 lg:max-h-[calc(100dvh-var(--bar-h)-var(--sim-h,0px)-2rem)] lg:overflow-y-auto"
      >
        <Charts {budget} />
      </aside>
    {/if}

    <div class="min-w-0 lg:col-start-1 lg:row-start-1">
      <h2 class="sr-only">{fr.budget.boxes}</h2>
      <div class="grid grid-cols-1 gap-4 lg:max-xl:gap-3 sm:grid-cols-2 3xl:grid-cols-3">
        {#each budget.boxes as box (box.id)}
          <BoxCard {box} {budget} onmenu={() => (boxPanel = box.id)} />
        {/each}
        <button
          type="button"
          class="flex min-h-32 cursor-pointer items-center justify-center rounded-[18px] border
            border-dashed border-line text-muted transition-colors hover:bg-soft hover:text-text"
          onclick={() => (boxPanel = 'new')}
        >
          + {fr.budget.newBox}
        </button>
      </div>
    </div>
  </div>

  {#if !phone.current}<RestBar {budget} />{/if}
  <Panels {budget} bind:boxPanel />
{/if}
