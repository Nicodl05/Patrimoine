<script lang="ts">
  import type { Snippet } from 'svelte';
  import { fr } from '../lib/i18n/fr';
  import Icon from './Icon.svelte';

  /** Native modal dialog: focus trap, Escape and focus restore come from the browser. */
  let {
    open = $bindable(false),
    title,
    children,
  }: { open?: boolean; title: string; children: Snippet } = $props();

  const titleId = $props.id();
  let dialog: HTMLDialogElement;

  $effect(() => {
    if (open && !dialog.open) dialog.showModal();
    else if (!open && dialog.open) dialog.close();
  });

  // A click whose target is the dialog itself landed on the backdrop.
  function onclick(event: MouseEvent) {
    if (event.target === dialog) open = false;
  }
</script>

<dialog
  bind:this={dialog}
  class="sheet"
  aria-labelledby={titleId}
  onclose={() => (open = false)}
  {onclick}
>
  <div class="px-5 pt-3 pb-[max(1.5rem,env(safe-area-inset-bottom))] sm:pt-5">
    <div class="mx-auto mb-2 h-1 w-10 rounded-[3px] bg-line sm:hidden"></div>
    <div class="flex items-center justify-between gap-3">
      <h2 id={titleId} class="min-w-0 text-xl break-words">{title}</h2>
      <button type="button" class="btn-icon" onclick={() => (open = false)}>
        <Icon name="close" />
        <span class="sr-only">{fr.close}</span>
      </button>
    </div>
    {@render children()}
  </div>
</dialog>
