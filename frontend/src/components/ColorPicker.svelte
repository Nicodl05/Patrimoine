<script lang="ts">
  import { MEMBER_COLORS, type MemberColor } from '../lib/colors';
  import { fr } from '../lib/i18n/fr';

  let {
    value = $bindable(),
    legend,
    label = legend,
  }: { value: string; legend: string; label?: string } = $props();

  const group = $props.id();
  // A colour set elsewhere (import, API) stays selectable.
  const colors = $derived(
    MEMBER_COLORS.includes(value as MemberColor) ? MEMBER_COLORS : [...MEMBER_COLORS, value],
  );
  const names: Partial<Record<string, string>> = fr.colors;
  const nameOf = (color: string) => names[color] ?? fr.colors.current;
</script>

<fieldset aria-label={label}>
  <legend class="mb-1 text-sm text-muted">{legend}</legend>
  <div class="grid w-fit grid-cols-4 gap-2">
    {#each colors as color (color)}
      <label class="choice !size-11 !px-0 has-checked:!border-2">
        <input type="radio" class="cover" name={group} value={color} bind:group={value} />
        <!-- SVG fill, not a style attribute: the CSP forbids the latter. -->
        <svg class="size-6" viewBox="0 0 24 24" aria-hidden="true">
          <circle cx="12" cy="12" r="12" fill={color} />
        </svg>
        <span class="sr-only">{nameOf(color)}</span>
      </label>
    {/each}
  </div>
</fieldset>
