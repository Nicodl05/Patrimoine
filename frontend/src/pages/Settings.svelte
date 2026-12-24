<script lang="ts">
  import BudgetImport from '../components/settings/BudgetImport.svelte';
  import Members from '../components/settings/Members.svelte';
  import Password from '../components/settings/Password.svelte';
  import PageHeader from '../components/PageHeader.svelte';
  import SoonCard from '../components/SoonCard.svelte';
  import { fr } from '../lib/i18n/fr';
  import { logout, session } from '../lib/session.svelte';
  import { preferences, setTheme, THEMES } from '../lib/preferences.svelte';
</script>

<PageHeader title={fr.nav.settings} intro={fr.settings.intro} />

<div class="grid max-w-3xl gap-4">
  <Members />
  <Password />
  <section class="card">
    <h2 class="card-title">{fr.settings.appearance}</h2>
    <fieldset class="mt-3">
      <legend class="mb-2 text-sm text-muted">{fr.settings.theme}</legend>
      <div class="grid grid-cols-3 gap-2">
        {#each THEMES as theme (theme)}
          <label class="choice !px-2">
            <input
              type="radio"
              name="theme"
              class="cover"
              value={theme}
              checked={preferences.theme === theme}
              onchange={() => {
                setTheme(theme);
              }}
            />
            {fr.settings.themes[theme]}
          </label>
        {/each}
      </div>
    </fieldset>
    <p class="mt-3 text-sm text-muted">{fr.settings.autoHint}</p>
  </section>
  {#if !session.demo}<BudgetImport />{/if}
  <section class="card flex flex-wrap items-center justify-between gap-3">
    <p>{fr.settings.signedInAs} <strong>{session.member?.name}</strong></p>
    <button type="button" class="btn-secondary" onclick={() => void logout()}>
      {fr.settings.logout}
    </button>
  </section>
  <SoonCard icon="settings" title={fr.settings.laterTitle}>
    <p class="mt-2 text-muted">{fr.settings.laterBody}</p>
  </SoonCard>
</div>
