<script lang="ts">
  import { MediaQuery } from 'svelte/reactivity';
  import { fr } from '../lib/i18n/fr';
  import { preferences, setTheme, toggleAmounts } from '../lib/preferences.svelte';
  import Icon from './Icon.svelte';

  /** `labelled`: the theme button keeps its text at every width. */
  let { labelled = false }: { labelled?: boolean } = $props();

  const systemDark = new MediaQuery('prefers-color-scheme: dark');
  const dark = $derived(
    preferences.theme === 'dark' || (preferences.theme === 'auto' && systemDark.current),
  );
</script>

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
    class={['btn-secondary', labelled ? '!rounded-md !font-normal' : 'max-xl:size-11 max-xl:px-0']}
    onclick={() => {
      setTheme(dark ? 'light' : 'dark');
    }}
  >
    {#if !labelled}<Icon name={dark ? 'sun' : 'moon'} class="size-5 xl:hidden" />{/if}
    <span class={labelled ? '' : 'max-xl:sr-only'}>
      {dark ? fr.themeToggle.light : fr.themeToggle.dark}
    </span>
  </button>
</div>
