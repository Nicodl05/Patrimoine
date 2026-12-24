<script lang="ts">
  import { untrack } from 'svelte';
  import type { Result } from '../../lib/budget.svelte';
  import { fr } from '../../lib/i18n/fr';
  import { splitPatch, splitValues, type TypedSplit } from '../../lib/split';
  import type { Line, LinePatch, Member } from '../../lib/types';
  import SplitFields from './SplitFields.svelte';

  let {
    mode,
    line,
    members,
    save,
    onclose,
  }: {
    mode: TypedSplit;
    line: Line;
    members: Member[];
    save: (patch: LinePatch) => Promise<Result>;
    onclose: () => void;
  } = $props();

  let values = $state(untrack(() => splitValues(mode, members, line)));
  let error = $state('');

  function submit(event: SubmitEvent) {
    event.preventDefault();
    const patch = splitPatch(mode, values, members);
    if (typeof patch === 'string') {
      error = patch;
      return;
    }
    error = '';
    void save(patch).then((result) => {
      if (result.ok) onclose();
      else error = result.message;
    });
  }

  function onkeydown(event: KeyboardEvent) {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    onclose();
  }

  function focusFirst(node: HTMLFormElement) {
    const input = node.querySelector('input');
    input?.focus();
    input?.select();
  }
</script>

<form class="grid gap-2 pb-2" onsubmit={submit} novalidate {@attach focusFirst}>
  <SplitFields {mode} {members} bind:values {onkeydown} />
  {#if error}<p class="text-sm text-bad" role="alert">{error}</p>{/if}
  <div class="flex justify-end gap-2">
    <button type="button" class="btn-secondary" onclick={onclose}>{fr.budget.cancel}</button>
    <button type="submit" class="btn-secondary !border-accent text-accent">{fr.line.apply}</button>
  </div>
</form>
