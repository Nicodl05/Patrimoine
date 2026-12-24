<script lang="ts">
  import { formatPercent } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { amountText } from '../../lib/money.svelte';
  import { spaced, squarifyReadable, type Rect } from '../../lib/treemap';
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
  // Rough width of a text, from the font size.
  const textWidth = (text: string, size: number) => text.length * size * 0.54;
  const caption = (item: WealthClassSummary) =>
    `${fr.wealth.classes[item.wealth_class]} · ${formatPercent(item.share_bp ?? 0)}`;

  // No tile may be too small for its name, share and amount.
  const minWidth = $derived(
    Math.max(
      80,
      ...assets.map(
        (item) =>
          16 +
          Math.max(
            textWidth(fr.wealth.classes[item.wealth_class], 13),
            // Name and share on one line, unless the name is very long.
            width < 600 ? 0 : Math.min(112, textWidth(caption(item), 13)),
            textWidth(amountText(item.value_cents), 13),
          ),
      ),
    ),
  );
  const rects = $derived(
    spaced(
      squarifyReadable(
        assets.map((item) => item.value_cents),
        width + GAP,
        height + GAP,
        minWidth + GAP,
        68 + GAP,
      ),
      GAP,
    ),
  );

  /** Lines of a tile, from the bottom up: amount, then share and name, on one line if wide. */
  function content(item: WealthClassSummary, rect: Rect) {
    const large = rect.width >= 220 && rect.height >= 120;
    const roomy = rect.width >= 110 && rect.height >= 90;
    const pad = large ? 18 : roomy ? 14 : 8;
    const labelSize = large ? 16 : 13;
    const value = amountText(item.value_cents);
    const valueSize = large ? 32 : roomy ? 16 : 13;
    const name = fr.wealth.classes[item.wealth_class];
    const share = formatPercent(item.share_bp ?? 0);
    const joined = caption(item);
    // On a phone a label never takes a third line: the share, listed below the map, gives way.
    const stacked = width < 600 ? [name] : [name, share];
    const labels = textWidth(joined, labelSize) + pad * 2 <= rect.width ? [joined] : stacked;
    return { pad, labelSize, valueSize, share, value, labels };
  }

  function onkeydown(event: KeyboardEvent, wealthClass: WealthClass) {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    onpick(wealthClass);
  }
</script>

<div class="h-[320px] min-w-0 lg:h-[440px]" bind:clientWidth={width} bind:clientHeight={height}>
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
            {#each shown.labels as label, line (line)}
              <text
                x={shown.pad}
                y={rect.height -
                  shown.pad -
                  shown.valueSize -
                  5 -
                  (shown.labels.length - 1 - line) * (shown.labelSize + 3)}
                font-size={shown.labelSize}
              >
                {label}
              </text>
            {/each}
            <text
              x={shown.pad}
              y={rect.height - shown.pad}
              font-size={shown.valueSize}
              font-weight="700"
            >
              {shown.value}
            </text>
          </g>
        </svg>
      {/if}
    {/each}
  </svg>
</div>
