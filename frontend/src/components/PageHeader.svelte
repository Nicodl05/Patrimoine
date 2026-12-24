<script lang="ts">
  import type { Snippet } from 'svelte';
  import { MediaQuery } from 'svelte/reactivity';
  import { fr } from '../lib/i18n/fr';
  import { preferences, setTheme, toggleAmounts } from '../lib/preferences.svelte';
  import Icon from './Icon.svelte';

  let { title, intro = '', status }: { title: string; intro?: string; status?: Snippet } = $props();

  const systemDark = new MediaQuery('prefers-color-scheme: dark');
  const dark = $derived(
    preferences.theme === 'dark' || (preferences.theme === 'auto' && systemDark.current),
  );
</script>

<header class="mb-5 flex flex-wrap items-start justify-between gap-x-4 gap-y-1">
  <div class="min-w-0 flex-1">
    <div class="flex min-h-11 items-center">
      <h1 tabindex="-1" class="text-[1.625rem] leading-tight outline-none sm:text-[1.875rem]">
        {title}
      </h1>
    </div>
    {#if intro}<p class="text-sm text-muted max-sm:hidden">{intro}</p>{/if}
  </div>

  <div class="flex items-center gap-2 sm:gap-3">
    <button
      type="button"
      class="btn-icon border border-line aria-pressed:text-accent"
      aria-pressed={preferences.hideAmounts}
      onclick={toggleAmounts}
    >
      <Icon name={preferences.hideAmounts ? 'eyeOff' : 'eye'} class="size-5" />
      <span class="sr-only">{fr.amounts.hide}</span>
    </button>
    <button
      type="button"
      class="btn-secondary max-xl:hidden"
      onclick={() => {
        setTheme(dark ? 'light' : 'dark');
      }}
    >
      {dark ? fr.themeToggle.light : fr.themeToggle.dark}
    </button>
  </div>
  {#if status}<div class="w-full">{@render status()}</div>{/if}
</header>
