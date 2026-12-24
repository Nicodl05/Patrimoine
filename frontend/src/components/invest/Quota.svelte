<script lang="ts">
  import { formatShare, parseShare } from '../../lib/format';
  import { fr } from '../../lib/i18n/fr';
  import type { Member, PercentShare } from '../../lib/types';

  /**
   * Who owns what of a common holding or loan, for two members. `value` null is the
   * default, whose figures (`effective`) come from the server.
   */
  let {
    members,
    value,
    effective,
    onchange,
  }: {
    members: Member[];
    value: PercentShare[] | null;
    effective?: PercentShare[] | undefined;
    onchange: (next: PercentShare[] | null) => void;
  } = $props();

  let texts = $derived(
    members.map((member) => {
      const share = (value ?? effective)?.find((item) => item.member_id === member.id);
      return share ? formatShare(share.share_bp) : '';
    }),
  );
  let error = $state('');

  // Typing one share fills the other up to 100.
  function type(index: number, text: string) {
    const bp = parseShare(text);
    const other = bp === null ? '' : formatShare(10_000 - bp);
    texts = texts.map((_, i) => (i === index ? text : other));
    error = '';
  }

  function commit(index: number) {
    const bp = parseShare(texts[index] ?? '');
    if (bp === null) {
      error = fr.line.invalidShare;
      return;
    }
    onchange(
      members.map((member, i) => ({
        member_id: member.id,
        share_bp: i === index ? bp : 10_000 - bp,
      })),
    );
  }

  function reset() {
    error = '';
    texts = members.map(() => '');
    onchange(null);
  }
</script>

<fieldset data-testid="quota">
  <legend class="mb-2 text-sm text-muted">{fr.invest.quota}</legend>
  <div class="grid grid-cols-2 gap-2">
    {#each members as member, index (member.id)}
      <label class="grid content-end gap-1 text-sm">
        {fr.line.percentShare(member.name)}
        <input
          class="field text-base text-text text-right"
          value={texts[index]}
          oninput={(event) => {
            type(index, event.currentTarget.value);
          }}
          onchange={() => {
            commit(index);
          }}
          inputmode="decimal"
          maxlength="6"
          autocomplete="off"
        />
      </label>
    {/each}
  </div>
  {#if error}<p class="mt-1 text-sm text-bad" role="alert">{error}</p>{/if}
  <div class="mt-1 flex flex-wrap items-center justify-between gap-2">
    <p class="text-xs text-muted">
      {texts.every(Boolean) ? texts.join(' / ') : fr.invest.quotaDefault}
    </p>
    <button type="button" class="btn-quiet text-sm" onclick={reset}>{fr.invest.quotaReset}</button>
  </div>
</fieldset>
