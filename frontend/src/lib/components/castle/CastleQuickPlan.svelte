<script lang="ts" module>
  export type QuickTool = 'edit' | 'draw' | 'gate';
</script>

<script lang="ts">
  import { QUICK_LIMITS, type CastleCatalogEntry, type CastlePlacement, type Masonry, type Moat, type QuickBuild } from '$lib/models/castle';
  import {
    boundsOfPoints,
    centroid,
    clamp,
    decorKind,
    edgeLength,
    offsetPolygon,
    perimeterEdges,
    polygonArea,
    snap,
    structureFootprint,
    type Pt2
  } from '$lib/editor/castlePlan';
  import CastleMoatRing from './CastleMoatRing.svelte';
  import CastlePlanCanvas from './CastlePlanCanvas.svelte';

  // Quick-build plan: draw the castle perimeter on the module grid (click to add
  // points, click the first point to close), drag corners, "+" on an edge to
  // insert, Alt+clic / double clic to delete, gate tool to pick the gate edge.
  // Decor items (lanterns, banners, tube ports…) are draggable markers.
  let {
    quick,
    masonry,
    tower = undefined,
    moat = null,
    decor = [],
    structures = [],
    selectedDecor = -1,
    tool,
    height = 320,
    onChange,
    onTool,
    onDecorSelect,
    onDecorMove
  }: {
    quick: QuickBuild;
    masonry: Masonry;
    tower?: CastleCatalogEntry;
    moat?: Moat | null;
    decor?: CastlePlacement[];
    structures?: CastleCatalogEntry[];
    selectedDecor?: number;
    tool: QuickTool;
    height?: number;
    onChange: (patch: Partial<QuickBuild>) => void;
    onTool: (t: QuickTool) => void;
    onDecorSelect?: (i: number) => void;
    onDecorMove?: (i: number, x: number, y: number) => void;
  } = $props();

  let m = $derived(masonry.module);
  let pts = $derived(quick.perimeter);
  let closed = $derived(quick.closed && pts.length >= 3);
  let edges = $derived(perimeterEdges(pts.length, closed));
  let wallW = $derived(quick.wall_thickness * m);
  let hasTower = $derived(quick.tower !== 'none' && !!quick.tower);
  let roundTower = $derived(!tower || structureFootprint(tower.id, tower) === 'round');
  let tr = $derived(hasTower ? quick.tower_radius : wallW / 2);
  let hover = $state<Pt2 | null>(null);
  let selectedPt = $state(-1);

  let center = $derived(centroid(pts));
  let keepSize = $derived.by(() => {
    const b = boundsOfPoints(pts.map((p) => ({ x: p[0], y: p[1] })));
    return snap(Math.max(4 * m, Math.min(b.maxX - b.minX, b.maxY - b.minY) / 3), m);
  });
  let moatPts = $derived(moat && closed ? offsetPolygon(pts, tr + Math.max(2 * m, 8) + moat.width / 2) : []);
  let gateMid = $derived.by<Pt2 | null>(() => {
    const e = edges[quick.gate_edge];
    if (!e) return null;
    const a = pts[e[0]];
    const b = pts[e[1]];
    return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
  });

  /** intermediate towers on long edges */
  let midTowers = $derived.by(() => {
    if (!hasTower || quick.long_wall_tower_every <= 0) return [];
    const out: Pt2[] = [];
    edges.forEach(([i, j], k) => {
      const a = pts[i];
      const b = pts[j];
      const len = edgeLength(a, b);
      const n = Math.floor(len / quick.long_wall_tower_every);
      for (let s = 1; s <= n; s++) {
        const t = s / (n + 1);
        if (k === quick.gate_edge && Math.abs(t - 0.5) < 0.2) continue;
        out.push([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]);
      }
    });
    return out;
  });

  let contentBounds = $derived.by(() => {
    const all = [...pts, ...moatPts].map((p) => ({ x: p[0], y: p[1] }));
    return boundsOfPoints(all, tr + (moat?.width ?? 0) + m * 3);
  });

  let selfCrossing = $derived(closed && crosses(pts));

  function crosses(p: Pt2[]): boolean {
    const n = p.length;
    const cr = (a: Pt2, b: Pt2, c: Pt2) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    for (let i = 0; i < n; i++) {
      for (let j = i + 2; j < n; j++) {
        if (i === 0 && j === n - 1) continue;
        const a = p[i];
        const b = p[(i + 1) % n];
        const c = p[j];
        const d = p[(j + 1) % n];
        if (cr(a, b, c) * cr(a, b, d) < 0 && cr(c, d, a) * cr(c, d, b) < 0) return true;
      }
    }
    return false;
  }

  const sn = (p: Pt2): Pt2 => [clamp(snap(p[0], m), -5000, 5000), clamp(snap(p[1], m), -5000, 5000)];

  function setPoints(next: Pt2[], extra: Partial<QuickBuild> = {}) {
    onChange({ perimeter: next, ...extra });
  }

  // ---------------------------------------------------------------- drawing new points
  function backgroundClick(p: Pt2) {
    if (tool !== 'draw') {
      selectedPt = -1;
      onDecorSelect?.(-1);
      return;
    }
    const q = sn(p);
    if (pts.length >= 3 && edgeLength(q, pts[0]) < m * 1.5) {
      onChange({ closed: true });
      onTool('edit');
      return;
    }
    if (pts.length && edgeLength(q, pts[pts.length - 1]) < 1e-6) return;
    if (pts.length >= QUICK_LIMITS.points.max) return;
    setPoints([...pts, q], { closed: false, gate_edge: quick.gate_edge >= pts.length ? -1 : quick.gate_edge });
  }

  // ---------------------------------------------------------------- vertex drag
  type Drag = { kind: 'pt' | 'decor'; i: number; id: number; moved: boolean; sx: number; sy: number; dx: number; dy: number };
  let drag: Drag | null = null;

  function startPt(e: PointerEvent, i: number) {
    if (e.button !== 0) return;
    e.stopPropagation();
    if (tool === 'draw' && i === 0 && pts.length >= 3) {
      onChange({ closed: true });
      onTool('edit');
      return;
    }
    if (e.altKey) {
      removePt(i);
      return;
    }
    selectedPt = i;
    drag = { kind: 'pt', i, id: e.pointerId, moved: false, sx: e.clientX, sy: e.clientY, dx: 0, dy: 0 };
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
  }

  function startDecor(e: PointerEvent, i: number, toWorld: (x: number, y: number) => Pt2) {
    if (e.button !== 0 || !onDecorMove) return;
    e.stopPropagation();
    onDecorSelect?.(i);
    const [wx, wy] = toWorld(e.clientX, e.clientY);
    drag = { kind: 'decor', i, id: e.pointerId, moved: false, sx: e.clientX, sy: e.clientY, dx: wx - decor[i].x, dy: wy - decor[i].y };
    (e.currentTarget as Element).setPointerCapture(e.pointerId);
  }

  function dragMove(e: PointerEvent, toWorld: (x: number, y: number) => Pt2) {
    if (!drag || drag.id !== e.pointerId) return;
    if (!drag.moved && Math.hypot(e.clientX - drag.sx, e.clientY - drag.sy) < 3) return;
    drag.moved = true;
    const [wx, wy] = toWorld(e.clientX, e.clientY);
    if (drag.kind === 'pt') {
      const q = sn([wx, wy]);
      const cur = pts[drag.i];
      if (cur && (q[0] !== cur[0] || q[1] !== cur[1])) setPoints(pts.map((p, k) => (k === drag!.i ? q : p)));
    } else {
      const q = sn([wx - drag.dx, wy - drag.dy]);
      const cur = decor[drag.i];
      if (cur && (q[0] !== cur.x || q[1] !== cur.y)) onDecorMove?.(drag.i, q[0], q[1]);
    }
  }

  function dragEnd(e: PointerEvent) {
    if (drag?.id !== e.pointerId) return;
    const el = e.currentTarget as Element;
    if (el.hasPointerCapture(e.pointerId)) el.releasePointerCapture(e.pointerId);
    drag = null;
  }

  function removePt(i: number) {
    if (pts.length <= QUICK_LIMITS.points.min) return;
    const next = pts.filter((_, k) => k !== i);
    const gate = quick.gate_edge === -1 ? -1 : quick.gate_edge >= next.length ? next.length - 1 : quick.gate_edge;
    setPoints(next, { closed: quick.closed && next.length >= 3, gate_edge: next.length >= 2 ? gate : -1 });
    selectedPt = -1;
  }

  function insertOnEdge(e: PointerEvent, k: number) {
    e.stopPropagation();
    if (pts.length >= QUICK_LIMITS.points.max) return;
    const [i, j] = edges[k];
    const a = pts[i];
    const b = pts[j];
    const q = sn([(a[0] + b[0]) / 2, (a[1] + b[1]) / 2]);
    const next = [...pts.slice(0, i + 1), q, ...pts.slice(i + 1)];
    // keep the gate on the same wall (the first half of a split edge)
    const gate = quick.gate_edge > k ? quick.gate_edge + 1 : quick.gate_edge;
    setPoints(next, { gate_edge: gate });
    selectedPt = i + 1;
  }

  function edgeClick(e: PointerEvent, k: number) {
    if (tool !== 'gate') return;
    e.stopPropagation();
    onChange({ gate_edge: quick.gate_edge === k ? -1 : k });
  }

  function key(e: KeyboardEvent): boolean {
    if ((e.key === 'Delete' || e.key === 'Backspace') && selectedPt >= 0) {
      removePt(selectedPt);
      return true;
    }
    if (e.key === 'Escape' && tool !== 'edit') {
      onTool('edit');
      return true;
    }
    if (e.key === 'Enter' && tool === 'draw' && pts.length >= 3) {
      onChange({ closed: true });
      onTool('edit');
      return true;
    }
    return false;
  }

  const DECOR_COLOR: Record<string, string> = {
    roof: '#a8322d',
    door: '#9a6a3c',
    light: '#ffcf73',
    heraldry: '#c0392b',
    wood: '#9a6a3c',
    garden: '#5d8a3a',
    habitat: '#bfe3f2'
  };
  let byId = $derived(new Map(structures.map((s) => [s.id, s])));
  let ccw = $derived(polygonArea(pts) >= 0);
</script>

<CastlePlanCanvas
  bounds={contentBounds}
  module={m}
  {height}
  cursor={tool === 'draw' ? 'crosshair' : tool === 'gate' ? 'pointer' : 'grab'}
  ariaLabel="Perimetro del castello"
  onBackgroundClick={backgroundClick}
  onHover={(p) => (hover = p && tool === 'draw' ? sn(p) : null)}
  onKey={key}
>
  {#snippet children(ctx)}
    {#if moatPts.length >= 3 && moat}
      <CastleMoatRing points={moatPts} width={moat.width} flow={moat.flow} px={ctx.px} gate={gateMid} />
    {/if}

    {#if closed}
      <path d={'M' + pts.map((p) => `${p[0]} ${p[1]}`).join('L') + 'Z'} fill="#3b2c1c" opacity=".7" />
    {/if}

    <!-- walls -->
    {#each edges as [i, j], k (k)}
      {@const a = pts[i]}
      {@const b = pts[j]}
      {@const len = edgeLength(a, b)}
      {@const ang = (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI}
      {@const isGate = k === quick.gate_edge}
      <g transform="translate({a[0]} {a[1]}) rotate({ang})">
        <rect
          class="cqp-wall"
          class:gate-pick={tool === 'gate'}
          x="0"
          y={-wallW / 2}
          width={len}
          height={wallW}
          fill={isGate ? '#d8b77f' : '#cfb07a'}
          stroke={tool === 'gate' ? '#e6b04f' : '#5b4327'}
          stroke-width={ctx.px * (tool === 'gate' ? 2 : 1.2)}
          role="button"
          tabindex="-1"
          aria-label="Muro {k + 1}"
          onpointerdown={(e) => edgeClick(e, k)}
        />
        {#each Array.from({ length: Math.max(0, Math.floor(len / (m * 2)) - 1) }, (_, s) => s) as s (s)}
          <rect x={(s + 0.75) * m * 2} y={(ccw ? -1 : 1) * wallW / 2 - (ccw ? 0 : wallW * 0.35)} width={m} height={wallW * 0.35} fill="#a98a58" pointer-events="none" />
        {/each}
        {#if isGate}
          {@const gw = Math.min(len * 0.6, Math.max(4 * m, wallW * 2.5))}
          <rect x={len / 2 - gw / 2} y={-wallW * 0.9} width={gw} height={wallW * 1.8} fill="#c9a46c" stroke="#5b4327" stroke-width={ctx.px * 1.2} pointer-events="none" />
          <g transform="translate({len / 2} {(ccw ? -1 : 1) * (wallW * 0.9 + m * 1.6)})" pointer-events="none">
            <rect x={-gw * 0.22} y={-m * 1.6} width={gw * 0.44} height={m * 3.2} fill="#9a6a3c" stroke="#4a2f17" stroke-width={ctx.px} />
            {#each [-1, -0.33, 0.33, 1] as t (t)}<path d="M{-gw * 0.22} {t * m * 1.3}h{gw * 0.44}" stroke="#5c3a1c" stroke-width={ctx.px} />{/each}
          </g>
        {/if}
        <text transform="translate({len / 2} {(ccw ? 1 : -1) * (wallW / 2 + ctx.px * 12)}) scale(1 -1) rotate({ang > 90 || ang < -90 ? 180 : 0})" font-size={ctx.px * 10} fill="#e8d3ac" text-anchor="middle" dominant-baseline="middle" stroke="#18120c" stroke-width={ctx.px * 3} paint-order="stroke" pointer-events="none">
          {Math.round((len / m) * 10) / 10} mod · {Math.round(len)} mm{isGate ? ' · porta' : ''}
        </text>
      </g>
    {/each}

    {#if hover && tool === 'draw' && pts.length}
      {@const last = pts[pts.length - 1]}
      <path d="M{last[0]} {last[1]}L{hover[0]} {hover[1]}" stroke="#e6b04f" stroke-width={wallW} stroke-opacity=".35" />
      <circle cx={hover[0]} cy={hover[1]} r={ctx.px * 4} fill="#e6b04f" />
    {/if}

    {#if quick.keep && closed}
      <rect x={center[0] - keepSize / 2} y={center[1] - keepSize / 2} width={keepSize} height={keepSize} fill="#e4c995" stroke="#5b4327" stroke-width={ctx.px * 1.4} pointer-events="none" />
      <path d="M{center[0] - keepSize / 2} {center[1] - keepSize / 2}L{center[0] + keepSize / 2} {center[1] + keepSize / 2}M{center[0] + keepSize / 2} {center[1] - keepSize / 2}L{center[0] - keepSize / 2} {center[1] + keepSize / 2}" stroke="#a8322d" stroke-width={ctx.px * 1.4} pointer-events="none" />
      <text transform="translate({center[0]} {center[1] - keepSize / 2 - ctx.px * 10}) scale(1 -1)" font-size={ctx.px * 10} fill="#fff1d8" text-anchor="middle" pointer-events="none">Mastio</text>
    {/if}

    <!-- towers -->
    {#if hasTower}
      {#each [...pts, ...midTowers] as p, k (k)}
        {#if roundTower}
          <circle cx={p[0]} cy={p[1]} r={tr} fill="#dcc08c" stroke="#5b4327" stroke-width={ctx.px * 1.3} pointer-events="none" />
          <circle cx={p[0]} cy={p[1]} r={tr * 0.3} fill="#a8322d" opacity=".85" pointer-events="none" />
        {:else}
          <rect x={p[0] - tr} y={p[1] - tr} width={tr * 2} height={tr * 2} fill="#dcc08c" stroke="#5b4327" stroke-width={ctx.px * 1.3} pointer-events="none" />
        {/if}
      {/each}
    {/if}

    <!-- decor markers -->
    {#each decor as d, i (i)}
      {@const kind = decorKind(d.structure.structure, byId.get(d.structure.structure)?.group ?? '') ?? 'heraldry'}
      {@const r = Math.max(m * 0.9, ctx.px * 7)}
      <g
        transform="translate({d.x} {d.y}) rotate({d.rotation})"
        class="cqp-decor"
        role="button"
        tabindex="-1"
        aria-label={byId.get(d.structure.structure)?.label ?? d.structure.structure}
        onpointerdown={(e) => startDecor(e, i, ctx.toWorld)}
        onpointermove={(e) => dragMove(e, ctx.toWorld)}
        onpointerup={dragEnd}
        onpointercancel={dragEnd}
      >
        {#if kind === 'light'}<circle r={r * 2.4} fill="#ffcf73" opacity=".2" />{/if}
        <path d="M0 {-r}L{r} 0L0 {r}L{-r} 0z" fill={DECOR_COLOR[kind]} stroke={i === selectedDecor ? '#ffcf73' : '#3a2410'} stroke-width={ctx.px * (i === selectedDecor ? 2.4 : 1.2)} />
      </g>
    {/each}

    <!-- edit handles -->
    {#if tool !== 'gate'}
      {#if tool === 'edit'}
        {#each edges as [i, j], k (k)}
          {@const a = pts[i]}
          {@const b = pts[j]}
          <g class="cqp-insert" role="button" tabindex="-1" aria-label="Aggiungi un angolo sul muro {k + 1}" onpointerdown={(e) => insertOnEdge(e, k)}>
            <circle cx={(a[0] + b[0]) / 2} cy={(a[1] + b[1]) / 2} r={ctx.px * 6} fill="#2a1f15" stroke="#e6b04f" stroke-width={ctx.px * 1.3} />
            <path d="M{(a[0] + b[0]) / 2 - ctx.px * 3} {(a[1] + b[1]) / 2}h{ctx.px * 6}M{(a[0] + b[0]) / 2} {(a[1] + b[1]) / 2 - ctx.px * 3}v{ctx.px * 6}" stroke="#e6b04f" stroke-width={ctx.px * 1.3} />
          </g>
        {/each}
      {/if}
      {#each pts as p, i (i)}
        <circle
          class="cqp-pt"
          class:first={tool === 'draw' && i === 0 && pts.length >= 3}
          cx={p[0]}
          cy={p[1]}
          r={ctx.px * (tool === 'draw' && i === 0 && pts.length >= 3 ? 9 : 7)}
          fill={i === selectedPt ? '#ffcf73' : '#e6b04f'}
          stroke="#2a1f15"
          stroke-width={ctx.px * 1.6}
          role="button"
          tabindex="-1"
          aria-label="Angolo {i + 1}"
          onpointerdown={(e) => startPt(e, i)}
          onpointermove={(e) => dragMove(e, ctx.toWorld)}
          onpointerup={dragEnd}
          onpointercancel={dragEnd}
          ondblclick={() => removePt(i)}
        />
      {/each}
    {/if}

    {#if selfCrossing}
      <text transform="translate({center[0]} {center[1]}) scale(1 -1)" font-size={ctx.px * 12} fill="#ffb27a" text-anchor="middle" stroke="#18120c" stroke-width={ctx.px * 3} paint-order="stroke">Le mura si incrociano!</text>
    {/if}
  {/snippet}
</CastlePlanCanvas>

<style>
  :global(.cqp-pt) {
    cursor: grab;
  }
  :global(.cqp-pt.first) {
    cursor: pointer;
  }
  :global(.cqp-insert) {
    cursor: copy;
  }
  :global(.cqp-wall.gate-pick) {
    cursor: pointer;
  }
  :global(.cqp-wall.gate-pick:hover) {
    fill: #f0d29c;
  }
  :global(.cqp-decor) {
    cursor: grab;
  }
</style>
