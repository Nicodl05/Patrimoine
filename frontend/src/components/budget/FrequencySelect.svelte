<script lang="ts">
  import { fr } from '../../lib/i18n/fr';
  import type { Frequency } from '../../lib/types';

  let {
    value,
    label,
    onchange,
    onkeydown,
    class: extra = '',
  }: {
    value: Frequency;
    label: string;
    onchange: (value: Frequency) => void;
    onkeydown?: (event: KeyboardEvent) => void;
    class?: string;
  } = $props();
</script>

<!-- As wide as the chosen value where the browser allows it. -->
<select
  class={[
    'field-sizing-content min-h-11 min-w-11 shrink-0 cursor-pointer appearance-none rounded-[10px]',
    'border border-line bg-card px-1 text-center text-xs text-muted hover:bg-soft',
    extra,
  ]}
  aria-label={label}
  {value}
  onchange={(event) => {
    onchange(event.currentTarget.value as Frequency);
  }}
  {onkeydown}
>
  {#each ['monthly', 'quarterly', 'annual'] as const as option (option)}
    <option value={option}>{fr.budget.per[option]}</option>
  {/each}
</select>
