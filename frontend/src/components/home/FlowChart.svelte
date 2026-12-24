<script lang="ts">
  import { scaleLinear } from 'd3-scale';
  import { area, curveBumpX } from 'd3-shape';
  import { colorClass } from '../../lib/boxes';
  import { fr } from '../../lib/i18n/fr';
  import { LEVEL_FILL } from '../../lib/remainder';
  import { amountText } from '../../lib/money.svelte';
  import type { Budget } from '../../lib/types';

  /** From each income to the total, then boxes, savings and remainder (charter §4). */
  let { budget }: { budget: Budget } = $props();

  let width = $state(720);

  interface Node {
    key: string;
    name: string;
    cents: number;
    color: string;
  }
  interface Point {
    x: number;
    top: number;
    bottom: number;
  }

  const TOP = 28;
  const LINE = 15;
  const ribbon = area<Point>()
    .x((point) => point.x)
    .y0((point) => point.top)
    .y1((point) => point.bottom)
    .curve(curveBumpX);

  // Labels are never cut: long names take several lines.
  function wrap(text: string, chars: number): string[] {
    const lines: string[] = [];
    for (const word of text.split(' ')) {
      const last = lines.at(-1);
      if (last !== undefined && `${last} ${word}`.length <= chars)
        lines[lines.length - 1] = `${last} ${word}`;
      else
        for (let start = 0; start < word.length; start += chars)
          lines.push(word.slice(start, start + chars));
    }
    return lines;
  }

  const household = $derived(budget.household);
  const sources = $derived<Node[]>(
    budget.member_totals
      .filter((totals) => totals.income_cents > 0)
      .map((totals) => ({
        key: `member-${totals.member_id}`,
        name: budget.members.find((member) => member.id === totals.member_id)?.name ?? '',
        cents: totals.income_cents,
        color: 'c-accent',
      })),
  );
  const targets = $derived<Node[]>([
    ...budget.boxes
      .filter((box) => box.special_kind !== 'income' && box.monthly_cents > 0)
      .map((box) => ({
        key: `box-${box.id}`,
        name: box.name,
        cents: box.monthly_cents,
        color: box.special_kind === 'saving' ? 'c-accent' : colorClass(box.color),
      })),
    ...(household.remainder_cents > 0
      ? [
          {
            key: 'rest',
            name: fr.home.remainder,
            cents: household.remainder_cents,
            color: LEVEL_FILL[household.remainder_level],
          },
        ]
      : []),
  ]);

  const layout = $derived.by(() => {
    const narrow = width < 600;
    const leftChars = narrow ? 12 : 16;
    const rightChars = narrow ? 20 : 27;
    const left = narrow ? 100 : 128;
    const right = width - (narrow ? 190 : 230);
    const middle = (left + right) / 2;

    // Pixel geometry only: no figure shown here is computed from these sums.
    const pixels = (nodes: Node[]) => nodes.reduce((total, node) => total + node.cents, 0);
    const full = Math.max(household.income_cents, pixels(targets), 1);
    const size = scaleLinear().domain([0, full]).range([0, 220]);

    function column(nodes: Node[], chars: number, gap: number, minimum: number, inline: boolean) {
      let y = TOP;
      return nodes.map((node) => {
        const name = wrap(node.name, chars);
        const amount = amountText(node.cents);
        // On the right, the amount follows the name, or takes its own line.
        const below = !inline || (name.at(-1)?.length ?? 0) + amount.length + 2 > chars;
        const count = name.length + (below ? 1 : 0);
        const height = Math.max(2, size(node.cents));
        const slot = Math.max(height, minimum, count * LINE);
        const top = y + (slot - height) / 2;
        y += slot + gap;
        return { ...node, lines: name, amount, below, count, top, height, end: y - gap };
      });
    }

    const out = column(targets, rightChars, 4, 16, true);
    const into = column(sources, leftChars, 16, 34, false);
    const sum = (nodes: { height: number }[]) =>
      nodes.reduce((total, node) => total + node.height, 0);
    const trunk = Math.max(size(household.income_cents), sum(out), 2);
    const height = Math.max(out.at(-1)?.end ?? 0, into.at(-1)?.end ?? 0, trunk + TOP) + 6;
    const start = TOP + (height - TOP - trunk) / 2;
    // Centre the shorter column beside the taller one.
    const shift = (nodes: { end: number }[]) => (height - 6 - (nodes.at(-1)?.end ?? TOP)) / 2;

    let inY = start;
    let outY = start;
    const bands = (from: Point, to: Point) => ribbon([from, to]) ?? '';
    return {
      left,
      right,
      middle,
      height,
      start,
      trunk,
      into: into.map((node) => {
        const top = node.top + shift(into);
        const path = bands(
          { x: left + 8, top, bottom: top + node.height },
          { x: middle, top: inY, bottom: inY + node.height },
        );
        inY += node.height;
        return { ...node, top, path };
      }),
      out: out.map((node) => {
        const top = node.top + shift(out);
        const path = bands(
          { x: middle + 8, top: outY, bottom: outY + node.height },
          { x: right, top, bottom: top + node.height },
        );
        outY += node.height;
        return { ...node, top, path };
      }),
    };
  });
</script>

<div class="w-full" bind:clientWidth={width}>
  <svg
    {width}
    height={layout.height}
    viewBox="0 0 {width} {layout.height}"
    class="rise block max-w-full fill-text text-[0.8125rem]"
    aria-hidden="true"
  >
    {#each [...layout.into, ...layout.out] as node (node.key)}
      <path d={node.path} class={[node.color, 'fill-(--c) opacity-28']}>
        <title>{node.name} : {amountText(node.cents)}</title>
      </path>
    {/each}

    {#each layout.into as node (node.key)}
      <rect
        x={layout.left}
        y={node.top}
        width="8"
        height={node.height}
        rx="3"
        class="c-accent fill-(--c)"
      />
      <text text-anchor="end">
        {#each node.lines as line, index (index)}
          <tspan
            x={layout.left - 10}
            y={node.top + node.height / 2 + 4 + (index - (node.count - 1) / 2) * LINE}
          >
            {line}
          </tspan>
        {/each}
        <tspan
          x={layout.left - 10}
          y={node.top + node.height / 2 + 4 + ((node.count - 1) / 2) * LINE}
          class="fill-muted"
        >
          {node.amount}
        </tspan>
      </text>
    {/each}

    <rect x={layout.middle} y={layout.start} width="8" height={layout.trunk} rx="3" />
    <text x={layout.middle + 4} y={layout.start - 10} text-anchor="middle">
      {fr.home.income}
      <tspan dx="4" class="fill-muted">{amountText(household.income_cents)}</tspan>
    </text>

    {#each layout.out as node (node.key)}
      <rect
        x={layout.right}
        y={node.top}
        width="8"
        height={node.height}
        rx="3"
        class={[node.color, 'fill-(--c)']}
      />
      <text>
        {#each node.lines as line, index (index)}
          <tspan
            x={layout.right + 18}
            y={node.top + node.height / 2 + 4 + (index - (node.count - 1) / 2) * LINE}
          >
            {line}
          </tspan>
        {/each}
        {#if node.below}
          <tspan
            x={layout.right + 18}
            y={node.top + node.height / 2 + 4 + ((node.count - 1) / 2) * LINE}
            class="fill-muted"
          >
            {node.amount}
          </tspan>
        {:else}
          <tspan dx="6" class="fill-muted">{node.amount}</tspan>
        {/if}
      </text>
    {/each}
  </svg>

  <!-- Text equivalent. -->
  <ul class="sr-only">
    <li>{fr.home.income} : {amountText(household.income_cents)}</li>
    {#each [...sources, ...targets] as node (node.key)}
      <li>{node.name} : {amountText(node.cents)}</li>
    {/each}
  </ul>
</div>
