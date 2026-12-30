<script lang="ts">
  import type { TrackLayoutItem, TrackPieceDef } from '$lib/models/track';
  import TrackIcon from './TrackIcon.svelte';
  import TrackPieceGlyph from './TrackPieceGlyph.svelte';

  // The circuit as an ordered sequence of pieces: select, reorder, duplicate, remove.
  let {
    items,
    pieces,
    color = '#69c7b2',
    selected = -1,
    max = 40,
    heights = [],
    heightStep = 0,
    onSelect,
    onMove,
    onDuplicate,
    onRemove,
    onClear
  }: {
    items: TrackLayoutItem[];
    pieces: TrackPieceDef[];
    color?: string;
    selected?: number;
    max?: number;
    heights?: number[];
    heightStep?: number;
    onSelect: (index: number) => void;
    onMove: (index: number, delta: number) => void;
    onDuplicate: (index: number) => void;
    onRemove: (index: number) => void;
    onClear: () => void;
  } = $props();

  let byId = $derived(new Map(pieces.map((p) => [p.id, p])));
</script>

<div class="tsl">
  <div class="tsl-head">
    <span><b>{items.length}</b> / {max} pezzi</span>
    {#if items.length}
      <button type="button" class="mini" onclick={onClear} title="Svuota il circuito">Svuota</button>
    {/if}
  </div>
  {#if items.length}
    <ol class="tsl-list">
      {#each items as it, i (i)}
        {@const def = byId.get(it.piece)}
        {@const z = heights[i]}
        <li class:active={i === selected} class:missing={!def}>
          <button type="button" class="tsl-main" onclick={() => onSelect(i)} title={def?.description || it.piece}>
            <span class="tsl-n">{i + 1}</span>
            {#if def}
              <TrackPieceGlyph points={def.points} {color} width={36} planHeight={24} showSide={false} />
            {/if}
            <span class="tsl-label">
              {def?.label ?? `«${it.piece}» non trovato`}
              {#if it.path}<em>personalizzato</em>{/if}
            </span>
            {#if z !== undefined && z > 0.01}
              <span class="tsl-z" title="Quota di partenza">↑{heightStep > 0 ? Math.round(z / heightStep) : Math.round(z)}</span>
            {/if}
          </button>
          {#if i === selected}
            <span class="tsl-actions">
              <button type="button" class="mini" title="Sposta prima" disabled={i === 0} onclick={() => onMove(i, -1)}><TrackIcon name="up" size={12} /></button>
              <button type="button" class="mini" title="Sposta dopo" disabled={i === items.length - 1} onclick={() => onMove(i, 1)}><TrackIcon name="down" size={12} /></button>
              <button type="button" class="mini" title="Duplica" disabled={items.length >= max} onclick={() => onDuplicate(i)}><TrackIcon name="duplicate" size={12} /></button>
              <button type="button" class="mini danger" title="Rimuovi" onclick={() => onRemove(i)}><TrackIcon name="trash" size={12} /></button>
            </span>
          {/if}
        </li>
      {/each}
    </ol>
  {:else}
    <p class="tsl-empty">Nessun pezzo. Parti da un esempio qui sopra oppure premi <b>Aggiungi</b> su un pezzo del catalogo.</p>
  {/if}
</div>

<style>
  .tsl {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .tsl-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 10.5px;
    color: #9fb8cf;
  }
  .tsl-list {
    list-style: none;
    margin: 0;
    padding: 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
    max-height: 220px;
    overflow-y: auto;
  }
  li {
    display: flex;
    align-items: center;
    gap: 4px;
    border: 1px solid #243444;
    border-radius: 6px;
    background: #131c26;
  }
  li.active {
    border-color: #ffd166;
    background: #1d2733;
  }
  li.missing {
    border-color: #a94f56;
  }
  .tsl-main {
    flex: 1;
    display: flex;
    align-items: center;
    gap: 6px;
    min-width: 0;
    background: transparent;
    border: 0;
    padding: 2px 6px;
    text-align: left;
  }
  .tsl-main:hover {
    background: transparent;
  }
  .tsl-n {
    font-size: 9.5px;
    color: #7f95ab;
    width: 16px;
    text-align: right;
    font-variant-numeric: tabular-nums;
  }
  .tsl-label {
    flex: 1;
    font-size: 11px;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .tsl-label em {
    font-style: normal;
    font-size: 9px;
    margin-left: 4px;
    padding: 0 5px;
    border-radius: 999px;
    background: #1d3042;
    border: 1px solid #5a9bd5;
    color: #c5e4ff;
  }
  .tsl-z {
    font-size: 9.5px;
    font-weight: 700;
    color: #fce4a7;
    background: #2a2414;
    border: 1px solid #c99c45;
    border-radius: 4px;
    padding: 0 4px;
  }
  .tsl-actions {
    display: flex;
    gap: 2px;
    padding-right: 3px;
  }
  .tsl-actions .mini {
    padding: 3px 5px;
    display: grid;
    place-items: center;
  }
  .tsl-actions .danger:hover {
    background: #47292e;
    border-color: #945158;
  }
  .tsl-empty {
    margin: 0;
    font-size: 10.5px;
    color: #8296ab;
    padding: 10px;
    border: 1px dashed #32465b;
    border-radius: 6px;
    text-align: center;
    line-height: 1.4;
  }
</style>
