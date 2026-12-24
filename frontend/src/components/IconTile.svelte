<script lang="ts">
  import type { IconName } from '../lib/icons';
  import Icon from './Icon.svelte';

  /** Icon pill; the colour comes from the surrounding box class, else it is muted. */
  let { icon }: { icon: IconName } = $props();
</script>

<span class="flex size-9 shrink-0 items-center justify-center rounded-[10px] bg-soft">
  <Icon name={icon} class="size-5" />
</span>
