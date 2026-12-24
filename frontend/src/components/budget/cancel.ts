import { fr } from '../../lib/i18n/fr';
import { changes, stop } from '../../lib/simulation.svelte';
import { closeEdits } from '../../lib/ui.svelte';

export function cancelSimulation(): void {
  if (changes() && !window.confirm(fr.sim.confirm)) return;
  closeEdits();
  stop();
}
