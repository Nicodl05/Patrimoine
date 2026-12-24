<script lang="ts">
  import { formatPercent } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { WealthClass, WealthClassSummary } from '../../lib/types';
  import { WEALTH_TONES } from '../../lib/wealth';
  import Amount from '../Amount.svelte';
  import Change from './Change.svelte';

  let {
    classes,
    selected,
    onpick,
  }: {
    classes: WealthClassSummary[];
    selected: WealthClass;
    onpick: (wealthClass: WealthClass) => void;
  } = $props();
</script>

<ul class="grid content-start gap-1" aria-label={fr.wealth.listLabel}>
  {#each classes as item (item.wealth_class)}
    {const loan = $derived(item.wealth_class === 'loan')}
    <li>
      <button
        type="button"
        class={[
          'flex min-h-14 w-full cursor-pointer items-center gap-3 rounded-md border border-transparent px-3.5 py-1 text-left transition-colors hover:bg-soft aria-pressed:border-line aria-pressed:bg-card',
          WEALTH_TONES[item.wealth_class],
        ]}
        aria-pressed={selected === item.wealth_class}
        data-testid="class-{item.wealth_class}"
        onclick={() => {
          onpick(item.wealth_class);
        }}
      >
        <svg class="h-[34px] w-2 shrink-0" aria-hidden="true">
          <rect width="100%" height="100%" rx="2" class="fill-(--m)" />
        </svg>
        <span class="min-w-0 flex-1">
          <span
            class={[
              'block leading-tight font-semibold break-words',
              !item.value_cents && 'text-muted',
            ]}
          >
            {fr.wealth.classes[item.wealth_class]}
          </span>
          <span class="block text-xs text-muted">
            {item.share_bp === null
              ? fr.wealth.noShare
              : fr.wealth.ofAssets(formatPercent(item.share_bp))}
          </span>
        </span>
        <span class="shrink-0 text-right">
          <span
            class={[
              'block leading-tight font-bold whitespace-nowrap',
              !item.value_cents && 'text-muted',
            ]}
          >
            {#if loan && item.value_cents}−{/if}<Amount cents={item.value_cents} />
          </span>
          <span class="block text-xs whitespace-nowrap text-muted">
            <Change cents={item.change_cents} {loan} />
          </span>
        </span>
      </button>
    </li>
  {/each}
</ul>
