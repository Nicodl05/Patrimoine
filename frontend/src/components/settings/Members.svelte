<script lang="ts">
  import { onMount } from 'svelte';
  import { ApiError, request } from '../../lib/api';
  import { fr } from '../../lib/i18n/fr';
  import { signedOut } from '../../lib/session.svelte';
  import type { Member } from '../../lib/types';
  import MemberForm from './MemberForm.svelte';

  let members = $state.raw<Member[]>([]);
  let failed = $state(false);

  onMount(async () => {
    try {
      members = await request<Member[]>('GET', '/api/members');
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) signedOut();
      else failed = true;
    }
  });
</script>

<section class="card">
  <h2 class="card-title">{fr.settings.members}</h2>
  {#if failed}<p class="mt-2 text-bad" role="alert">{fr.settings.loadFailed}</p>{/if}
  <div class="mt-3 grid gap-6 lg:grid-cols-2">
    {#each members as member (member.id)}
      <MemberForm {member} />
    {/each}
  </div>
</section>
