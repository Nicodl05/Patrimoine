<script lang="ts">
  import { formatPercent } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { amountText } from '../../lib/money.svelte';
  import { spaced, squarify, type Rect } from '../../lib/treemap';
  import type { WealthClass, WealthClassSummary } from '../../lib/types';
  import { WEALTH_TONES } from '../../lib/wealth';

  /** Assets only: the loan is never a tile. */
  let {
    classes,
    selected,
    onpick,
  }: {
    classes: WealthClassSummary[];
    selected: WealthClass;
    onpick: (wealthClass: WealthClass) => void;
  } = $props();

  const GAP = 4;
  let width = $state(0);
  let height = $state(0);

  const assets = $derived(
    classes.filter((item) => item.wealth_class !== 'loan' && item.value_cents > 0),
  );
  const rects = $derived(
    spaced(
      squarify(
        assets.map((item) => item.value_cents),
        width + GAP,
        height + GAP,
      ),
      GAP,
    ),
  );

  /** What fits in a tile; text widths are estimated from the font size. */
  function content(item: WealthClassSummary, rect: Rect) {
    const large = rect.width >= 220 && rect.height >= 120;
    const small = rect.width < 110 || rect.height < 110;
    const pad = large ? 18 : small ? 11 : 18;
    const labelSize = small ? 13 : 16;
    const valueSize = large ? 32 : small ? 14 : 16;
    const share = formatPercent(item.share_bp ?? 0);
    const label = `${fr.wealth.classes[item.wealth_class]} · ${share}`;
    const value = amountText(item.value_cents);
    const needed =
      Math.max(label.length * labelSize * 0.52, value.length * valueSize * 0.56) + pad * 1.5;
    const full = rect.width >= needed && rect.height >= 64;
    return {
      pad,
      labelSize,
      valueSize,
      share,
      label,
      value,
      full,
      short: !full && rect.width >= 48 && rect.height >= 30,
    };
  }

  function onkeydown(event: KeyboardEvent, wealthClass: WealthClass) {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    onpick(wealthClass);
  }
</script>

<div
  class="h-[260px] min-w-0 sm:h-[320px] lg:h-[440px]"
  bind:clientWidth={width}
  bind:clientHeight={height}
>
  <svg
    class="block size-full"
    viewBox="0 0 {width || 1} {height || 1}"
    role="group"
    aria-label={fr.wealth.mapLabel}
  >
    {#each assets as item, index (item.wealth_class)}
      {const rect = $derived(rects[index])}
      {#if rect}
        {const shown = $derived(content(item, rect))}
        <svg
          class={['tile', WEALTH_TONES[item.wealth_class]]}
          x={rect.x}
          y={rect.y}
          width={rect.width}
          height={rect.height}
          role="button"
          tabindex="0"
          aria-pressed={selected === item.wealth_class}
          aria-label="{fr.wealth.classes[item.wealth_class]}, {shown.value}, {fr.wealth.ofAssets(
            shown.share,
          )}"
          data-testid="tile-{item.wealth_class}"
          onclick={() => {
            onpick(item.wealth_class);
          }}
          onkeydown={(event) => {
            onkeydown(event, item.wealth_class);
          }}
        >
          <rect width="100%" height="100%" rx="6" class="fill-(--c)" />
          <rect
            x="0.5"
            y="0.5"
            width={Math.max(0, rect.width - 1)}
            height={Math.max(0, rect.height - 1)}
            rx="6"
            class="fill-none stroke-(--m)"
          />
          <g class="ring fill-none" stroke-width="2">
            <rect
              x="1"
              y="1"
              width={Math.max(0, rect.width - 2)}
              height={Math.max(0, rect.height - 2)}
              rx="5"
              class="stroke-text"
            />
            <rect
              x="3"
              y="3"
              width={Math.max(0, rect.width - 6)}
              height={Math.max(0, rect.height - 6)}
              rx="3"
              class="stroke-bg"
            />
          </g>
          <rect
            x="6"
            y="6"
            width={Math.max(0, rect.width - 12)}
            height={Math.max(0, rect.height - 12)}
            rx="3"
            class="focus fill-none"
            stroke-width="3"
          />
          <g class="fill-(--ink-on-class)" aria-hidden="true">
            {#if shown.full}
              <text
                x={shown.pad}
                y={rect.height - shown.pad - shown.valueSize - 6}
                font-size={shown.labelSize}
              >
                {shown.label}
              </text>
              <text
                x={shown.pad}
                y={rect.height - shown.pad}
                font-size={shown.valueSize}
                font-weight="700"
              >
                {shown.value}
              </text>
            {:else if shown.short}
              <text x="8" y={rect.height - 9} font-size="13">{shown.share}</text>
            {/if}
          </g>
        </svg>
      {/if}
    {/each}
  </svg>
</div>
