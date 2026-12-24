<script lang="ts">
  import { tick, untrack } from 'svelte';
  import DemoBanner from './components/DemoBanner.svelte';
  import Nav from './components/Nav.svelte';
  import { fr } from './lib/i18n/fr';
  import { route, type Page } from './lib/router.svelte';
  import { reset } from './lib/budget.svelte';
  import { session, startSession } from './lib/session.svelte';
  import Budget from './pages/Budget.svelte';
  import Detail from './pages/Detail.svelte';
  import Home from './pages/Home.svelte';
  import Invest from './pages/Invest.svelte';
  import Login from './pages/Login.svelte';
  import Settings from './pages/Settings.svelte';
  import Setup from './pages/Setup.svelte';

  const pages = {
    home: Home,
    budget: Budget,
    detail: Detail,
    invest: Invest,
    settings: Settings,
  };

  let main = $state<HTMLElement>();
  let shown: Page = untrack(() => route.page);

  const Current = $derived(pages[route.page]);

  void startSession();

  // Another member must never see what the previous one left unsaved.
  let lastMember: number | null = null;
  $effect(() => {
    const id = session.member?.id;
    if (id === undefined) return;
    if (lastMember !== null && lastMember !== id) untrack(reset);
    lastMember = id;
  });

  // After a navigation, move focus to the new page so screen readers announce it.
  $effect(() => {
    const page = route.page;
    document.title = `${fr.nav[page]} · ${fr.appName}`;
    if (page === shown) return;
    shown = page;
    void tick().then(() => main?.querySelector('h1')?.focus({ preventScroll: true }));
  });
</script>

{#if session.status === 'ready'}
  <a
    href="#contenu"
    class="btn-primary sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-30"
  >
    {fr.skipToContent}
  </a>
  <Nav />
  <div class="sm:pl-18 lg:pl-[212px]">
    {#if session.demo}<DemoBanner />{/if}
    <main
      bind:this={main}
      id="contenu"
      tabindex="-1"
      class={[
        'mx-auto px-4 pt-4 pb-28 sm:px-6 sm:pt-6 sm:pb-6 lg:px-5 xl:px-8',
        route.page === 'budget' ? 'max-w-[120rem]' : 'max-w-[90rem]',
      ]}
    >
      <Current />
    </main>
  </div>
{:else if session.status === 'anonymous' && session.setupRequired}
  <Setup />
{:else}
  <Login />
{/if}
