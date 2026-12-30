<script lang="ts">
  import type { PaletteGroup, PaletteItem } from '$lib/editor/sceneryFields';

  // Pieces by theme, with their picture.
  let { groups, chosen = '', onPick }: { groups: PaletteGroup[]; chosen?: string; onPick: (item: PaletteItem) => void } = $props();
  const pictures = import.meta.glob('$lib/assets/scenery/*.webp', { eager: true, query: '?url', import: 'default' }) as Record<string, string>;
  const picture = (id: string) => Object.entries(pictures).find(([k]) => k.endsWith(`/${id}.webp`))?.[1];
  let open = $state('');
  let search = $state('');
  let group = $derived(groups.find((g) => g.id === open) ?? groups.find((g) => g.items.some((i) => i.id === chosen)) ?? groups[0]);
  let items = $derived(search.trim() ? groups.flatMap((g) => g.items).filter((i) => `${i.label} ${i.hint}`.toLowerCase().includes(search.trim().toLowerCase())) : group?.items ?? []);
</script>

<div class="themes" role="group" aria-label="Temi">
  {#each groups as g (g.id)}<button type="button" class="mini" class:active={!search && g.id === group?.id} aria-pressed={!search && g.id === group?.id} onclick={() => { open = g.id; search = ''; }}>{g.label}</button>{/each}
</div>
<input type="search" placeholder="Cerca un pezzo…" aria-label="Cerca un pezzo" bind:value={search} />
<div class="grid">
  {#each items as i (i.id)}
    <button type="button" class:active={i.id === chosen} title={i.hint} onclick={() => onPick(i)}>
      {#if picture(i.id)}<img src={picture(i.id)} alt="" loading="lazy" />{/if}
      <span>{i.label}</span>
    </button>
  {:else}<p class="muted">Nessun pezzo con questo nome.</p>{/each}
</div>

<style>
  .themes { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 6px; }
  .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(92px, 1fr)); gap: 6px; margin-top: 6px; max-height: 420px; overflow-y: auto; }
  .grid button { display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 3px; min-height: 44px; padding: 5px; font-size: 11px; line-height: 1.2; text-align: center; }
  .active { border-color: #a9cf6d; background: #2b3820; }
  img { width: 100%; height: 72px; object-fit: contain; }
</style>
