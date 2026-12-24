<script lang="ts">
  import { formatAmount } from '../lib/format';
  import { fr } from '../lib/i18n/fr';
  import { preferences } from '../lib/preferences.svelte';

  /** null: nothing known yet. Every amount in HTML goes through this component. */
  let { cents }: { cents: number | null } = $props();
</script>

{#if preferences.hideAmounts}
  <span aria-hidden="true">••••&nbsp;€</span><span class="sr-only">{fr.amounts.hidden}</span>
{:else if cents === null}
  <span aria-hidden="true">–&nbsp;€</span><span class="sr-only">{fr.amounts.none}</span>
{:else}
  {const text = $derived(formatAmount(cents, { trim: true }))}
  <span class="tabular-nums">{text.slice(0, -2)}<span class="cur">{text.slice(-2)}</span></span>
{/if}
