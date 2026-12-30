<script lang="ts">
  import type { TrackPlan } from '$lib/models/track';
  import { boundsOf, levelsFor, mixHex, planXY, polyline } from '$lib/editor/trackPlan';
  import TrackIcon from './TrackIcon.svelte';

  // 2D plan of a whole circuit: pan (drag) / zoom (wheel or buttons), joints with
  // height labels, start marker, closure indicator, click to select a piece.
  let {
    plan,
    color = '#69c7b2',
    deckWidth = 40,
    heightStep = 0,
    selected = -1,
    height = 260,
    approximate = false,
    loading = false,
    onSelect
  }: {
    plan: TrackPlan | null;
    color?: string;
    deckWidth?: number;
    heightStep?: number;
    selected?: number;
    height?: number;
    approximate?: boolean;
    loading?: boolean;
    onSelect?: (index: number) => void;
  } = $props();

  type Box = { x: number; y: number; w: number; h: number };

  let clientWidth = $state(400);
  let view = $state<Box>({ x: -200, y: -150, w: 400, h: 300 });
  let autoFit = $state(true);
  let svgEl = $state<SVGSVGElement | null>(null);

  let pieces = $derived(
    (plan?.pieces ?? []).map((p, i) => ({
      index: i,
      label: p.label,
      pts: p.points.map(planXY),
      start: p.start,
      end: p.end
    }))
  );
  let contentBounds = $derived(boundsOf(pieces.flatMap((p) => p.pts), deckWidth * 1.2 + 20));
  let zMax = $derived(Math.max(0, ...(plan?.pieces ?? []).flatMap((p) => [p.start[2], p.end[2]])));
  let pxPerUnit = $derived(clientWidth / Math.max(view.w, 1));
  let unit = $derived(1 / pxPerUnit); // world units per screen pixel

  function fitBox(): Box {
    const b = contentBounds;
    const w = Math.max(b.maxX - b.minX, 80);
    const h = Math.max(b.maxY - b.minY, 60);
    const aspect = clientWidth / Math.max(height, 1);
    let vw = w;
    let vh = h;
    if (vw / vh < aspect) vw = vh * aspect;
    else vh = vw / aspect;
    const cx = (b.minX + b.maxX) / 2;
    const cy = (b.minY + b.maxY) / 2;
    return { x: cx - vw / 2, y: cy - vh / 2, w: vw, h: vh };
  }

  $effect(() => {
    // refit while the user has not moved the view
    void contentBounds;
    void clientWidth;
    void height;
    if (autoFit) view = fitBox();
  });

  function fit() {
    autoFit = true;
    view = fitBox();
  }

  function toWorld(clientX: number, clientY: number) {
    const r = svgEl?.getBoundingClientRect();
    if (!r || !r.width || !r.height) return { x: view.x + view.w / 2, y: view.y + view.h / 2 };
    return { x: view.x + ((clientX - r.left) / r.width) * view.w, y: view.y + ((clientY - r.top) / r.height) * view.h };
  }

  function zoomAt(factor: number, cx: number, cy: number) {
    const w = Math.min(Math.max(view.w * factor, 40), 40000);
    const k = w / view.w;
    view = { x: cx - (cx - view.x) * k, y: cy - (cy - view.y) * k, w, h: view.h * k };
    autoFit = false;
  }

  function onWheel(e: WheelEvent) {
    e.preventDefault();
    const p = toWorld(e.clientX, e.clientY);
    zoomAt(Math.exp(e.deltaY * 0.0015), p.x, p.y);
  }

  let drag: { id: number; x: number; y: number; vx: number; vy: number; moved: boolean } | null = null;
  let suppressClick = false;

  function onPointerDown(e: PointerEvent) {
    if (e.button !== 0) return;
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, moved: false };
    suppressClick = false;
  }

  function onPointerMove(e: PointerEvent) {
    if (!drag || drag.id !== e.pointerId) return;
    const dx = e.clientX - drag.x;
    const dy = e.clientY - drag.y;
    if (!drag.moved && Math.hypot(dx, dy) < 4) return;
    if (!drag.moved) {
      drag.moved = true;
      svgEl?.setPointerCapture(e.pointerId);
    }
    const r = svgEl?.getBoundingClientRect();
    const k = r && r.width ? view.w / r.width : unit;
    view = { ...view, x: drag.vx - dx * k, y: drag.vy - dy * k };
    autoFit = false;
  }

  function onPointerUp(e: PointerEvent) {
    if (drag?.moved) suppressClick = true;
    if (drag && svgEl?.hasPointerCapture(e.pointerId)) svgEl.releasePointerCapture(e.pointerId);
    drag = null;
  }

  function select(i: number) {
    if (suppressClick) {
      suppressClick = false;
      return;
    }
    onSelect?.(i);
  }

  function onKey(e: KeyboardEvent) {
    const step = view.w * 0.1;
    if (e.key === '+' || e.key === '=') zoomAt(0.8, view.x + view.w / 2, view.y + view.h / 2);
    else if (e.key === '-') zoomAt(1.25, view.x + view.w / 2, view.y + view.h / 2);
    else if (e.key === 'ArrowLeft') view = { ...view, x: view.x - step };
    else if (e.key === 'ArrowRight') view = { ...view, x: view.x + step };
    else if (e.key === 'ArrowUp') view = { ...view, y: view.y - step };
    else if (e.key === 'ArrowDown') view = { ...view, y: view.y + step };
    else if (e.key === '0') fit();
    else return;
    if (e.key !== '0') autoFit = false;
    e.preventDefault();
  }

  // grid + scale bar sized to the current zoom
  let gridStep = $derived.by(() => {
    const target = 60 * unit;
    for (const s of [10, 20, 50, 100, 200, 500, 1000, 2000]) if (s >= target) return s;
    return 5000;
  });

  function heightFill(z: number): string {
    if (zMax <= 0) return color;
    const t = Math.min(1, z / zMax);
    return mixHex(color, '#e8f4ff', 0.45 * (1 - t));
  }

  // joints: one per piece start + final end (dedup the closing one)
  let joints = $derived.by(() => {
    const out: { x: number; y: number; z: number; yaw: number; first: boolean }[] = [];
    pieces.forEach((p, i) => out.push({ x: p.start[0], y: -p.start[1], z: p.start[2], yaw: p.start[3], first: i === 0 }));
    const last = pieces[pieces.length - 1];
    if (last && !plan?.closed) out.push({ x: last.end[0], y: -last.end[1], z: last.end[2], yaw: last.end[3], first: false });
    return out;
  });

  let closure = $derived.by(() => {
    if (!plan || !pieces.length || plan.closed) return null;
    const first = pieces[0];
    const last = pieces[pieces.length - 1];
    return { x1: last.end[0], y1: -last.end[1], x2: first.start[0], y2: -first.start[1] };
  });

  let startArrow = $derived.by(() => {
    const p = pieces[0];
    if (!p) return '';
    const a = (-p.start[3] * Math.PI) / 180;
    const s = Math.max(deckWidth * 0.7, 10 * unit);
    const x = p.start[0];
    const y = -p.start[1];
    const pts = [
      [x + Math.cos(a) * s * 0.9, y + Math.sin(a) * s * 0.9],
      [x + Math.cos(a + 2.4) * s * 0.5, y + Math.sin(a + 2.4) * s * 0.5],
      [x + Math.cos(a - 2.4) * s * 0.5, y + Math.sin(a - 2.4) * s * 0.5]
    ];
    return `M${pts.map((q) => q.map((v) => v.toFixed(2)).join(' ')).join(' L')} Z`;
  });
</script>

<div class="tpv" style="height:{height}px" bind:clientWidth>
  {#if pieces.length}
    <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
    <svg
      bind:this={svgEl}
      class="tpv-svg"
      viewBox="{view.x} {view.y} {view.w} {view.h}"
      preserveAspectRatio="xMidYMid meet"
      role="application"
      aria-label="Pianta del circuito: trascina per spostare, rotellina per zoom, clic su un pezzo per selezionarlo"
      tabindex="0"
      onwheel={onWheel}
      onpointerdown={onPointerDown}
      onpointermove={onPointerMove}
      onpointerup={onPointerUp}
      onpointercancel={onPointerUp}
      onkeydown={onKey}
    >
      <defs>
        <pattern id="tpv-grid" width={gridStep} height={gridStep} patternUnits="userSpaceOnUse">
          <path d="M{gridStep} 0 L0 0 0 {gridStep}" fill="none" stroke="#24364a" stroke-width={unit} />
        </pattern>
      </defs>
      <rect x={view.x} y={view.y} width={view.w} height={view.h} fill="url(#tpv-grid)" />
      <line x1={-12 * unit} x2={12 * unit} y1="0" y2="0" stroke="#3d566f" stroke-width={unit} />
      <line y1={-12 * unit} y2={12 * unit} x1="0" x2="0" stroke="#3d566f" stroke-width={unit} />

      {#each pieces as p (p.index)}
        {@const d = polyline(p.pts)}
        {@const z = (p.start[2] + p.end[2]) / 2}
        <g class="tpv-piece" class:sel={p.index === selected}>
          {#if z > 0.01}
            <path d={d} transform="translate({4 * unit} {5 * unit})" stroke="#000" stroke-opacity=".35" stroke-width={deckWidth} fill="none" stroke-linecap="butt" stroke-linejoin="round" />
          {/if}
          <path d={d} stroke={heightFill(z)} stroke-opacity={p.index === selected ? 0.75 : 0.42} stroke-width={deckWidth} fill="none" stroke-linecap="butt" stroke-linejoin="round" />
          <path d={d} stroke={p.index === selected ? '#ffffff' : '#e8f1f8'} stroke-opacity=".9" stroke-width={Math.max(1.6 * unit, deckWidth * 0.06)} fill="none" stroke-linejoin="round" />
          {#if p.index === selected}
            <path d={d} stroke="#ffd166" stroke-width={2 * unit} fill="none" stroke-dasharray="{6 * unit} {4 * unit}" />
          {/if}
          <!-- svelte-ignore a11y_click_events_have_key_events -->
          <path
            class="tpv-hit"
            d={d}
            stroke="transparent"
            stroke-width={Math.max(deckWidth, 14 * unit)}
            fill="none"
            role="button"
            tabindex="-1"
            aria-label="Pezzo {p.index + 1}: {p.label}"
            onclick={() => select(p.index)}
          >
            <title>{p.index + 1}. {p.label}</title>
          </path>
        </g>
      {/each}

      {#if closure}
        <line x1={closure.x1} y1={closure.y1} x2={closure.x2} y2={closure.y2} stroke="#ef6b73" stroke-width={2 * unit} stroke-dasharray="{5 * unit} {4 * unit}" />
      {/if}

      <path d={startArrow} fill="#ffd166" stroke="#101820" stroke-width={unit} />

      {#each joints as j, i (i)}
        {@const lv = levelsFor(j.z, heightStep)}
        <g>
          <circle cx={j.x} cy={j.y} r={4 * unit} fill="#0f1720" stroke={j.z > 0.01 ? '#ffd166' : '#9fb8cf'} stroke-width={1.5 * unit} />
          {#if j.z > 0.01}
            <g transform="translate({j.x + 7 * unit} {j.y - 7 * unit})">
              <rect x="0" y={-9 * unit} width={(heightStep > 0 ? 20 : 34) * unit} height={12 * unit} rx={3 * unit} fill="#2a2414" stroke="#c99c45" stroke-width={0.8 * unit} />
              <text x={(heightStep > 0 ? 10 : 17) * unit} y={0} font-size={9 * unit} text-anchor="middle" fill="#fce4a7" font-weight="700">
                {heightStep > 0 ? `↑${lv}` : `${Math.round(j.z)}`}
              </text>
            </g>
          {/if}
        </g>
      {/each}
    </svg>

    <div class="tpv-overlay tl">
      {#if plan?.closed}
        <span class="tpv-badge ok"><TrackIcon name="closed" size={13} /> Circuito chiuso</span>
      {:else if plan}
        <span class="tpv-badge warn" title="Distanza fra la fine dell’ultimo pezzo e l’inizio del primo">
          <TrackIcon name="open" size={13} /> Aperto · {plan.closure_gap.toFixed(0)} mm · {plan.closure_yaw.toFixed(0)}°
        </span>
      {/if}
      {#if approximate}<span class="tpv-badge info" title="Pezzi con forma personalizzata: disegno aggiornato dal server">bozza</span>{/if}
      {#if loading}<span class="tpv-badge info">aggiorno…</span>{/if}
    </div>
    <div class="tpv-overlay tr">
      <button type="button" class="mini" title="Zoom avanti" onclick={() => zoomAt(0.8, view.x + view.w / 2, view.y + view.h / 2)}>+</button>
      <button type="button" class="mini" title="Zoom indietro" onclick={() => zoomAt(1.25, view.x + view.w / 2, view.y + view.h / 2)}>−</button>
      <button type="button" class="mini" title="Inquadra tutto" onclick={fit}><TrackIcon name="fit" size={13} /></button>
    </div>
    <div class="tpv-overlay bl">
      <span class="tpv-scale"><i style="width:{gridStep * pxPerUnit}px"></i>{gridStep} mm</span>
    </div>
    {#if heightStep > 0 && zMax > 0}
      <div class="tpv-overlay br"><span class="tpv-legend"><b>↑n</b> = livelli di sostegno ({heightStep} mm l’uno)</span></div>
    {/if}
  {:else}
    <div class="tpv-empty">
      <TrackIcon name="layout" size={28} />
      <p>Il circuito è vuoto. Scegli un esempio o aggiungi pezzi dal catalogo.</p>
    </div>
  {/if}
</div>

<style>
  .tpv {
    position: relative;
    background: radial-gradient(circle at 30% 20%, #15212d, #0e161f 70%);
    border: 1px solid #2c3e52;
    border-radius: 8px;
    overflow: hidden;
    user-select: none;
  }
  .tpv-svg {
    display: block;
    width: 100%;
    height: 100%;
    cursor: grab;
    touch-action: none;
    outline: none;
  }
  .tpv-svg:active {
    cursor: grabbing;
  }
  .tpv-svg:focus-visible {
    box-shadow: inset 0 0 0 2px #4fa991;
  }
  .tpv-hit {
    cursor: pointer;
  }
  .tpv-piece:hover path:first-child {
    stroke-opacity: 0.6;
  }
  .tpv-overlay {
    position: absolute;
    display: flex;
    gap: 4px;
    align-items: center;
    pointer-events: none;
  }
  .tpv-overlay > * {
    pointer-events: auto;
  }
  .tl {
    top: 6px;
    left: 6px;
    flex-wrap: wrap;
  }
  .tr {
    top: 6px;
    right: 6px;
  }
  .tr .mini {
    width: 26px;
    height: 24px;
    padding: 0;
    display: grid;
    place-items: center;
    background: #1b2734ee;
  }
  .bl {
    bottom: 6px;
    left: 8px;
  }
  .br {
    bottom: 6px;
    right: 8px;
  }
  .tpv-badge {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    font-size: 10px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 999px;
    border: 1px solid;
  }
  .tpv-badge.ok {
    background: #1b3831e6;
    border-color: #4fa991;
    color: #bff5e6;
  }
  .tpv-badge.warn {
    background: #421f22e6;
    border-color: #cf5f66;
    color: #ffc4c8;
  }
  .tpv-badge.info {
    background: #1d3042e6;
    border-color: #5a9bd5;
    color: #c5e4ff;
  }
  .tpv-scale {
    display: inline-flex;
    flex-direction: column;
    gap: 2px;
    font-size: 9px;
    color: #a9bfd3;
  }
  .tpv-scale i {
    display: block;
    height: 5px;
    border: 1px solid #8fa6bd;
    border-top: 0;
  }
  .tpv-legend {
    font-size: 9.5px;
    color: #c9b37a;
    background: #0f1720cc;
    padding: 2px 6px;
    border-radius: 4px;
  }
  .tpv-empty {
    height: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 6px;
    color: #6f879f;
    text-align: center;
    padding: 16px;
  }
  .tpv-empty p {
    margin: 0;
    font-size: 11px;
    max-width: 260px;
  }
</style>
