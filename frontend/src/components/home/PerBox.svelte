<script lang="ts">
  import { tick } from 'svelte';
  import { colorClass } from '../../lib/boxes';
  import { formatPercent } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { followLink, PATHS } from '../../lib/router.svelte';
  import type { Budget } from '../../lib/types';
  import Amount from '../Amount.svelte';

  /** Planned spending per box; each row opens the box on the Detail page. */
  let { budget }: { budget: Budget } = $props();

  const boxes = $derived(
    budget.boxes.filter((box) => box.share_bp !== null && box.monthly_cents > 0),
  );

  async function open(event: MouseEvent, id: number) {
    followLink(event, 'detail');
    if (!event.defaultPrevented) return;
    await tick();
    document.getElementById(`detail-box-${id}`)?.scrollIntoView();
  }
</script>

{#if boxes.length}
  <ul class="mt-2">
    {#each boxes as box (box.id)}
      <li>
        <a
          href="{PATHS.detail}#detail-box-{box.id}"
          class={[
            colorClass(box.color),
            'grid min-h-11 grid-cols-[auto_minmax(0,1fr)_auto_3rem] items-center gap-x-3 gap-y-1 rounded-[10px] px-1 py-1 text-[0.9375rem] hover:bg-soft sm:grid-cols-[auto_10rem_minmax(0,1fr)_auto_3rem]',
          ]}
          onclick={(event) => void open(event, box.id)}
        >
          <span class="size-2.5 rounded-[3px] bg-(--c)"></span>
          <span class="min-w-0 break-words hyphens-auto">{box.name}</span>
          <svg
            class="h-2 w-full max-sm:col-span-3 max-sm:col-start-2 max-sm:row-start-2"
            aria-hidden="true"
          >
            <rect class="fill-soft" width="100%" height="100%" rx="4" />
            <rect
              class="grow fill-(--c)"
              width="{(box.share_bp ?? 0) / 100}%"
              height="100%"
              rx="4"
            />
          </svg>
          <span class="text-right whitespace-nowrap"><Amount cents={box.monthly_cents} /></span>
          <span class="text-right text-sm whitespace-nowrap text-muted">
            {formatPercent(box.share_bp ?? 0)}
          </span>
        </a>
      </li>
    {/each}
  </ul>
{:else}
  <p class="mt-3 text-muted">{fr.home.perBoxEmpty}</p>
{/if}
