<script lang="ts">
  import { tick } from 'svelte';
  import { ApiError, download, request } from '../../lib/api';
  import { reset } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { session, signedOut } from '../../lib/session.svelte';
  import AutoBackup from './AutoBackup.svelte';

  const MIN_LENGTH = 20;
  // The server's limit: a bigger file is refused before it is read.
  const MAX_FILE_BYTES = 23 * 1024 * 1024;

  // Secrets live only in these fields, and are emptied as soon as they are sent.
  let passphrase = $state('');
  let repeat = $state('');
  let exportPassword = $state('');
  let exportError = $state('');
  let exported = $state(false);
  let exporting = $state(false);

  let file = $state.raw<File | null>(null);
  let restorePassphrase = $state('');
  let password = $state('');
  let restoreError = $state('');
  let confirming = $state(false);
  let restoring = $state(false);

  let input = $state<HTMLInputElement>();
  let confirmTitle = $state<HTMLElement>();
  let restoreButton = $state<HTMLButtonElement>();

  function explain(cause: unknown, fallback: string): string {
    if (!(cause instanceof ApiError)) return fallback;
    if (cause.status === 401) signedOut();
    if (cause.status === 429 && cause.retryAfter)
      return `${cause.message || fallback} ${fr.backup.wait(cause.retryAfter)}`;
    if (cause.status === 413) return cause.message || fr.backup.tooBig;
    return cause.message || fallback;
  }

  function save(blob: Blob, filename: string) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
    // Left to the browser to start reading before the URL goes.
    setTimeout(() => {
      URL.revokeObjectURL(url);
    }, 10_000);
  }

  async function exportBackup(event: SubmitEvent) {
    event.preventDefault();
    exported = false;
    exportError = '';
    if (passphrase.length < MIN_LENGTH) exportError = fr.backup.tooShort;
    else if (passphrase !== repeat) exportError = fr.backup.mismatch;
    else if (!exportPassword) exportError = fr.backup.noPassword;
    if (exportError) return;
    exporting = true;
    const body = { password: exportPassword, passphrase };
    passphrase = repeat = exportPassword = '';
    try {
      const { blob, filename } = await download('/api/backup/export', body, session.csrf);
      save(blob, filename || 'sauvegarde.foyerbak');
      exported = true;
    } catch (cause) {
      exportError = explain(cause, fr.backup.exportFailed);
    } finally {
      exporting = false;
    }
  }

  async function askConfirmation(event: SubmitEvent) {
    event.preventDefault();
    restoreError = '';
    if (!file) restoreError = fr.backup.noFile;
    else if (file.size > MAX_FILE_BYTES) restoreError = fr.backup.tooBig;
    else if (!restorePassphrase || !password) restoreError = fr.backup.missing;
    if (restoreError) return;
    confirming = true;
    await tick();
    confirmTitle?.focus();
  }

  async function cancel() {
    confirming = false;
    restorePassphrase = password = '';
    await tick();
    restoreButton?.focus();
  }

  const base64 = (blob: Blob) =>
    new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const url = reader.result as string;
        resolve(url.slice(url.indexOf(',') + 1));
      };
      reader.onerror = () => {
        reject(new Error(reader.error?.message));
      };
      reader.readAsDataURL(blob);
    });

  async function restore() {
    if (!file) return;
    restoring = true;
    const secrets = { password, passphrase: restorePassphrase };
    restorePassphrase = password = '';
    try {
      const content_base64 = await base64(file);
      await request('POST', '/api/backup/restore', { ...secrets, content_base64 }, session.csrf);
      // Nothing cached or queued from the replaced data may survive.
      reset();
      session.restored = true;
      signedOut();
    } catch (cause) {
      restoreError =
        cause instanceof ApiError && cause.status === 0
          ? fr.backup.unreachable
          : explain(cause, fr.backup.restoreFailed);
      confirming = false;
      await tick();
      restoreButton?.focus();
    } finally {
      restoring = false;
    }
  }

  function chooseFile() {
    file = input?.files?.[0] ?? null;
    restoreError = '';
  }
</script>

<section class="card" aria-labelledby="backup-title">
  <h2 id="backup-title" class="card-title">{fr.backup.title}</h2>
  {#if session.demo}
    <p class="mt-2 text-sm text-muted">{fr.backup.demo}</p>
  {:else}
    <p class="mt-1 text-sm text-muted">{fr.backup.intro}</p>

    <AutoBackup />

    <form class="mt-4 grid gap-3" novalidate onsubmit={exportBackup}>
      <h3 class="font-semibold">{fr.backup.exportTitle}</h3>
      <p class="rounded-xl bg-soft px-4 py-3 text-sm">{fr.backup.lost}</p>
      <label class="grid gap-1 text-sm text-muted">
        {fr.backup.passphrase}
        <input
          class="field text-base text-text"
          type="password"
          autocomplete="off"
          required
          minlength={MIN_LENGTH}
          disabled={exporting}
          oninput={() => (exported = false)}
          bind:value={passphrase}
        />
      </label>
      <label class="grid gap-1 text-sm text-muted">
        {fr.backup.repeat}
        <input
          class="field text-base text-text"
          type="password"
          autocomplete="off"
          required
          disabled={exporting}
          bind:value={repeat}
        />
      </label>
      <!-- Lets password managers know whose password this is. -->
      <input type="text" autocomplete="username" value={session.member?.name} readonly hidden />
      <label class="grid gap-1 text-sm text-muted">
        {fr.backup.exportPassword}
        <input
          class="field text-base text-text"
          type="password"
          autocomplete="current-password"
          required
          disabled={exporting}
          bind:value={exportPassword}
        />
      </label>
      <div class="flex flex-wrap items-center gap-3">
        <button type="submit" class="btn-secondary" disabled={exporting}>
          {fr.backup.export}
        </button>
        <p class="text-sm font-semibold text-ok" role="status">
          {exporting ? fr.backup.exporting : exported ? fr.backup.exported : ''}
        </p>
      </div>
      {#if exportError}<p class="text-sm text-bad" role="alert">{exportError}</p>{/if}
    </form>

    <form class="mt-6 grid gap-3 border-t border-line pt-4" novalidate onsubmit={askConfirmation}>
      <h3 class="font-semibold">{fr.backup.restoreTitle}</h3>
      <p class="text-sm text-muted">{fr.backup.restoreIntro}</p>
      <div class="flex flex-wrap items-center gap-x-3 gap-y-1">
        <!-- The native control speaks the browser's language: it is hidden under a French button. -->
        <label
          class="btn-secondary relative has-focus-visible:outline-2
            has-focus-visible:outline-offset-2 has-focus-visible:outline-accent
            has-disabled:opacity-40"
        >
          {fr.backup.file}
          <input
            bind:this={input}
            type="file"
            accept=".foyerbak"
            class="absolute inset-0 size-full cursor-pointer opacity-0"
            disabled={confirming}
            onchange={chooseFile}
          />
        </label>
        <p class="min-w-0 text-sm break-all text-muted">{file?.name}</p>
      </div>
      <label class="grid gap-1 text-sm text-muted">
        {fr.backup.restorePassphrase}
        <input
          class="field text-base text-text"
          type="password"
          autocomplete="off"
          required
          disabled={confirming}
          bind:value={restorePassphrase}
        />
      </label>
      <!-- Lets password managers know whose password this is. -->
      <input type="text" autocomplete="username" value={session.member?.name} readonly hidden />
      <label class="grid gap-1 text-sm text-muted">
        {fr.backup.password}
        <input
          class="field text-base text-text"
          type="password"
          autocomplete="current-password"
          required
          disabled={confirming}
          bind:value={password}
        />
      </label>
      {#if restoreError}<p class="text-sm text-bad" role="alert">{restoreError}</p>{/if}
      {#if !confirming}
        <button bind:this={restoreButton} type="submit" class="btn-secondary justify-self-start">
          {fr.backup.restore}
        </button>
      {/if}
    </form>

    {#if confirming && file}
      <div
        class="mt-3 rounded-xl border-2 border-bad p-4"
        role="group"
        aria-label={fr.backup.confirmTitle}
      >
        <h4 bind:this={confirmTitle} tabindex="-1" class="font-semibold">
          {fr.backup.confirmTitle}
        </h4>
        <p class="mt-1 text-sm break-words">{fr.backup.confirmBody(file.name)}</p>
        {#if restoring}
          <p class="mt-3 text-sm font-semibold" role="status">{fr.backup.restoring}</p>
          <progress class="mt-2 w-full accent-accent" aria-label={fr.backup.restoring}></progress>
        {/if}
        <div class="mt-3 flex flex-wrap justify-end gap-2">
          <button
            type="button"
            class="btn-secondary"
            disabled={restoring}
            onclick={() => void cancel()}
          >
            {fr.backup.cancel}
          </button>
          <button
            type="button"
            class="btn-secondary !border-bad text-bad"
            disabled={restoring}
            onclick={() => void restore()}
          >
            {fr.backup.confirm}
          </button>
        </div>
      </div>
    {/if}
  {/if}
</section>
