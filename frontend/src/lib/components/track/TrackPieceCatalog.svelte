<script lang="ts">
  import type { TrackPieceDef } from '$lib/models/track';
  import { groupPieces, levelsFor, normalizeYaw } from '$lib/editor/trackPlan';
  import TrackIcon from './TrackIcon.svelte';
  import TrackPieceGlyph from './TrackPieceGlyph.svelte';

  let {
    pieces,
    color = '#69c7b2',
    heightStep = 0,
    selected = '',
    actionLabel = '',
    actionTitle = '',
    maxHeight = 0,
    onSelect,
    onAction
  }: {
    pieces: TrackPieceDef[];
    color?: string;
    heightStep?: number;
    selected?: string;
    actionLabel?: string;
    actionTitle?: string;
    maxHeight?: number;
    onSelect: (id: string) => void;
    onAction?: (id: string) => void;
  } = $props();

  let query = $state('');
  let activeGroup = $state('');

  let groups = $derived(groupPieces(pieces));
  let filtered = $derived.by(() => {
    const q = query.trim().toLowerCase();
    return groups
      .filter((g) => !activeGroup || g.group === activeGroup)
      .map((g) => ({
        group: g.group,
        pieces: q
          ? g.pieces.filter((p) => `${p.label} ${p.description} ${p.group}`.toLowerCase().includes(q))
          : g.pieces
      }))
      .filter((g) => g.pieces.length);
  });

  $effect(() => {
    if (activeGroup && !groups.some((g) => g.group === activeGroup)) activeGroup = '';
  });

  function summary(p: TrackPieceDef): string {
    const bits: string[] = [];
    const yaw = normalizeYaw(p.end[3]);
    if (p.path.loop) bits.push('giro della morte');
    else if (Math.abs(yaw) > 0.01) bits.push(`${yaw > 0 ? '↺' : '↻'} ${Math.abs(Math.round(yaw))}° · R ${Math.round(p.path.radius)}`);
    else bits.push(`${Math.round(p.length)} mm`);
    if (Math.abs(p.path.offset) > 0.01) bits.push(`sposta ${Math.round(Math.abs(p.path.offset))} mm`);
    if (Math.abs(p.end[2]) > 0.01) {
      const n = levelsFor(Math.abs(p.end[2]), heightStep);
      bits.push(`${p.end[2] > 0 ? '↑' : '↓'} ${heightStep > 0 ? `${n} liv.` : `${Math.round(Math.abs(p.end[2]))} mm`}`);
    }
    if (Math.abs(p.path.bank) > 0.01) bits.push(`incl. ${Math.round(Math.abs(p.path.bank))}°`);
    if (p.path.twist) bits.push(`avvitamento ${Math.abs(p.path.twist)}°`);
    return bits.join(' · ');
  }

  function endsLabel(p: TrackPieceDef): string {
    if (p.ends.includes('none')) return 'Terminale';
    if (p.ends.length === 2 && p.ends[0] === p.ends[1]) return p.ends[0] === 'male' ? 'Adattatore M-M' : 'Adattatore F-F';
    return '';
  }
</script>

<div class="tpc">
  <div class="tpc-tools">
    <label class="tpc-search">
      <TrackIcon name="search" size={14} />
      <input type="search" placeholder="Cerca un pezzo…" bind:value={query} aria-label="Cerca un pezzo" />
    </label>
    {#if groups.length > 1}
      <div class="tpc-chips" role="tablist" aria-label="Gruppi di pezzi">
        <button type="button" role="tab" aria-selected={!activeGroup} class:active={!activeGroup} onclick={() => (activeGroup = '')}>Tutti</button>
        {#each groups as g (g.group)}
          <button type="button" role="tab" aria-selected={activeGroup === g.group} class:active={activeGroup === g.group} onclick={() => (activeGroup = g.group)}>
            {g.group} <span>{g.pieces.length}</span>
          </button>
        {/each}
      </div>
    {/if}
  </div>

  <div class="tpc-scroll" style={maxHeight ? `max-height:${maxHeight}px` : ''}>
    {#each filtered as g (g.group)}
      <section>
        <h4>{g.group}</h4>
        <div class="tpc-grid">
          {#each g.pieces as p (p.id)}
            {@const ends = endsLabel(p)}
            <div class="tpc-card" class:active={selected === p.id} style="--accent:{color}">
              <button type="button" class="tpc-main" title={p.description || p.label} onclick={() => onSelect(p.id)}>
                <TrackPieceGlyph points={p.points} {color} width={92} />
                <span class="tpc-label">{p.label}</span>
                <span class="tpc-meta">{summary(p)}</span>
                {#if ends}<span class="tpc-badge">{ends}</span>{/if}
              </button>
              {#if onAction && actionLabel}
                <button type="button" class="tpc-action" title={actionTitle || actionLabel} onclick={() => onAction!(p.id)}>
                  <TrackIcon name="plus" size={12} /> {actionLabel}
                </button>
              {/if}
            </div>
          {/each}
        </div>
      </section>
    {:else}
      <p class="tpc-empty">
        {pieces.length ? 'Nessun pezzo corrisponde alla ricerca.' : 'Il catalogo di questa famiglia è vuoto.'}
      </p>
    {/each}
  </div>
</div>

<style>
  .tpc {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .tpc-tools {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .tpc-search {
    flex-direction: row;
    align-items: center;
    gap: 6px;
    margin: 0;
    padding: 0 8px;
    background: #17202b;
    border: 1px solid #3c4a5a;
    border-radius: 6px;
    color: #8fa6bd;
  }
  .tpc-search input {
    border: 0;
    background: transparent;
    padding: 6px 0;
    flex: 1;
    outline: none;
  }
  .tpc-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
  }
  .tpc-chips button {
    font-size: 10.5px;
    padding: 3px 8px;
    border-radius: 999px;
    background: #17212c;
    border-color: #2f4256;
    color: #a9bfd3;
  }
  .tpc-chips button span {
    opacity: 0.6;
    font-size: 9.5px;
  }
  .tpc-chips button.active {
    background: #284640;
    border-color: #4b8f7f;
    color: #eefbf7;
  }
  .tpc-scroll {
    overflow-y: auto;
    padding-right: 2px;
  }
  h4 {
    margin: 6px 0 4px;
    font-size: 10px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: #83b2ac;
  }
  .tpc-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
    gap: 5px;
  }
  .tpc-card {
    display: flex;
    flex-direction: column;
    background: #141d27;
    border: 1px solid #2a3b4e;
    border-radius: 8px;
    overflow: hidden;
    transition: border-color 0.12s, background 0.12s;
  }
  .tpc-card:hover {
    border-color: #41586f;
    background: #17222e;
  }
  .tpc-card.active {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 12%, #141d27);
  }
  .tpc-main {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 6px 5px 5px;
    background: transparent;
    border: 0;
    border-radius: 0;
    text-align: center;
    position: relative;
  }
  .tpc-main:hover {
    background: transparent;
  }
  .tpc-label {
    font-size: 11px;
    font-weight: 600;
    color: #e4eef7;
    line-height: 1.2;
  }
  .tpc-meta {
    font-size: 9.5px;
    color: #8fa6bd;
    line-height: 1.25;
  }
  .tpc-badge {
    position: absolute;
    top: 4px;
    right: 4px;
    font-size: 8.5px;
    padding: 1px 5px;
    border-radius: 999px;
    background: #3a3019;
    border: 1px solid #c99c45;
    color: #fce4a7;
  }
  .tpc-action {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 3px;
    border: 0;
    border-top: 1px solid #2a3b4e;
    border-radius: 0;
    padding: 4px;
    font-size: 10.5px;
    background: #1a2633;
    color: #bfe8dc;
  }
  .tpc-action:hover {
    background: #234038;
  }
  .tpc-empty {
    font-size: 11px;
    color: #8fa6bd;
    text-align: center;
    padding: 14px;
    border: 1px dashed #32465b;
    border-radius: 6px;
  }
</style>
