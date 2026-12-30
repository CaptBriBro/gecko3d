<script lang="ts">
  import type { CastleCatalogEntry } from '$lib/models/castle';
  import { DECOR_GROUP_META, decorKind, isDecorEntry, isMoatId, type DecorKind } from '$lib/editor/castlePlan';
  import CastleCatalogGrid from './CastleCatalogGrid.svelte';
  import CastleIcon, { type CastleIconName } from './CastleIcon.svelte';
  import CastleStructureGlyph from './CastleStructureGlyph.svelte';

  // Structure catalogue split in: walls & towers · moat · decor & habitat (by decor group).
  let {
    structures,
    selected = '',
    maxHeight = 320,
    onSelect
  }: {
    structures: CastleCatalogEntry[];
    selected?: string;
    maxHeight?: number;
    onSelect: (entry: CastleCatalogEntry) => void;
  } = $props();

  type Tab = 'main' | 'moat' | 'decor';
  const TABS: { id: Tab; label: string; icon: CastleIconName }[] = [
    { id: 'main', label: 'Mura e torri', icon: 'tower' },
    { id: 'moat', label: 'Fossato', icon: 'moat' },
    { id: 'decor', label: 'Decori e habitat', icon: 'banner' }
  ];

  const isMoat = (e: CastleCatalogEntry) => isMoatId(e.id) || /fossat/i.test(e.group);
  let split = $derived({
    main: structures.filter((e) => !isMoat(e) && !isDecorEntry(e)),
    moat: structures.filter(isMoat),
    decor: structures
      .filter((e) => !isMoat(e) && isDecorEntry(e))
      .map((e) => {
        const k = decorKind(e.id, e.group);
        return k && !e.group ? { ...e, group: DECOR_GROUP_META[k].label } : e;
      })
  });

  function tabOf(id: string): Tab {
    if (split.moat.some((e) => e.id === id)) return 'moat';
    if (split.decor.some((e) => e.id === id)) return 'decor';
    return 'main';
  }
  let tab = $state<Tab>('main');
  let lastSelected = '';
  $effect(() => {
    if (selected && selected !== lastSelected) {
      lastSelected = selected;
      tab = tabOf(selected);
    }
  });

  let decorKinds = $derived(
    [...new Set(split.decor.map((e) => decorKind(e.id, e.group)).filter((k): k is DecorKind => !!k))]
  );
</script>

<div class="csc">
  <div class="csc-tabs" role="tablist" aria-label="Sezioni del catalogo">
    {#each TABS as t (t.id)}
      <button type="button" role="tab" aria-selected={tab === t.id} class:active={tab === t.id} onclick={() => (tab = t.id)}>
        <CastleIcon name={t.icon} size={14} />
        {t.label}
        <small>{split[t.id].length}</small>
      </button>
    {/each}
  </div>
  {#if tab === 'decor' && decorKinds.length}
    <p class="csc-legend">{decorKinds.map((k) => DECOR_GROUP_META[k].label).join(' · ')}</p>
  {/if}
  <CastleCatalogGrid
    entries={split[tab]}
    {selected}
    {maxHeight}
    columns={3}
    emptyText={tab === 'moat' ? 'I tratti di fossato non sono ancora disponibili sul server.' : tab === 'decor' ? 'Decori e accessori habitat non sono ancora disponibili sul server.' : 'Le strutture non sono ancora disponibili sul server.'}
    {onSelect}
  >
    {#snippet glyph(e)}
      <CastleStructureGlyph id={e.id} group={e.group} size={54} />
    {/snippet}
  </CastleCatalogGrid>
</div>

<style>
  .csc {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .csc-tabs {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 3px;
  }
  .csc-tabs button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
    padding: 5px 3px;
    font-size: 10.5px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: #e3d2b2;
  }
  .csc-tabs button small {
    font-size: 9px;
    color: var(--c-muted, #a8957a);
  }
  .csc-tabs button.active {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 18%, #2a2119);
    color: #fff3dc;
    font-weight: 600;
  }
  .csc-legend {
    margin: 0;
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
  }
</style>
