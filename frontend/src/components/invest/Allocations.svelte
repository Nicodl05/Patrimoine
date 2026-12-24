<script lang="ts" generics="K extends string">
  import type { Result } from '../../lib/budget.svelte';
  import { amountInput } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { Allocation } from '../../lib/types';
  import InlineValue from '../InlineValue.svelte';

  /**
   * One dimension of an investment, in percent. A percentage with two decimals is read
   * like an amount: its "cents" are the basis points the server expects.
   */
  let {
    title,
    keys,
    names,
    values,
    save,
  }: {
    title: string;
    keys: readonly K[];
    names: Record<K, string>;
    values: Allocation<K>;
    save: (next: Allocation<K>) => Promise<Result>;
  } = $props();
</script>

<fieldset>
  <legend class="mb-1 text-sm text-muted">{title}</legend>
  <div class="grid grid-cols-1 gap-x-4 sm:grid-cols-2">
    {#each keys as key (key)}
      <div class="flex items-center justify-between gap-2 border-t border-line text-sm">
        <span class="min-w-0 break-words">{names[key]}</span>
        <div class="w-20 shrink-0">
          <InlineValue
            align="right"
            clearable
            invalid={fr.invest.invalidPercent}
            value={values[key] ?? 0}
            label={fr.invest.shareOf(names[key])}
            save={(bp) => save({ ...values, [key]: Number(bp) })}
          >
            {#if values[key]}{amountInput(values[key] ?? 0)}&nbsp;%{:else}<span class="text-muted">
                –
              </span>{/if}
          </InlineValue>
        </div>
      </div>
    {/each}
  </div>
</fieldset>
