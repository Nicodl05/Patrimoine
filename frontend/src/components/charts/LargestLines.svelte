<script lang="ts">
  import { scaleLinear } from 'd3-scale';
  import { colorClass } from '../../lib/boxes';
  import type { Budget } from '../../lib/types';
  import { view } from '../../lib/ui.svelte';
  import Amount from '../Amount.svelte';

  let { budget, onpick }: { budget: Budget; onpick: (boxIds: number[]) => void } = $props();

  const lines = $derived(budget.largest_lines.filter((line) => line.monthly_cents > 0));

  // Percentages of the track; the longest line fills it.
  const scale = $derived(
    scaleLinear()
      .domain([0, Math.max(1, ...budget.largest_lines.map((line) => line.monthly_cents))])
      .range([0, 100]),
  );
</script>

<ol>
  {#each lines as line (line.line_id)}
    {const box = $derived(budget.boxes.find((item) => item.id === line.box_id))}
    {const lit = $derived(view.highlighted.includes(line.box_id))}
    <li>
      <button
        type="button"
        class={[
          colorClass(box?.color ?? null),
          'block min-h-11 w-full cursor-pointer rounded-lg px-2 py-1 text-left text-sm hover:bg-soft',
          lit && 'bg-soft font-semibold',
          view.highlighted.length > 0 && !lit && 'opacity-60',
        ]}
        aria-pressed={lit}
        onclick={() => {
          onpick([line.box_id]);
        }}
      >
        <span class="flex justify-between gap-2">
          <span class="min-w-0 break-words">{line.name}</span>
          <span class="whitespace-nowrap"><Amount cents={line.monthly_cents} /></span>
        </span>
        <svg class="mt-1.5 block h-1 w-full" aria-hidden="true">
          <rect class="fill-soft" width="100%" height="4" rx="2" />
          <rect class="grow fill-(--c)" width="{scale(line.monthly_cents)}%" height="4" rx="2" />
        </svg>
      </button>
    </li>
  {/each}
</ol>
