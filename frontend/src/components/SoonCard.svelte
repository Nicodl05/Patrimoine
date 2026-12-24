<script lang="ts">
  import type { Snippet } from 'svelte';
  import { fr } from '../lib/i18n/fr';
  import type { IconName } from '../lib/icons';
  import IconTile from './IconTile.svelte';

  let { icon, title, children }: { icon: IconName; title: string; children: Snippet } = $props();
</script>

<section class="card">
  <div class="flex flex-wrap items-center gap-3">
    <span class="text-muted"><IconTile {icon} /></span>
    <h2 class="card-title min-w-0 flex-1">{title}</h2>
    <span class="rounded-[10px] bg-soft px-3 py-1 text-sm text-muted">{fr.soon}</span>
  </div>
  {@render children()}
</section>
