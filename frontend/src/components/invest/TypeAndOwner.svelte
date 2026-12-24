<script lang="ts">
  import { fr } from '../../lib/i18n/fr';
  import { INVESTMENT_TYPES, typeTone } from '../../lib/invest';
  import type { InvestmentType, Member } from '../../lib/types';
  import { isPersonal } from '../../lib/wealth';

  /** All choices visible (charter §3). Owner 0 stands for common: ids start at 1. */
  let {
    members,
    type,
    ownerId,
    ontype,
    onowner,
  }: {
    members: Member[];
    type: InvestmentType;
    ownerId: number | null;
    /** Left out when the type is already chosen. */
    ontype?: (type: InvestmentType) => void;
    onowner: (ownerId: number | null) => void;
  } = $props();

  const group = $props.id();
  const owners = $derived<{ id: number | null; name: string }[]>(
    isPersonal(type) ? members : [{ id: null, name: fr.budget.common }, ...members],
  );
</script>

{#if ontype}
  <fieldset>
    <legend class="mb-2 text-sm text-muted">{fr.invest.type}</legend>
    <div class="grid grid-cols-2 gap-2 sm:grid-cols-3">
      {#each INVESTMENT_TYPES as key (key)}
        <label class="choice !px-2 text-sm {typeTone(key)}">
          <input
            type="radio"
            class="cover"
            name="{group}-type"
            checked={key === type}
            onchange={() => {
              ontype(key);
            }}
          />
          <span class="size-2.5 shrink-0 rounded-[3px] bg-(--c)"></span>
          {fr.invest.types[key]}
        </label>
      {/each}
    </div>
  </fieldset>
{/if}
<fieldset>
  <legend class="mb-2 text-sm text-muted">{fr.invest.owner}</legend>
  <div class="flex flex-wrap gap-2">
    {#each owners as owner (owner.id)}
      <label class="choice flex-1 text-sm break-all">
        <input
          type="radio"
          class="cover"
          name="{group}-owner"
          checked={owner.id === ownerId}
          onchange={() => {
            onowner(owner.id);
          }}
        />
        {owner.name}
      </label>
    {/each}
  </div>
</fieldset>
