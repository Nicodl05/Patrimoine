<script lang="ts">
  import { formatShare, parseShare } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { TypedSplit } from '../../lib/split';
  import type { Member } from '../../lib/types';

  let {
    mode,
    members,
    values = $bindable(),
    onkeydown,
  }: {
    mode: TypedSplit;
    members: Member[];
    values: string[];
    onkeydown?: (event: KeyboardEvent) => void;
  } = $props();

  // Two members: typing one percentage fills the other up to 100.
  function complement(index: number) {
    const bp = mode === 'percent' ? parseShare(values[index] ?? '') : null;
    if (bp !== null && members.length === 2) values[1 - index] = formatShare(10_000 - bp);
  }
</script>

<div class="grid grid-cols-2 gap-2">
  {#each members as member, index (member.id)}
    <label class="grid min-w-0 content-end gap-1 text-xs break-words text-muted">
      {mode === 'percent' ? fr.line.percentShare(member.name) : fr.line.fixedShare(member.name)}
      <input
        class="field text-base text-text text-right"
        bind:value={values[index]}
        oninput={() => {
          complement(index);
        }}
        inputmode="decimal"
        maxlength={mode === 'percent' ? 6 : 20}
        autocomplete="off"
        {onkeydown}
      />
    </label>
  {/each}
</div>
