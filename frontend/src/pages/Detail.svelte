<script lang="ts">
  import { onMount } from 'svelte';
  import Amount from '../components/Amount.svelte';
  import Panels from '../components/budget/Panels.svelte';
  import SaveStatus from '../components/budget/SaveStatus.svelte';
  import BoxDetail from '../components/detail/BoxDetail.svelte';
  import PageHeader from '../components/PageHeader.svelte';
  import ScopeSelector from '../components/ScopeSelector.svelte';
  import SimToggle from '../components/budget/SimToggle.svelte';
  import { colorClass } from '../lib/boxes';
  import { loadBudget, retry, shownBudget, store } from '../lib/budget.svelte';
  import { fr } from '../lib/i18n/fr';
  import type { BoxPanel } from '../lib/ui.svelte';

  const budget = $derived(shownBudget());
  let boxPanel = $state<BoxPanel>(null);

  onMount(() => {
    if (store.status === 'failed') retry();
    else void loadBudget();
  });
</script>

<PageHeader title={fr.nav.detail} intro={fr.detail.intro}>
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
  <div class="lg:grid lg:grid-cols-[minmax(0,1fr)_14rem] lg:items-start lg:gap-4">
    <!-- A scrolling strip on narrow screens, a side list on desktop. -->
    <nav
      aria-label={fr.detail.nav}
      class="sticky top-(--sim-h,0px) z-10 -mx-4 bg-bg px-4 py-2 sm:-mx-6 sm:px-6 lg:top-[calc(var(--sim-h,0px)+1rem)] lg:col-start-2
        lg:row-start-1 lg:m-0 lg:max-h-[calc(100dvh-2rem)] lg:overflow-y-auto lg:p-0"
    >
      <ul class="flex gap-2 overflow-x-auto p-1 lg:flex-col lg:gap-1 lg:overflow-visible">
        {#each budget.boxes as box (box.id)}
          <li class="shrink-0">
            <a
              href="#detail-box-{box.id}"
              class={[
                colorClass(box.color),
                'flex min-h-11 items-center gap-2 rounded-xl border border-line bg-card px-3 text-sm whitespace-nowrap hover:bg-soft lg:whitespace-normal',
              ]}
            >
              <span class="size-2.5 shrink-0 rounded-[3px] bg-(--c)"></span>
              <span class="min-w-0 flex-1 break-words">{box.name}</span>
              <span class="whitespace-nowrap text-muted max-lg:hidden">
                <Amount cents={box.monthly_cents} />
              </span>
            </a>
          </li>
        {/each}
      </ul>
    </nav>
    <div class="grid min-w-0 gap-4 lg:col-start-1 lg:row-start-1">
      {#each budget.boxes as box (box.id)}
        <BoxDetail {box} {budget} onmenu={() => (boxPanel = box.id)} />
      {/each}
    </div>
  </div>
  <Panels {budget} bind:boxPanel />
{/if}
