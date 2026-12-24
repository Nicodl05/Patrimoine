<script lang="ts">
  import { fr } from '../lib/i18n/fr';
  import { chooseScope, scope } from '../lib/scope.svelte';

  /** `onchange` reads the figures again for the new choice. */
  let { onchange }: { onchange: () => void } = $props();

  const name = $props.id();
  const choices = $derived([
    { id: null, name: fr.scope.household },
    ...scope.members.map((member) => ({ id: member.id, name: member.name })),
  ]);
</script>

{#if scope.members.length}
  <fieldset class="mb-4 min-w-0" data-testid="scope">
    <legend class="sr-only">{fr.scope.label}</legend>
    <div class="flex flex-wrap gap-2">
      {#each choices as choice (choice.id)}
        <label class="choice break-words">
          <input
            type="radio"
            class="cover"
            {name}
            checked={scope.member === choice.id}
            onchange={() => {
              chooseScope(choice.id);
              onchange();
            }}
          />
          {choice.name}
        </label>
      {/each}
    </div>
  </fieldset>
{/if}
