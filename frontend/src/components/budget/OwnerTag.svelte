<script lang="ts">
  import { fr } from '../../lib/i18n/fr';
  import type { Member } from '../../lib/types';

  let {
    ownerId,
    members,
    lineName,
    onchange,
    common = true,
  }: {
    /** False when the item cannot be common. */
    common?: boolean;
    ownerId: number | null;
    members: Member[];
    lineName: string;
    onchange: (ownerId: number | null) => void;
  } = $props();

  const owner = $derived(members.find((member) => member.id === ownerId));
  const label = $derived(owner?.name ?? fr.budget.common);

  // One click: common, then each member, then common again.
  function next() {
    const ids = [...(common ? [null] : []), ...members.map((member) => member.id)];
    onchange(ids[(ids.indexOf(ownerId) + 1) % ids.length] ?? null);
  }
</script>

<button
  type="button"
  class={[
    'inline-flex min-h-11 min-w-11 max-w-28 cursor-pointer items-center justify-center rounded-[10px] px-1 text-center text-[0.8125rem] break-words hover:bg-soft sm:pointer-fine:min-h-[34px]',
    owner ? 'text-accent' : 'text-muted',
  ]}
  aria-label={fr.budget.ownerAction(lineName, label)}
  onclick={next}
>
  <span class="min-w-0">{label}</span>
</button>
