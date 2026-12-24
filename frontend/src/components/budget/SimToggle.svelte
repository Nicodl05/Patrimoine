<script lang="ts">
  import { store } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { simulation, start } from '../../lib/simulation.svelte';
  import { closeEdits } from '../../lib/ui.svelte';
  import { cancelSimulation } from './cancel';

  function toggle() {
    if (simulation.active) {
      cancelSimulation();
      return;
    }
    closeEdits();
    store.status = 'idle';
    store.refused = '';
    start();
  }
</script>

<button
  type="button"
  class={['btn-secondary mb-4 ml-auto', simulation.active && '!border-warn text-warn']}
  aria-pressed={simulation.active}
  disabled={store.status === 'saving' || store.status === 'failed'}
  onclick={toggle}
>
  {fr.sim.toggle}
</button>
