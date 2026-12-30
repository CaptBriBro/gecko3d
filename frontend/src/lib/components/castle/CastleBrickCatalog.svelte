<script lang="ts">
  import type { CastleBrickSet, CastleCatalogEntry } from '$lib/models/castle';
  import { entryOutline } from '$lib/editor/castlePlan';
  import CastleBrickGlyph from './CastleBrickGlyph.svelte';
  import CastleCatalogGrid from './CastleCatalogGrid.svelte';

  // Brick catalogue with a drawing per brick shape; ready-made brick sets
  // (catalog → brick_sets) are shown first as large cards.
  let {
    bricks,
    sets = [],
    selected = '',
    maxHeight = 300,
    onSelect
  }: {
    bricks: CastleCatalogEntry[];
    sets?: CastleBrickSet[];
    selected?: string;
    maxHeight?: number;
    onSelect: (entry: CastleCatalogEntry) => void;
  } = $props();

  let setBricks = $derived(new Set(sets.map((s) => s.brick)));
  let shapes = $derived(bricks.filter((b) => !setBricks.has(b.id)));
  let offered = $derived(sets.map((s) => ({ set: s, entry: bricks.find((b) => b.id === s.brick) })).filter((x) => !!x.entry));
</script>

{#if offered.length}
  <div class="cbc-sets" role="group" aria-label="Set di pietre pronti">
    {#each offered as { set, entry } (set.id)}
      <button type="button" class:active={selected === set.brick} aria-pressed={selected === set.brick} title={set.description} onclick={() => entry && onSelect(entry)}>
        <span class="cbc-swatch" style="background:{set.color}"></span>
        <span class="cbc-txt">
          <b>Set · {set.label}</b>
          <small>{set.items.length} forme coordinate: {[...new Set(set.items.map((i) => bricks.find((b) => b.id === i.shape)?.label ?? i.shape))].slice(0, 4).join(', ')}{set.items.length > 4 ? '…' : ''}</small>
        </span>
      </button>
    {/each}
  </div>
{/if}

<CastleCatalogGrid entries={shapes} {selected} {maxHeight} columns={4} emptyText="Il catalogo dei mattoni non è ancora disponibile sul server: puoi comunque disegnare un mattone tuo." {onSelect}>
  {#snippet glyph(e)}
    <CastleBrickGlyph shape={e.id} outline={entryOutline(e)} size={52} />
  {/snippet}
</CastleCatalogGrid>

<style>
  .cbc-sets {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin-bottom: 4px;
  }
  .cbc-sets button {
    display: flex;
    gap: 8px;
    align-items: center;
    text-align: left;
    padding: 6px 8px;
    border-radius: 8px;
    background: var(--c-panel, #241b12);
    border-color: var(--c-line, #4a3b2a);
  }
  .cbc-sets button.active {
    border-color: var(--c-gold, #e6b04f);
    box-shadow: 0 0 0 1px #e6b04f55;
  }
  .cbc-swatch {
    width: 26px;
    height: 26px;
    border-radius: 5px;
    flex: none;
    box-shadow: inset 0 -4px 0 #0003, inset 0 0 0 1px #0004;
  }
  .cbc-txt {
    display: flex;
    flex-direction: column;
  }
  .cbc-txt b {
    font-size: 11.5px;
  }
  .cbc-txt small {
    font-size: 9.5px;
    color: var(--muted);
  }
</style>
