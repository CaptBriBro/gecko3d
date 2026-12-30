<script lang="ts">
  import type { CastleCatalogEntry, CastlePlacement, Masonry, Moat } from '$lib/models/castle';
  import {
    PLACEMENT_LIMITS
  } from '$lib/models/castle';
  import {
    boundsOfPoints,
    clamp,
    decorKind,
    isDecorEntry,
    moatRing,
    normalizeAngle,
    placementCorners,
    placementOutline,
    snap,
    structureGlyphKind,
    type Pt,
    type Pt2
  } from '$lib/editor/castlePlan';
  import CastleMoatRing from './CastleMoatRing.svelte';
  import CastlePlanCanvas from './CastlePlanCanvas.svelte';

  // 2D plan of a castle layout: towers, walls, gate, decor and moat. Drag a
  // structure to move it on the module grid, drag the gold handle to rotate (15°
  // steps), click to select, Delete to remove, R to rotate 90°.
  let {
    items,
    structures,
    masonry,
    selected = -1,
    moat = null,
    height = 300,
    onSelect,
    onMove,
    onRotate,
    onRemove
  }: {
    items: CastlePlacement[];
    structures: CastleCatalogEntry[];
    masonry: Masonry;
    selected?: number;
    /** ring moat around the whole castle (layout toggle) */
    moat?: Moat | null;
    height?: number;
    onSelect: (index: number) => void;
    onMove: (index: number, x: number, y: number) => void;
    onRotate: (index: number, deg: number) => void;
    onRemove?: (index: number) => void;
  } = $props();

  let byId = $derived(new Map(structures.map((s) => [s.id, s])));
  let m = $derived(masonry.module);

  let drawn = $derived(
    items.map((p, i) => {
      const entry = byId.get(p.structure.structure);
      const outline = placementOutline(p, masonry, entry);
      const decor = entry ? isDecorEntry(entry) : /^(decor|habitat)_/.test(p.structure.structure);
      return {
        i,
        p,
        entry,
        outline,
        kind: structureGlyphKind(p.structure.structure, entry?.group ?? ''),
        decor: decor ? decorKind(p.structure.structure, entry?.group ?? '') ?? 'heraldry' : null,
        corners: placementCorners(p, outline),
        label: entry?.label ?? p.structure.structure
      };
    })
  );

  let castleBounds = $derived(
    boundsOfPoints(drawn.filter((d) => !d.decor && d.kind !== 'moat' && d.kind !== 'moat_corner').flatMap((d) => d.corners))
  );
  let ring = $derived(moat && items.length ? moatRing(castleBounds, moat, m) : null);
  let ringPts = $derived<Pt2[]>(ring ? [[ring.x, ring.y], [ring.x + ring.w, ring.y], [ring.x + ring.w, ring.y + ring.h], [ring.x, ring.y + ring.h]] : []);
  let gatePt = $derived.by<Pt2 | null>(() => {
    const g = drawn.find((d) => d.kind === 'gate' || d.kind === 'drawbridge');
    return g ? [g.p.x, g.p.y] : null;
  });
  let contentBounds = $derived.by(() => {
    const pts: Pt[] = drawn.flatMap((d) => d.corners);
    if (ring) pts.push({ x: ring.x - ring.stroke, y: ring.y - ring.stroke }, { x: ring.x + ring.w + ring.stroke, y: ring.y + ring.h + ring.stroke });
    return boundsOfPoints(pts, m * 2);
  });

  const FILL: Record<string, string> = {
    wall: '#cfb07a',
    corner: '#cfb07a',
    tower_round: '#dcc08c',
    tower_square: '#dcc08c',
    keep: '#e4c995',
    gate: '#c9a46c',
    drawbridge: '#9a6a3c',
    bridge: '#b89668',
    moat: '#2f7f96',
    moat_corner: '#2f7f96',
    stairs: '#c4a575',
    house: '#d6b886',
    generic: '#c8ad80'
  };
  const DECOR_COLOR: Record<string, string> = {
    roof: '#a8322d',
    door: '#9a6a3c',
    light: '#ffcf73',
    heraldry: '#c0392b',
    wood: '#9a6a3c',
    garden: '#5d8a3a',
    habitat: '#bfe3f2'
  };

  // ---------------------------------------------------------------- drag
  type Drag = { kind: 'move' | 'rotate'; i: number; id: number; dx: number; dy: number; moved: boolean; sx: number; sy: number };
  let drag: Drag | null = null;

  function startMove(e: PointerEvent, i: number, toWorld: (x: number, y: number) => Pt2) {
    if (e.button !== 0) return;
    e.stopPropagation();
    onSelect(i);
    const [wx, wy] = toWorld(e.clientX, e.clientY);
    const p = items[i];
    drag = { kind: 'move', i, id: e.pointerId, dx: wx - p.x, dy: wy - p.y, moved: false, sx: e.clientX, sy: e.clientY };
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
  }

  function startRotate(e: PointerEvent, i: number) {
    if (e.button !== 0) return;
    e.stopPropagation();
    drag = { kind: 'rotate', i, id: e.pointerId, dx: 0, dy: 0, moved: false, sx: e.clientX, sy: e.clientY };
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
  }

  function dragMove(e: PointerEvent, toWorld: (x: number, y: number) => Pt2) {
    if (!drag || drag.id !== e.pointerId) return;
    if (!drag.moved && Math.hypot(e.clientX - drag.sx, e.clientY - drag.sy) < 3) return;
    drag.moved = true;
    const [wx, wy] = toWorld(e.clientX, e.clientY);
    const p = items[drag.i];
    if (!p) return;
    if (drag.kind === 'move') {
      const L = PLACEMENT_LIMITS.xy;
      const x = clamp(snap(wx - drag.dx, m), L.min, L.max);
      const y = clamp(snap(wy - drag.dy, m), L.min, L.max);
      if (x !== p.x || y !== p.y) onMove(drag.i, x, y);
    } else {
      const deg = normalizeAngle(snap((Math.atan2(wy - p.y, wx - p.x) * 180) / Math.PI, 15));
      if (deg !== normalizeAngle(p.rotation)) onRotate(drag.i, deg);
    }
  }

  function dragEnd(e: PointerEvent) {
    if (drag?.id !== e.pointerId) return;
    const el = e.currentTarget as Element;
    if (el.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId);
    drag = null;
  }

  function key(e: KeyboardEvent): boolean {
    if (selected < 0 || !items[selected]) return false;
    if ((e.key === 'Delete' || e.key === 'Backspace') && onRemove) {
      onRemove(selected);
      return true;
    }
    if (e.key === 'r' || e.key === 'R') {
      onRotate(selected, normalizeAngle(items[selected].rotation + (e.shiftKey ? -90 : 90)));
      return true;
    }
    if (e.key === 'Escape') {
      onSelect(-1);
      return true;
    }
    return false;
  }

  function handleDist(o: (typeof drawn)[number]['outline']) {
    return o.kind === 'circle' ? o.r + m * 1.5 : o.w / 2 + m * 1.5;
  }
</script>

<CastlePlanCanvas bounds={contentBounds} module={m} {height} ariaLabel="Pianta del castello: trascina le strutture per spostarle" onBackgroundClick={() => onSelect(-1)} onKey={key}>
  {#snippet children(ctx)}
    {#if ring}
      <CastleMoatRing points={ringPts} width={ring.stroke} flow={moat?.flow ?? 'loop'} px={ctx.px} gate={gatePt} />
    {/if}
    {#each drawn.filter((d) => !d.decor) as d (d.i)}
      {@const sel = d.i === selected}
      <g
        class="cpv-item"
        transform="translate({d.p.x} {d.p.y}) rotate({d.p.rotation})"
        role="button"
        tabindex="-1"
        aria-label={d.label}
        onpointerdown={(e) => startMove(e, d.i, ctx.toWorld)}
        onpointermove={(e) => dragMove(e, ctx.toWorld)}
        onpointerup={dragEnd}
        onpointercancel={dragEnd}
      >
        {#if d.outline.kind === 'circle'}
          <circle r={d.outline.r} fill={FILL[d.kind]} stroke={sel ? '#ffcf73' : '#5b4327'} stroke-width={ctx.px * (sel ? 2.6 : 1.3)} />
          <circle r={Math.max(d.outline.r - d.p.structure.thickness * m, d.outline.r * 0.45)} fill="none" stroke="#8a6a3a" stroke-width={ctx.px} stroke-dasharray="{ctx.px * 3} {ctx.px * 2}" />
          {#if d.p.structure.roof !== 'none'}<circle r={d.outline.r * 0.22} fill="#a8322d" />{/if}
        {:else}
          {@const w = d.outline.w}
          {@const h = d.outline.h}
          <rect x={-w / 2} y={-h / 2} width={w} height={h} rx={d.kind === 'moat' || d.kind === 'moat_corner' ? 0 : Math.min(w, h) * 0.06} fill={FILL[d.kind]} stroke={sel ? '#ffcf73' : '#5b4327'} stroke-width={ctx.px * (sel ? 2.6 : 1.3)} />
          {#if d.kind === 'wall' || d.kind === 'corner'}
            {#each Array.from({ length: Math.max(0, Math.floor(w / (m * 2)) - 1) }, (_, k) => k) as k (k)}
              <rect x={-w / 2 + (k + 0.75) * m * 2} y={h / 2 - Math.min(h, m) * 0.45} width={m} height={Math.min(h, m) * 0.45} fill="#a98a58" />
            {/each}
          {:else if d.kind === 'gate'}
            <path d="M{-w * 0.2} {-h / 2}V{h * 0.1}a{w * 0.2} {w * 0.2} 0 0 0 {w * 0.4} 0V{-h / 2}" fill="#2b1d12" />
            <path d="M{-w * 0.15} {-h / 2 - m * 3}h{w * 0.3}v{m * 3}h{-w * 0.3}z" fill="#9a6a3c" stroke="#4a2f17" stroke-width={ctx.px} />
          {:else if d.kind === 'moat' || d.kind === 'moat_corner'}
            <rect x={-w / 2} y={-d.p.structure.moat.width / 2} width={w} height={d.p.structure.moat.width} fill="#4fa6bd" />
            {#if d.p.structure.moat.flow !== 'still'}
              <path d="M{-m} {-m * 0.6}L{m * 0.6} 0L{-m} {m * 0.6}" fill="none" stroke="#e6f8fd" stroke-width={ctx.px * 2} />
            {/if}
          {:else if d.kind === 'keep' || d.kind === 'tower_square'}
            <rect x={-w / 2 + d.p.structure.thickness * m} y={-h / 2 + d.p.structure.thickness * m} width={Math.max(0, w - 2 * d.p.structure.thickness * m)} height={Math.max(0, h - 2 * d.p.structure.thickness * m)} fill="none" stroke="#8a6a3a" stroke-width={ctx.px} stroke-dasharray="{ctx.px * 3} {ctx.px * 2}" />
            {#if d.p.structure.roof !== 'none'}<path d="M{-w / 2} {-h / 2}L{w / 2} {h / 2}M{w / 2} {-h / 2}L{-w / 2} {h / 2}" stroke="#a8322d" stroke-width={ctx.px * 1.4} />{/if}
          {:else if d.kind === 'drawbridge' || d.kind === 'bridge'}
            {#each Array.from({ length: Math.max(1, Math.floor(w / m)) }, (_, k) => k) as k (k)}
              <path d="M{-w / 2 + (k + 0.5) * (w / Math.max(1, Math.floor(w / m)))} {-h / 2}V{h / 2}" stroke="#5c3a1c" stroke-width={ctx.px} />
            {/each}
          {/if}
          <path d="M0 {-h / 2 - ctx.px * 2}l{ctx.px * -4} {ctx.px * -6}h{ctx.px * 8}z" fill="#ffcf73" opacity={sel ? 1 : 0.45} />
        {/if}
      </g>
    {/each}
    {#each drawn.filter((d) => d.decor) as d (d.i)}
      {@const sel = d.i === selected}
      {@const r = Math.max(m * 0.9, ctx.px * 7)}
      <g
        class="cpv-item"
        transform="translate({d.p.x} {d.p.y}) rotate({d.p.rotation})"
        role="button"
        tabindex="-1"
        aria-label={d.label}
        onpointerdown={(e) => startMove(e, d.i, ctx.toWorld)}
        onpointermove={(e) => dragMove(e, ctx.toWorld)}
        onpointerup={dragEnd}
        onpointercancel={dragEnd}
      >
        {#if d.decor === 'light'}<circle r={r * 2.2} fill="#ffcf73" opacity=".18" />{/if}
        <path d="M0 {-r}L{r} 0L0 {r}L{-r} 0z" fill={DECOR_COLOR[d.decor ?? 'heraldry']} stroke={sel ? '#ffcf73' : '#3a2410'} stroke-width={ctx.px * (sel ? 2.4 : 1.2)} />
      </g>
    {/each}
    {#if selected >= 0 && drawn[selected]}
      {@const d = drawn[selected]}
      {@const dist = handleDist(d.outline)}
      {@const a = (d.p.rotation * Math.PI) / 180}
      <path d="M{d.p.x} {d.p.y}L{d.p.x + Math.cos(a) * dist} {d.p.y + Math.sin(a) * dist}" stroke="#e6b04f" stroke-width={ctx.px * 1.2} stroke-dasharray="{ctx.px * 4} {ctx.px * 3}" />
      <circle
        class="cpv-rot"
        cx={d.p.x + Math.cos(a) * dist}
        cy={d.p.y + Math.sin(a) * dist}
        r={ctx.px * 7}
        fill="#e6b04f"
        stroke="#3a2410"
        stroke-width={ctx.px * 1.5}
        role="button"
        tabindex="-1"
        aria-label="Ruota"
        onpointerdown={(e) => startRotate(e, selected)}
        onpointermove={(e) => dragMove(e, ctx.toWorld)}
        onpointerup={dragEnd}
        onpointercancel={dragEnd}
      />
      <text transform="translate({d.p.x} {d.p.y + dist + ctx.px * 12}) scale(1 -1)" font-size={ctx.px * 11} fill="#fff1d8" text-anchor="middle" stroke="#18120c" stroke-width={ctx.px * 3} paint-order="stroke">
        {d.label} · {Math.round(normalizeAngle(d.p.rotation))}°
      </text>
    {/if}
  {/snippet}
</CastlePlanCanvas>

<style>
  :global(.cpv-item) {
    cursor: grab;
  }
  :global(.cpv-item:active) {
    cursor: grabbing;
  }
  :global(.cpv-rot) {
    cursor: crosshair;
  }
</style>
