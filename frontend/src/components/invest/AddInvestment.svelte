<script lang="ts">
  import { tick } from 'svelte';
  import { add, type Choice } from '../../lib/i18n/add';
  import { typeTone } from '../../lib/invest';
  import type { Member, RepaymentOption } from '../../lib/types';
  import LoanSheet from '../wealth/LoanSheet.svelte';
  import NewInvestment from './NewInvestment.svelte';

  /** The type first, then a short form for it. */
  let {
    members,
    options,
    oncreated,
  }: {
    members: Member[];
    options: RepaymentOption[];
    oncreated: (id: number | null, choice: Choice) => void;
  } = $props();

  const id = $props.id();
  let chosen = $state<Choice | null>(null);
  let list = $state<HTMLElement>();

  async function back() {
    chosen = null;
    await tick();
    list?.querySelector('button')?.focus();
  }
</script>

{#if chosen}
  <button type="button" class="btn-quiet text-sm underline" onclick={() => void back()}>
    {add.back}
  </button>
  <h3 class="card-title">{chosen.label}</h3>
  {#if chosen.type === 'loan'}
    <LoanSheet
      loan={null}
      {members}
      {options}
      onclose={(created: number | null) => {
        if (chosen) oncreated(created, chosen);
      }}
    />
  {:else}
    <NewInvestment
      {members}
      choice={{ ...chosen, type: chosen.type }}
      onclose={(created: number | null) => {
        if (chosen) oncreated(created, chosen);
      }}
    />
  {/if}
{:else}
  <p class="mt-1 text-muted">{add.pick}</p>
  <div class="mt-3 grid gap-4" bind:this={list}>
    {#each add.groups as group, index (group.title)}
      <div role="group" aria-labelledby="{id}-{index}">
        <h3 id="{id}-{index}" class="mb-2 text-sm text-muted">{group.title}</h3>
        <div class="grid grid-cols-2 gap-2">
          {#each group.choices as item (item.label)}
            <button
              type="button"
              class="btn-secondary justify-start !px-3 text-left text-sm {typeTone(item.type)}"
              onclick={() => (chosen = item)}
            >
              <span class="size-2.5 shrink-0 rounded-[3px] bg-(--c)" aria-hidden="true"></span>
              {item.label}
            </button>
          {/each}
        </div>
      </div>
    {/each}
  </div>
{/if}
