<script lang="ts">
  import { inScope, scope } from '../../lib/scope.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { LEVEL_ICON, LEVEL_TEXT } from '../../lib/remainder';
  import { followLink, PATHS } from '../../lib/router.svelte';
  import type { Budget } from '../../lib/types';
  import Amount from '../Amount.svelte';
  import Icon from '../Icon.svelte';

  /** What the server flags on remainders, and the lines still to fill. */
  let { budget, blank }: { budget: Budget; blank: boolean } = $props();

  const remainders = $derived(
    blank
      ? []
      : [
          ...(scope.member === null ? [{ name: null, totals: budget.household }] : []),
          ...budget.member_totals
            .filter((totals) => inScope(totals.member_id))
            .map((totals) => ({
              name: budget.members.find((member) => member.id === totals.member_id)?.name ?? '',
              totals,
            })),
        ].filter(({ totals }) => totals.remainder_level !== 'ok'),
  );
  const empty = $derived(
    budget.boxes.flatMap((box) => box.lines).filter((line) => line.amount_cents === 0).length,
  );
</script>

{#if remainders.length || empty}
  <ul class="mt-2 divide-y divide-line">
    {#each remainders as { name, totals } (name)}
      {const red = $derived(totals.remainder_level === 'negative')}
      <li class={['flex gap-2 py-3', LEVEL_TEXT[totals.remainder_level]]}>
        <Icon name={LEVEL_ICON[totals.remainder_level]} class="size-5 shrink-0" />
        <p class="min-w-0 break-words">
          {#if name === null}
            {red ? fr.home.missing : fr.home.tightHousehold}
          {:else}
            {red ? fr.home.negative(name) : fr.home.tight(name)}
          {/if}
          <span class="whitespace-nowrap">
            <Amount
              cents={name === null && red ? -totals.remainder_cents : totals.remainder_cents}
            />
          </span>
        </p>
      </li>
    {/each}
    {#if empty}
      <li class="py-1">
        <a
          class="btn-quiet w-full justify-between"
          href={PATHS.budget}
          onclick={(event) => {
            followLink(event, 'budget');
          }}
        >
          {fr.home.toFill(empty)}
          <Icon name="right" class="size-5 shrink-0" />
        </a>
      </li>
    {/if}
  </ul>
{:else}
  <p class="mt-3 flex items-center gap-2 text-muted">
    <Icon name="check" class="size-5 shrink-0 text-ok" />{fr.home.noAlert}
  </p>
{/if}
