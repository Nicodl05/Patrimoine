<script lang="ts">
  import { fr } from '../lib/i18n/fr';
  import type { IconName } from '../lib/icons';
  import { followLink, PAGES, PATHS, route, type Page } from '../lib/router.svelte';
  import Icon from './Icon.svelte';

  const ICONS: Record<Page, IconName> = {
    home: 'dashboard',
    budget: 'cube',
    detail: 'detail',
    invest: 'invest',
    settings: 'settings',
  };
</script>

<!-- Phones: bottom bar. Tablets: icons only. Desktops: 212px sidebar. -->
<nav
  aria-label={fr.mainNav}
  class="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-card pb-[env(safe-area-inset-bottom)]
    sm:inset-y-0 sm:right-auto sm:w-18 sm:border-t-0 sm:border-r sm:bg-bg sm:pb-0 lg:w-[212px]"
>
  <p class="hidden px-7 pt-6 pb-8 font-display text-2xl font-semibold lg:block" aria-hidden="true">
    {fr.appName}
  </p>
  <ul class="grid grid-cols-5 px-1 sm:flex sm:flex-col sm:gap-1 sm:px-3 max-lg:sm:pt-4 lg:px-4">
    {#each PAGES as page (page)}
      <li>
        <a
          href={PATHS[page]}
          aria-current={route.page === page ? 'page' : undefined}
          onclick={(event) => {
            followLink(event, page);
          }}
          class="flex h-[4.5rem] flex-col items-center justify-center gap-1 rounded-xl text-center text-xs
            leading-tight text-muted transition-colors hover:text-text aria-[current=page]:font-semibold
            aria-[current=page]:text-text sm:h-11 sm:hover:bg-soft sm:aria-[current=page]:bg-soft
            lg:flex-row lg:justify-start lg:gap-3 lg:px-4 lg:text-[0.9375rem]"
        >
          <Icon name={ICONS[page]} class="size-6 sm:size-5" />
          <span class="sm:sr-only lg:not-sr-only">{fr.nav[page]}</span>
        </a>
      </li>
    {/each}
  </ul>
</nav>
