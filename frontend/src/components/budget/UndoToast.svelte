<script lang="ts">
  import { write } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { view } from '../../lib/ui.svelte';
  import Icon from '../Icon.svelte';

  const DURATION = 8000;
  let held = $state(false);

  // Restarts for each deletion; hovering or focusing the message keeps it.
  $effect(() => {
    if (!view.undo || held) return;
    const timer = setTimeout(() => (view.undo = null), DURATION);
    return () => {
      clearTimeout(timer);
    };
  });

  function undo() {
    if (!view.undo) return;
    void write('POST', view.undo.restore);
    view.undo = null;
    held = false;
  }
</script>

<div
  role="status"
  class="fixed inset-x-3 bottom-[calc(5rem+env(safe-area-inset-bottom))] z-30 flex justify-center sm:bottom-[calc(0.75rem+var(--bar-h))]
    sm:left-18 lg:left-[212px]"
>
  {#if view.undo}
    <div
      class="toast flex max-w-full items-center gap-2 rounded-[14px] border border-line
        bg-card py-1 pr-1 pl-4"
      role="group"
      onpointerenter={() => (held = true)}
      onpointerleave={() => (held = false)}
      onfocusin={() => (held = true)}
      onfocusout={() => (held = false)}
    >
      <span class="min-w-0 text-sm break-words">{view.undo.message}</span>
      <button type="button" class="btn-secondary text-accent" onclick={undo}>{fr.save.undo}</button>
      <button
        type="button"
        class="btn-icon"
        onclick={() => {
          view.undo = null;
          held = false;
        }}
      >
        <Icon name="close" class="size-5" />
        <span class="sr-only">{fr.save.dismiss}</span>
      </button>
    </div>
  {/if}
</div>
