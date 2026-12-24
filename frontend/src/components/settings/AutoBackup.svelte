<script lang="ts">
  import { onMount } from 'svelte';
  import { ApiError, request } from '../../lib/api';
  import { isStale, type BackupStatus } from '../../lib/backup';
  import { formatDateTime } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import { signedOut } from '../../lib/session.svelte';

  let status = $state.raw<BackupStatus | null>(null);
  let failed = $state(false);

  onMount(async () => {
    try {
      status = await request<BackupStatus>('GET', '/api/backup/status');
    } catch (cause) {
      if (cause instanceof ApiError && cause.status === 401) signedOut();
      failed = true;
    }
  });
</script>

<div class="mt-4 grid gap-2 border-b border-line pb-4 text-sm">
  <h3 class="text-base font-semibold">{fr.autoBackup.title}</h3>
  {#if failed}
    <p class="text-bad">{fr.autoBackup.unavailable}</p>
  {:else if !status}
    <p class="text-muted">{fr.autoBackup.loading}</p>
  {:else}
    <p>{status.enabled ? fr.autoBackup.enabled : fr.autoBackup.disabled}</p>
    {#if status.reason}<p class="text-muted">{fr.autoBackup.reasons[status.reason]}</p>{/if}
    <p>
      {status.last_success_at
        ? fr.autoBackup.lastSuccess(formatDateTime(status.last_success_at))
        : fr.autoBackup.never}
    </p>
    {#if status.last_error || isStale(status.last_success_at)}
      <div class="rounded-xl border-2 border-bad px-4 py-3">
        <p class="font-semibold text-bad">{fr.autoBackup.warning}</p>
        {#if isStale(status.last_success_at)}<p>{fr.autoBackup.stale}</p>{/if}
        {#if status.last_error}
          <p class="break-words">{fr.autoBackup.lastError(status.last_error)}</p>
        {/if}
      </div>
    {/if}
    {#if status.enabled}
      <p class="text-muted">{fr.autoBackup.folder(status.retention_days)}</p>
    {/if}
  {/if}
</div>
