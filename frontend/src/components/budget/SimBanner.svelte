<script lang="ts">
  import { adopt, shownBudget, store } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import {
    apply,
    changes,
    refresh,
    removeEntry,
    simulation,
    type Failure,
  } from '../../lib/simulation.svelte';
  import { closeEdits } from '../../lib/ui.svelte';
  import Icon from '../Icon.svelte';
  import { cancelSimulation } from './cancel';

  /** The line or box a refused operation is about. */
  function subject({ entry }: Failure): string {
    if (!entry) return '';
    const { op } = entry;
    if (op.op === 'box.reorder') return fr.sim.order;
    if (op.op === 'line.reorder') {
      const box = shownBudget()?.boxes.find((item) => item.id === op.box_id);
      return fr.sim.lineOrder(box?.name ?? '');
    }
    const boxes = [...(shownBudget()?.boxes ?? []), ...(store.budget?.boxes ?? [])];
    const typed = 'data' in op ? (op.data as { name?: string }).name : undefined;
    const id = 'id' in op ? op.id : op.temp_id;
    const isLine = op.op.startsWith('line.');
    const items = isLine ? boxes.flatMap((box) => box.lines) : boxes;
    const name = typed ?? items.find((item) => item.id === id)?.name ?? '';
    return (isLine ? fr.sim.line : fr.sim.box)(name);
  }

  async function save() {
    const budget = await apply();
    if (!budget) return;
    closeEdits();
    store.status = 'saved';
    await adopt({ budget });
  }
</script>

<section
  aria-label={fr.sim.banner}
  class="border-b-2 border-warn bg-card px-4 py-2 sm:px-6 lg:px-5 xl:px-8"
>
  <div class="flex flex-wrap items-center gap-x-4 gap-y-2">
    <div class="min-w-0 flex-1 basis-64" role="status">
      <p class="flex items-center gap-2 font-semibold text-warn">
        <Icon name="warning" class="size-5 shrink-0" />{fr.sim.banner}
      </p>
      <p class="text-sm text-muted">
        <span data-testid="sim-count">{fr.sim.count(changes())}</span> · {fr.sim.elsewhere}
      </p>
    </div>
    <div class="flex gap-2">
      <button type="button" class="btn-secondary" onclick={cancelSimulation}>
        {fr.sim.cancel}
      </button>
      <button
        type="button"
        class="btn-primary"
        disabled={!changes() || simulation.applying}
        onclick={() => void save()}
      >
        {fr.sim.save}
      </button>
    </div>
  </div>
  {#if simulation.failure}
    {@const failure = simulation.failure}
    <div class="mt-2 flex flex-wrap items-center gap-2 text-sm text-bad" role="alert">
      <p class="font-semibold">
        {fr.sim.failed}{failure.entry ? ` · ${subject(failure)}` : ''} :
        {failure.message || fr.sim.noAnswer}
      </p>
      {#if failure.entry}
        {@const entry = failure.entry}
        <button
          type="button"
          class="btn-secondary"
          onclick={() => {
            removeEntry(entry);
          }}
        >
          {fr.sim.drop}
        </button>
      {:else}
        <button type="button" class="btn-secondary" onclick={refresh}>{fr.save.retry}</button>
      {/if}
    </div>
  {/if}
</section>
