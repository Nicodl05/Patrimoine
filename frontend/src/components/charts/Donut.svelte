<script lang="ts">
  import { arc, pie, type Sector } from 'd3-shape';
  import { colorClass } from '../../lib/boxes';
  import { formatPercent } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { Pie, Slice } from '../../lib/types';
  import { view } from '../../lib/ui.svelte';
  import Amount from '../Amount.svelte';

  /** `mini`: the ring alone, as a decoration beside figures shown in text. */
  let {
    data,
    onpick,
    mini = false,
    totalId = 'donut-total',
    label: centre = fr.charts.total,
    selected = view.highlighted,
    toneOf,
    emptyTitle = fr.charts.emptyTitle,
    emptyBody = fr.charts.empty,
  }: {
    data: Pie;
    onpick: (boxIds: number[]) => void;
    mini?: boolean;
    totalId?: string;
    /** Text above the total. */
    label?: string;
    /** Lit slices; the Budget highlight unless said otherwise. */
    selected?: number[];
    /** Colour class of a slice, for data that are not boxes. */
    toneOf?: (slice: Slice) => string;
    emptyTitle?: string;
    emptyBody?: string;
  } = $props();

  const layout = pie<Slice>()
    .value((slice) => Math.max(slice.amount_cents, data.total_cents / 50)) // geometry only: tiny slices stay hoverable
    .sort(null);
  const shape = arc<Sector<Slice>>().innerRadius(80).outerRadius(96);
  const litShape = arc<Sector<Slice>>().innerRadius(76).outerRadius(104);

  const slices = $derived(data.slices.filter((slice) => slice.amount_cents > 0));
  // 3px between slices at the drawn size.
  const sectors = $derived(layout.padAngle(slices.length > 1 ? (mini ? 0.045 : 0.025) : 0)(slices));
  const isLit = (slice: Slice) => slice.box_ids.some((id) => selected.includes(id));
  const lit = $derived(slices.filter(isLit));
  const picked = $derived(lit.length && lit[0]?.box_ids ? lit[0] : null);
  const tone = (slice: Slice) => toneOf?.(slice) ?? colorClass(slice.color);
</script>

{#snippet ring()}
  <svg viewBox="-106 -106 212 212" aria-hidden="true" class="rise block w-full">
    {#if slices.length === 0}
      <circle class="stroke-soft" r="88" fill="none" stroke-width="16" />
    {/if}
    {#each sectors as sector (sector.data.box_id)}
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
      <path
        d={(isLit(sector.data) ? litShape : shape)(sector)}
        class={[tone(sector.data), 'cursor-pointer fill-(--c)']}
        data-slice={mini ? undefined : sector.data.name}
        onclick={() => {
          onpick(sector.data.box_ids);
        }}
      >
        <title>{sector.data.name} : {formatPercent(sector.data.share_bp)}</title>
      </path>
    {/each}
  </svg>
{/snippet}

{#if mini}
  {@render ring()}
{:else if slices.length === 0}
  <div class="py-3 text-center" data-testid="donut-empty">
    <p class="font-semibold">{emptyTitle}</p>
    <p class="mt-1 text-sm text-muted">{emptyBody}</p>
  </div>
{:else}
  <!-- Ring and legend share a row only where the legend keeps room for its words. -->
  <div class="@container">
    <div class="flex flex-col items-center gap-5 @[31rem]:flex-row lg:flex-col">
      <div class="relative w-52 shrink-0">
        <!-- The legend gives the same actions to keyboard and screen readers. -->
        {@render ring()}
        <p
          class="pointer-events-none absolute inset-0 flex flex-col items-center justify-center px-8 text-center"
          aria-live="polite"
        >
          <span class="line-clamp-2 text-sm break-words text-muted">
            {picked ? picked.name : centre}
          </span>
          <span class="figure text-2xl" data-testid={picked ? 'donut-picked' : totalId}>
            <Amount cents={picked ? picked.amount_cents : data.total_cents} />
          </span>
        </p>
      </div>
      <ul class="w-full min-w-0 flex-1">
        {#each slices as slice (slice.box_id)}
          <li>
            <button
              type="button"
              class={[
                tone(slice),
                'flex min-h-11 w-full cursor-pointer items-center gap-2 rounded-[10px] px-1 text-left text-sm hover:bg-soft sm:pointer-fine:min-h-[30px]',
                isLit(slice) && 'bg-soft font-semibold',
              ]}
              aria-pressed={isLit(slice)}
              onclick={() => {
                onpick(slice.box_ids);
              }}
            >
              <span class="size-2.5 shrink-0 rounded-[3px] bg-(--c)"></span>
              <span class="min-w-0 flex-1 break-words hyphens-auto">{slice.name}</span>
              <span
                class="flex shrink-0 gap-2 lg:max-xl:flex-col-reverse lg:max-xl:items-end lg:max-xl:gap-0"
              >
                <span class="w-10 text-right whitespace-nowrap text-muted">
                  {formatPercent(slice.share_bp)}
                </span>
                <span class="min-w-16 text-right whitespace-nowrap">
                  <Amount cents={slice.amount_cents} />
                </span>
              </span>
            </button>
          </li>
        {/each}
      </ul>
    </div>
  </div>
{/if}
