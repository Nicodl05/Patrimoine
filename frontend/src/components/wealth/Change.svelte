<script lang="ts">
  import { fr } from '../../lib/i18n/fr';
  import Amount from '../Amount.svelte';

  /** Monthly change of a class; for the loan, a positive one is capital repaid. */
  let { cents, loan = false }: { cents: number | null; loan?: boolean } = $props();
</script>

{#if cents === null}
  {fr.wealth.noChange}
{:else}
  <Amount {cents} signed />
  {!loan ? fr.wealth.thisMonth : cents < 0 ? fr.wealth.borrowed : fr.wealth.repaid}
{/if}
