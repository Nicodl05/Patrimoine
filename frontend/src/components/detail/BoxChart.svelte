<script lang="ts">
  import { scaleLinear } from 'd3-scale';
  import { fr } from '../../lib/i18n/fr';
  import type { Box } from '../../lib/types';
  import Amount from '../Amount.svelte';

  /** The largest lines of a box, largest first; the colour comes from the box class. */
  let { box }: { box: Box } = $props();

  const lines = $derived(
    box.lines
      .filter((line) => line.monthly_cents > 0)
      .sort((a, b) => b.monthly_cents - a.monthly_cents)
      .slice(0, 5),
  );
  // Percentages of the track; the longest line fills it.
  const scale = $derived(
    scaleLinear()
      .domain([0, Math.max(1, lines[0]?.monthly_cents ?? 0)])
      .range([0, 100]),
  );
</script>

{#if lines.length}
  <figure class="min-w-0" aria-label={fr.detail.largest(box.name)}>
    <figcaption class="mb-2 text-sm text-muted">{fr.detail.chart}</figcaption>
    <ol class="grid gap-3 text-sm">
      {#each lines as line (line.id)}
        <li>
          <span class="flex justify-between gap-2">
            <span class="min-w-0 break-words">{line.name}</span>
            <span class="whitespace-nowrap"><Amount cents={line.monthly_cents} /></span>
          </span>
          <svg class="mt-1.5 block h-1 w-full" aria-hidden="true">
            <rect class="fill-soft" width="100%" height="4" rx="2" />
            <rect class="grow fill-(--c)" width="{scale(line.monthly_cents)}%" height="4" rx="2" />
          </svg>
        </li>
      {/each}
    </ol>
  </figure>
{/if}
