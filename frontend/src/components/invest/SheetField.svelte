<script lang="ts">
  /** A labelled text input of a sheet, with the error of the field under it. */
  let {
    id,
    label,
    value = $bindable(),
    error,
    mode,
    type = 'text',
    wide = false,
  }: {
    id: string;
    label: string;
    value: string;
    error?: string | undefined;
    mode?: 'decimal' | 'numeric';
    type?: 'text' | 'date';
    wide?: boolean;
  } = $props();
</script>

<div class={['grid content-end gap-1', wide && 'col-span-full']}>
  <label class="grid gap-1 text-sm text-muted">
    {label}
    <input
      class={['field text-base text-text', mode && 'text-right']}
      {type}
      inputmode={mode}
      maxlength={mode ? 20 : 80}
      autocomplete="off"
      aria-invalid={error ? true : undefined}
      aria-describedby={error ? `fiche-${id}` : undefined}
      bind:value
    />
  </label>
  {#if error}<p id="fiche-{id}" class="text-sm text-bad">{error}</p>{/if}
</div>
