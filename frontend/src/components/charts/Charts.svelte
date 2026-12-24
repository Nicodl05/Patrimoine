<script lang="ts">
  import { scope as view_of } from '../../lib/scope.svelte';
  import { MediaQuery } from 'svelte/reactivity';
  import { fr } from '../../lib/i18n/fr';
  import Icon from '../Icon.svelte';
  import type { Budget } from '../../lib/types';
  import { highlight, view } from '../../lib/ui.svelte';
  import Donut from './Donut.svelte';
  import LargestLines from './LargestLines.svelte';

  let { budget, totalId }: { budget: Budget; totalId?: string } = $props();

  // Index in budget.pies: household, common, then one per member.
  let scope = $state(0);
  // A member's view has a single pie worth showing: the first, already theirs.
  const data = $derived((view_of.member === null && budget.pies[scope]) || budget.pies[0]);
  const wide = new MediaQuery('min-width: 64.0625rem');

  function scopeName(index: number): string {
    const pie = budget.pies[index];
    if (pie?.scope === 'common') return fr.charts.common;
    const member = budget.members.find((item) => item.id === pie?.member_id);
    return member?.name ?? fr.charts.household;
  }

  // From a chart: light the boxes up and bring the first one into view.
  function pick(boxIds: number[]) {
    highlight(boxIds);
    const first = view.highlighted[0];
    if (first === undefined) return;
    document.getElementById(`box-${first}`)?.scrollIntoView({ block: 'nearest' });
  }
</script>

<section class="card min-w-0">
  <h2 class="card-title">{fr.charts.split}</h2>
  {#if view_of.member === null}
    <fieldset class="mt-2">
      <legend class="sr-only">{fr.charts.scope}</legend>
      <div class="flex flex-wrap gap-1">
        {#each budget.pies as pie, index (`${pie.scope}-${pie.member_id}`)}
          <label class="choice !rounded-[10px] !px-3 text-sm break-all sm:pointer-fine:!min-h-9">
            <input type="radio" class="cover" value={index} bind:group={scope} />
            {scopeName(index)}
          </label>
        {/each}
      </div>
    </fieldset>
  {/if}
  <div class="mt-4">
    {#if data}<Donut {data} {totalId} onpick={pick} />{/if}
  </div>
</section>

{#if budget.largest_lines.some((line) => line.monthly_cents > 0)}
  <details class="group card min-w-0" open={wide.current}>
    <summary
      class="card-title flex min-h-11 cursor-pointer list-none items-center justify-between gap-2"
    >
      {fr.charts.largest}
      <Icon name="down" class="size-5 shrink-0 text-muted group-open:rotate-180" />
    </summary>
    <div class="mt-1"><LargestLines {budget} onpick={pick} /></div>
  </details>
{/if}
