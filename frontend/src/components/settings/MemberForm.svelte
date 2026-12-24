<script lang="ts">
  import { untrack } from 'svelte';
  import { ApiError, request } from '../../lib/api';
  import { loadBudget } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { session, signedOut } from '../../lib/session.svelte';
  import type { Member } from '../../lib/types';
  import ColorPicker from '../ColorPicker.svelte';

  let { member }: { member: Member } = $props();

  let saved = $state.raw(untrack(() => member));
  let name = $state(untrack(() => member.name));
  let color = $state(untrack(() => member.color));
  let error = $state('');
  let done = $state(false);

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    error = '';
    done = false;
    try {
      saved = await request<Member>(
        'PATCH',
        `/api/members/${member.id}`,
        { name: name.trim(), color },
        session.csrf,
      );
      name = saved.name;
      done = true;
      void loadBudget();
      if (session.member?.id === saved.id) session.member = saved;
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) signedOut();
      error = (cause instanceof ApiError && cause.message) || fr.settings.failed;
    }
  }
</script>

<form class="grid gap-3" onsubmit={submit} oninput={() => (done = false)}>
  <label class="grid gap-1 text-sm text-muted">
    {fr.settings.memberName(saved.name)}
    <input
      class="field text-base text-text"
      required
      maxlength="50"
      autocomplete="off"
      bind:value={name}
    />
  </label>
  <ColorPicker legend={fr.settings.memberColor(saved.name)} bind:value={color} />
  <div class="flex flex-wrap items-center gap-3">
    <button type="submit" class="btn-secondary">{fr.settings.saveMember(saved.name)}</button>
    <p class="text-sm font-semibold text-ok" role="status">{done ? fr.settings.saved : ''}</p>
  </div>
  {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
</form>
