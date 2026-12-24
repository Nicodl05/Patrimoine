<script lang="ts">
  import { discard, retry, store } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import Icon from '../Icon.svelte';
</script>

<div role="status">
  {#if store.status === 'saving'}
    <span class="text-sm text-muted">{fr.save.saving}</span>
  {:else if store.status === 'saved'}
    <span class="inline-flex items-center gap-1 text-sm font-semibold text-ok">
      <Icon name="check" class="size-4" />{fr.save.saved}
    </span>
  {:else if store.status === 'failed'}
    <div class="flex flex-wrap items-center gap-2 rounded-xl border border-bad bg-card p-3">
      <p class="flex items-center gap-2 text-sm font-semibold text-bad">
        <Icon name="warning" class="size-5" />{fr.save.failed}
      </p>
      <button type="button" class="btn-secondary !border-accent text-accent" onclick={retry}>
        {fr.save.retry}
      </button>
      <button type="button" class="btn-secondary" onclick={discard}>{fr.save.discard}</button>
    </div>
  {:else if store.refused}
    <p class="text-sm font-semibold text-bad">{fr.save.refused} : {store.refused}</p>
  {/if}
</div>
