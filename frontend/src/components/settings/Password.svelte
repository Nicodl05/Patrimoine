<script lang="ts">
  import { ApiError } from '../../lib/api';
  import { fr } from '../../lib/i18n/fr';
  import { changePassword, session } from '../../lib/session.svelte';

  let current = $state('');
  let next = $state('');
  let error = $state('');
  let done = $state(false);
  let busy = $state(false);

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    error = '';
    done = false;
    try {
      await changePassword(current, next);
      current = next = '';
      done = true;
    } catch (cause) {
      error = (cause instanceof ApiError && cause.message) || fr.settings.failed;
    } finally {
      busy = false;
    }
  }
</script>

<section class="card">
  <h2 class="card-title">{fr.settings.password}</h2>
  <p class="mt-1 text-sm text-muted">{fr.settings.passwordHint}</p>
  <form class="mt-3 grid gap-3" onsubmit={submit} oninput={() => (done = false)}>
    <!-- Lets password managers know whose password this is. -->
    <input type="text" autocomplete="username" value={session.member?.name} readonly hidden />
    <label class="grid gap-1 text-sm text-muted">
      {fr.settings.currentPassword}
      <input
        class="field text-base text-text"
        type="password"
        required
        autocomplete="current-password"
        bind:value={current}
      />
    </label>
    <label class="grid gap-1 text-sm text-muted">
      {fr.settings.newPassword}
      <input
        class="field text-base text-text"
        type="password"
        required
        minlength="12"
        autocomplete="new-password"
        bind:value={next}
      />
    </label>
    <div class="flex flex-wrap items-center gap-3">
      <button type="submit" class="btn-secondary" disabled={busy}>
        {fr.settings.changePassword}
      </button>
      <p class="text-sm font-semibold text-ok" role="status">
        {done ? fr.settings.passwordChanged : ''}
      </p>
    </div>
    {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
  </form>
</section>
