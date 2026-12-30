<script lang="ts">
  import type { CastleCatalogEntry } from '$lib/models/castle';
  import { boundsOfPoints, placementCorners, placementOutline, placementsFromPreset, structureGlyphKind } from '$lib/editor/castlePlan';
  import { DEFAULT_MASONRY } from '$lib/models/castle';
  import CastleIcon from './CastleIcon.svelte';

  // Whole-castle presets as cards: a mini plan when the preset declares its
  // structures, otherwise a castle drawing. "habitat_*" presets get a tube badge.
  let {
    presets,
    structures,
    selected = '',
    onPick
  }: {
    presets: CastleCatalogEntry[];
    structures: CastleCatalogEntry[];
    selected?: string;
    onPick: (preset: CastleCatalogEntry) => void;
  } = $props();

  let cards = $derived(
    presets.map((p) => {
      const items = placementsFromPreset(p, structures, DEFAULT_MASONRY);
      const shapes = items.map((it) => {
        const entry = structures.find((s) => s.id === it.structure.structure);
        const o = placementOutline(it, DEFAULT_MASONRY, entry);
        return { it, o, kind: structureGlyphKind(it.structure.structure, entry?.group ?? ''), corners: placementCorners(it, o) };
      });
      const b = boundsOfPoints(shapes.flatMap((s) => s.corners), 6);
      return { p, shapes, b, habitat: /habitat/i.test(p.id) || /habitat/i.test(p.group) };
    })
  );
</script>

{#if cards.length}
  <div class="cpp" role="group" aria-label="Castelli pronti">
    {#each cards as c (c.p.id)}
      <button type="button" class="cpp-card" class:active={selected === c.p.id} title={c.p.description} onclick={() => onPick(c.p)}>
        {#if c.shapes.length}
          <svg width="86" height="58" viewBox="{c.b.minX} {-c.b.maxY} {c.b.maxX - c.b.minX} {c.b.maxY - c.b.minY}" aria-hidden="true">
            <g transform="scale(1 -1)">
              {#each c.shapes as s, i (i)}
                {#if s.o.kind === 'circle'}
                  <circle cx={s.it.x} cy={s.it.y} r={s.o.r} fill="#dcc08c" stroke="#5b4327" vector-effect="non-scaling-stroke" />
                {:else}
                  <rect
                    x={-s.o.w / 2}
                    y={-s.o.h / 2}
                    width={s.o.w}
                    height={s.o.h}
                    transform="translate({s.it.x} {s.it.y}) rotate({s.it.rotation})"
                    fill={s.kind === 'moat' || s.kind === 'moat_corner' ? '#2f7f96' : s.kind === 'gate' ? '#c9a46c' : '#cfb07a'}
                    stroke="#5b4327"
                    vector-effect="non-scaling-stroke"
                  />
                {/if}
              {/each}
            </g>
          </svg>
        {:else}
          <span class="cpp-icon"><CastleIcon name="castle" size={38} /></span>
        {/if}
        <b>{c.p.label}</b>
        {#if c.habitat}<small class="cpp-badge">habitat · tubi</small>{:else if c.p.group && c.p.group !== 'Altro'}<small>{c.p.group}</small>{/if}
      </button>
    {/each}
  </div>
{:else}
  <p class="cpp-empty">Nessun castello pronto disponibile dal server: usa la costruzione rapida o componi la pianta qui sotto.</p>
{/if}

<style>
  .cpp {
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: 104px;
    gap: 5px;
    overflow-x: auto;
    padding-bottom: 3px;
  }
  .cpp-card {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 5px 4px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    border-radius: 9px;
  }
  .cpp-card:hover {
    border-color: #8a6a3a;
  }
  .cpp-card.active {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 16%, #2a2119);
    box-shadow: 0 0 12px -4px var(--c-glow, #ffc861);
  }
  .cpp-icon {
    display: grid;
    place-items: center;
    width: 86px;
    height: 58px;
    color: var(--c-gold, #e6b04f);
  }
  .cpp-card b {
    font-size: 10.5px;
    text-align: center;
    line-height: 1.2;
    color: #fff1d8;
  }
  .cpp-card small {
    font-size: 9px;
    color: var(--c-muted, #a8957a);
  }
  .cpp-badge {
    color: #bfe3f2 !important;
  }
  .cpp-empty {
    margin: 0;
    font-size: 10px;
    color: var(--c-muted, #a8957a);
  }
</style>
