<script lang="ts">
  import DemoBanner from '../components/DemoBanner.svelte';
  import { ApiError } from '../lib/api';
  import { store } from '../lib/budget.svelte';
  import { fr } from '../lib/i18n/fr';
  import { login, session, startSession } from '../lib/session.svelte';

  let name = $state('');
  let password = $state('');
  let error = $state('');
  let busy = $state(false);

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    error = '';
    try {
      await login(name, password);
    } catch (cause) {
      error = (cause instanceof ApiError && cause.message) || fr.login.failed;
    } finally {
      busy = false;
    }
  }
</script>

{#if session.demo}<DemoBanner />{/if}
<main id="contenu" class="mx-auto flex min-h-[80dvh] max-w-sm flex-col justify-center px-4 py-10">
  <p class="text-center font-display text-[1.875rem] font-semibold">{fr.appName}</p>
  {#if session.status === 'loading'}
    <p class="mt-6 text-center text-muted" role="status">{fr.login.loading}</p>
  {:else if session.status === 'unreachable'}
    <div class="card mt-6 text-center">
      <p role="alert">{fr.login.unreachable}</p>
      <button type="button" class="btn-primary mt-4" onclick={() => void startSession()}>
        {fr.save.retry}
      </button>
    </div>
  {:else}
    <form class="card mt-6 grid gap-4" onsubmit={submit}>
      <h1 class="card-title">{fr.login.title}</h1>
      {#if session.restored}
        <p class="text-sm font-semibold text-ok" role="status">{fr.login.restored}</p>
      {/if}
      {#if store.status === 'failed'}<p class="text-sm text-muted">{fr.login.expired}</p>{/if}
      <label class="grid gap-1 text-sm text-muted">
        {fr.login.name}
        <input class="field" autocomplete="username" required bind:value={name} />
      </label>
      <label class="grid gap-1 text-sm text-muted">
        {fr.login.password}
        <input
          class="field"
          type="password"
          autocomplete="current-password"
          required
          bind:value={password}
        />
      </label>
      {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
      <button type="submit" class="btn-primary" disabled={busy}>{fr.login.submit}</button>
    </form>
  {/if}
</main>
