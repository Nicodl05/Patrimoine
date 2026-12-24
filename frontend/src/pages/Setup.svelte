<script lang="ts">
  import ColorPicker from '../components/ColorPicker.svelte';
  import { ApiError } from '../lib/api';
  import { MEMBER_COLORS } from '../lib/colors';
  import { fr } from '../lib/i18n/fr';
  import { createHousehold, startSession } from '../lib/session.svelte';

  const members = $state(
    fr.setup.members.map((title, index) => ({
      title,
      name: '',
      color: String(MEMBER_COLORS[index]),
      password: '',
    })),
  );
  let visible = $state(false);
  let busy = $state(false);
  let error = $state('');
  /** Location of the refused value, as given by the server. */
  let field = $state('');

  const at = (index: number, key: string) => field === `body.members.${index}.${key}`;

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    busy = true;
    error = field = '';
    try {
      await createHousehold(
        members.map(({ name, color, password }) => ({ name, color, password })),
      );
    } catch (cause) {
      // Already created from another tab: go to the login screen.
      if (cause instanceof ApiError && cause.status === 409) await startSession();
      else {
        error = (cause instanceof ApiError && cause.message) || fr.setup.failed;
        field = cause instanceof ApiError ? cause.field : '';
      }
    } finally {
      busy = false;
    }
  }
</script>

<main id="contenu" class="mx-auto max-w-3xl px-4 py-8 sm:py-12">
  <p class="font-display text-xl font-semibold text-muted">{fr.appName}</p>
  <h1 class="mt-4 text-[1.625rem] sm:text-[1.875rem]">{fr.setup.title}</h1>
  <p class="mt-2 max-w-prose text-muted">{fr.setup.intro}</p>

  <form class="mt-6 grid gap-4" onsubmit={submit}>
    <div class="grid gap-4 sm:grid-cols-2">
      {#each members as member, index (member.title)}
        <fieldset class="card min-w-0">
          <legend class="sr-only">{member.title}</legend>
          <p class="card-title" aria-hidden="true">{member.title}</p>
          <div class="mt-3 grid gap-4">
            <label class="grid gap-1 text-sm text-muted">
              {fr.setup.name}
              <input
                class="field text-base text-text"
                required
                maxlength="50"
                autocomplete="off"
                aria-invalid={at(index, 'name') ? true : undefined}
                bind:value={member.name}
              />
            </label>
            <ColorPicker legend={fr.setup.color} bind:value={member.color} />
            <div>
              <label class="grid gap-1 text-sm text-muted">
                {fr.setup.password}
                <input
                  class="field text-base text-text"
                  type={visible ? 'text' : 'password'}
                  required
                  minlength="12"
                  autocomplete="new-password"
                  aria-invalid={at(index, 'password') ? true : undefined}
                  aria-describedby="hint-{index}"
                  bind:value={member.password}
                />
              </label>
              <p id="hint-{index}" class="mt-1 text-sm text-muted">{fr.setup.passwordHint}</p>
            </div>
            {#if error && field.startsWith(`body.members.${index}.`)}
              <p class="text-sm font-semibold text-bad" role="alert">{error}</p>
            {/if}
          </div>
        </fieldset>
      {/each}
    </div>
    <label class="flex min-h-11 cursor-pointer items-center gap-3">
      <input type="checkbox" class="size-5 accent-accent" bind:checked={visible} />
      {fr.setup.show}
    </label>
    {#if error && !field.startsWith('body.members.')}
      <p class="text-sm font-semibold text-bad" role="alert">{error}</p>
    {/if}
    <button type="submit" class="btn-primary sm:justify-self-end" disabled={busy}>
      {busy ? fr.setup.busy : fr.setup.submit}
    </button>
  </form>
</main>
