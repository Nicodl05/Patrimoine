<script lang="ts">
  import { fr } from '../../lib/i18n/fr';
  import type { SplitMode } from '../../lib/types';

  let {
    value,
    label,
    onchoose,
  }: {
    value: SplitMode;
    label: string;
    onchoose: (value: 'equal' | 'percent' | 'fixed') => void;
  } = $props();
</script>

<!-- Buttons, not radios: pressing the current one again reopens its values. -->
<div class="inline-flex rounded-[10px] border border-line" role="group" aria-label={label}>
  {#each ['equal', 'percent', 'fixed'] as const as option (option)}
    <button
      type="button"
      class="min-h-11 min-w-11 cursor-pointer rounded-[9px] px-2 text-xs text-muted hover:bg-soft
        aria-pressed:bg-accent/10 aria-pressed:font-semibold aria-pressed:text-text
        sm:pointer-fine:min-h-7"
      aria-pressed={value === option}
      onclick={() => {
        onchoose(option);
      }}
    >
      {fr.line.splitShort[option]}
    </button>
  {/each}
</div>
