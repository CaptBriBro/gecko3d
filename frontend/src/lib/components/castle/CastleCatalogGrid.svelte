<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { CastleCatalogEntry } from '$lib/models/castle';
  import { groupEntries } from '$lib/editor/castlePlan';
  import TrackIcon from '../track/TrackIcon.svelte';

  // Searchable catalogue grid grouped by `group`; the drawing of each card comes from `glyph`.
  let {
    entries,
    selected = '',
    glyph,
    maxHeight = 360,
    columns = 3,
    emptyText = 'Il catalogo è vuoto: il server non offre ancora questi elementi.',
    searchable = true,
    onSelect
  }: {
    entries: CastleCatalogEntry[];
    selected?: string;
    glyph: Snippet<[CastleCatalogEntry]>;
    maxHeight?: number;
    columns?: number;
    emptyText?: string;
    searchable?: boolean;
    onSelect: (entry: CastleCatalogEntry) => void;
  } = $props();

  let query = $state('');
  let filtered = $derived.by(() => {
    const q = query.trim().toLowerCase();
    if (!q) return entries;
    return entries.filter((e) => `${e.label} ${e.description} ${e.group} ${e.id}`.toLowerCase().includes(q));
  });
  let groups = $derived(groupEntries(filtered));
</script>

<div class="ccg">
  {#if searchable && entries.length > 8}
    <label class="ccg-search">
      <TrackIcon name="search" size={13} />
      <input type="search" placeholder="Cerca…" bind:value={query} aria-label="Cerca nel catalogo" />
    </label>
  {/if}
  {#if !entries.length}
    <p class="ccg-empty">{emptyText}</p>
  {:else if !filtered.length}
    <p class="ccg-empty">Nessun risultato per «{query}».</p>
  {:else}
    <div class="ccg-scroll" style={maxHeight ? `max-height:${maxHeight}px` : ''}>
      {#each groups as g (g.group)}
        {#if groups.length > 1}<h5 class="ccg-group">{g.group}</h5>{/if}
        <div class="ccg-grid" style="grid-template-columns:repeat({columns}, minmax(0, 1fr))">
          {#each g.entries as e (e.id)}
            <button type="button" class="ccg-card" class:active={selected === e.id} aria-pressed={selected === e.id} title={e.description || e.label} onclick={() => onSelect(e)}>
              {@render glyph(e)}
              <span class="ccg-label">{e.label}</span>
            </button>
          {/each}
        </div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .ccg {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .ccg-search {
    flex-direction: row;
    align-items: center;
    gap: 5px;
    margin: 0;
    padding: 0 6px;
    background: #1d1712;
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 6px;
  }
  .ccg-search input {
    border: 0;
    background: transparent;
    flex: 1;
    padding: 5px 2px;
  }
  .ccg-scroll {
    overflow-y: auto;
    padding-right: 2px;
  }
  .ccg-group {
    margin: 6px 0 3px;
    font-size: 9.5px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: var(--c-gold, #e6b04f);
  }
  .ccg-grid {
    display: grid;
    gap: 4px;
  }
  .ccg-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 1px;
    padding: 5px 3px 4px;
    background: var(--c-panel-2, #2a2119);
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 8px;
    min-width: 0;
  }
  .ccg-card:hover {
    border-color: #8a6a3a;
    background: #33281d;
  }
  .ccg-card.active {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 16%, #2a2119);
    box-shadow: 0 0 10px -3px var(--c-glow, #ffc861);
  }
  .ccg-label {
    font-size: 10px;
    line-height: 1.2;
    text-align: center;
    color: #f0e1c4;
    max-width: 100%;
    overflow: hidden;
    text-overflow: ellipsis;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    line-clamp: 2;
    -webkit-box-orient: vertical;
  }
  .ccg-empty {
    margin: 0;
    font-size: 10.5px;
    color: var(--c-muted, #a8957a);
    padding: 8px;
    border: 1px dashed var(--c-border, #4a3b2a);
    border-radius: 6px;
  }
</style>
