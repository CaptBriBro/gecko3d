<script lang="ts" module>
  import type { Pt2 } from '$lib/editor/castlePlan';

  /** Passed to the plan content: world units are mm, Y up. */
  export interface PlanCtx {
    /** world mm per screen pixel */
    px: number;
    toWorld: (clientX: number, clientY: number) => Pt2;
    module: number;
  }
</script>

<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { Bounds2D } from '$lib/editor/castlePlan';
  import TrackIcon from '../track/TrackIcon.svelte';

  // Shared 2D plan surface of the castle builder: module grid, pan (drag on empty
  // space), zoom (wheel / buttons), auto-fit, world coordinates in mm with Y up.
  let {
    bounds,
    module,
    height = 300,
    cursor = 'grab',
    ariaLabel = 'Pianta del castello',
    children,
    toolbar,
    onBackgroundClick,
    onHover,
    onKey
  }: {
    bounds: Bounds2D;
    module: number;
    height?: number;
    cursor?: string;
    ariaLabel?: string;
    children: Snippet<[PlanCtx]>;
    toolbar?: Snippet;
    onBackgroundClick?: (pt: Pt2, e: PointerEvent) => void;
    onHover?: (pt: Pt2 | null) => void;
    onKey?: (e: KeyboardEvent) => boolean | void;
  } = $props();

  type Box = { x: number; y: number; w: number; h: number };
  const uid = $props.id();

  let svgEl = $state<SVGSVGElement | null>(null);
  let worldEl = $state<SVGGElement | null>(null);
  let clientWidth = $state(400);
  let view = $state<Box>({ x: -150, y: -110, w: 300, h: 220 });
  let autoFit = $state(true);

  let px = $derived(view.w / Math.max(clientWidth, 1));
  let viewBox = $derived(`${view.x} ${-(view.y + view.h)} ${view.w} ${view.h}`);
  let modulePx = $derived(module / px);
  let majorStep = $derived(module * (modulePx < 4 ? 10 : 5));

  function fitBox(): Box {
    const b = bounds;
    const w = Math.max(b.maxX - b.minX, module * 8);
    const h = Math.max(b.maxY - b.minY, module * 6);
    const aspect = clientWidth / Math.max(height, 1);
    let vw = w * 1.12;
    let vh = h * 1.12;
    if (vw / vh < aspect) vw = vh * aspect;
    else vh = vw / aspect;
    const cx = (b.minX + b.maxX) / 2;
    const cy = (b.minY + b.maxY) / 2;
    return { x: cx - vw / 2, y: cy - vh / 2, w: vw, h: vh };
  }

  $effect(() => {
    void bounds;
    void clientWidth;
    void height;
    if (autoFit) view = fitBox();
  });

  function fit() {
    autoFit = true;
    view = fitBox();
  }

  function toWorld(clientX: number, clientY: number): Pt2 {
    const m = worldEl?.getScreenCTM();
    if (!m) return [view.x + view.w / 2, view.y + view.h / 2];
    const p = new DOMPoint(clientX, clientY).matrixTransform(m.inverse());
    return [p.x, p.y];
  }

  function zoomAt(factor: number, cx: number, cy: number) {
    const w = Math.min(Math.max(view.w * factor, module * 4), 20000);
    const k = w / view.w;
    view = { x: cx - (cx - view.x) * k, y: cy - (cy - view.y) * k, w, h: view.h * k };
    autoFit = false;
  }

  function zoomCenter(factor: number) {
    zoomAt(factor, view.x + view.w / 2, view.y + view.h / 2);
  }

  function onWheel(e: WheelEvent) {
    e.preventDefault();
    const [x, y] = toWorld(e.clientX, e.clientY);
    zoomAt(Math.exp(e.deltaY * 0.0015), x, y);
  }

  let pan: { id: number; x: number; y: number; vx: number; vy: number; moved: boolean } | null = null;

  function onPointerDown(e: PointerEvent) {
    if (e.button !== 0) return;
    pan = { id: e.pointerId, x: e.clientX, y: e.clientY, vx: view.x, vy: view.y, moved: false };
  }

  function onPointerMove(e: PointerEvent) {
    if (onHover) onHover(toWorld(e.clientX, e.clientY));
    if (!pan || pan.id !== e.pointerId) return;
    const dx = e.clientX - pan.x;
    const dy = e.clientY - pan.y;
    if (!pan.moved && Math.hypot(dx, dy) < 4) return;
    if (!pan.moved) {
      pan.moved = true;
      svgEl?.setPointerCapture(e.pointerId);
    }
    const r = svgEl?.getBoundingClientRect();
    const k = r && r.width ? view.w / r.width : px;
    view = { ...view, x: pan.vx - dx * k, y: pan.vy + dy * k };
    autoFit = false;
  }

  function onPointerUp(e: PointerEvent) {
    const p = pan;
    pan = null;
    if (svgEl?.hasPointerCapture(e.pointerId)) svgEl.releasePointerCapture(e.pointerId);
    if (p && !p.moved && p.id === e.pointerId) onBackgroundClick?.(toWorld(e.clientX, e.clientY), e);
  }

  function keydown(e: KeyboardEvent) {
    if (onKey?.(e)) {
      e.preventDefault();
      return;
    }
    const step = view.w * 0.1;
    if (e.key === '+' || e.key === '=') zoomCenter(0.8);
    else if (e.key === '-') zoomCenter(1.25);
    else if (e.key === 'ArrowLeft') view = { ...view, x: view.x - step };
    else if (e.key === 'ArrowRight') view = { ...view, x: view.x + step };
    else if (e.key === 'ArrowUp') view = { ...view, y: view.y + step };
    else if (e.key === 'ArrowDown') view = { ...view, y: view.y - step };
    else if (e.key === '0') fit();
    else return;
    if (e.key.startsWith('Arrow')) autoFit = false;
    e.preventDefault();
  }
</script>

<div class="cpc" bind:clientWidth style="height:{height}px">
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions (focusable plan: keyboard pan/zoom/edit) -->
  <svg
    bind:this={svgEl}
    class="cpc-svg"
    viewBox={viewBox}
    preserveAspectRatio="xMidYMid meet"
    role="application"
    aria-label={ariaLabel}
    tabindex="0"
    style="cursor:{cursor}"
    onwheel={onWheel}
    onpointerdown={onPointerDown}
    onpointermove={onPointerMove}
    onpointerup={onPointerUp}
    onpointercancel={onPointerUp}
    onpointerleave={() => onHover?.(null)}
    onkeydown={keydown}
  >
    <defs>
      <pattern id="{uid}-minor" width={module} height={module} patternUnits="userSpaceOnUse">
        <path d="M{module} 0H0V{module}" fill="none" stroke="#3b2f22" stroke-width={px * 0.8} />
      </pattern>
      <pattern id="{uid}-major" width={majorStep} height={majorStep} patternUnits="userSpaceOnUse">
        <path d="M{majorStep} 0H0V{majorStep}" fill="none" stroke="#5a4630" stroke-width={px * 1.1} />
      </pattern>
      <radialGradient id="{uid}-glow" cx="50%" cy="45%" r="65%">
        <stop offset="0%" stop-color="#3a2b1c" />
        <stop offset="100%" stop-color="#18120c" />
      </radialGradient>
    </defs>
    <g bind:this={worldEl} transform="scale(1 -1)">
      <rect x={view.x} y={view.y} width={view.w} height={view.h} fill="url(#{uid}-glow)" />
      {#if modulePx >= 5}
        <rect x={view.x} y={view.y} width={view.w} height={view.h} fill="url(#{uid}-minor)" />
      {/if}
      <rect x={view.x} y={view.y} width={view.w} height={view.h} fill="url(#{uid}-major)" />
      <path d="M{-module * 2} 0H{module * 2}M0 {-module * 2}V{module * 2}" stroke="#8a6a3a" stroke-width={px * 1.2} />
      {@render children({ px, toWorld, module })}
    </g>
  </svg>
  <div class="cpc-tools">
    {#if toolbar}{@render toolbar()}{/if}
    <button type="button" class="mini" onclick={() => zoomCenter(0.8)} title="Ingrandisci (+)" aria-label="Ingrandisci">+</button>
    <button type="button" class="mini" onclick={() => zoomCenter(1.25)} title="Riduci (−)" aria-label="Riduci">−</button>
    <button type="button" class="mini" onclick={fit} title="Inquadra tutto (0)" aria-label="Inquadra tutto"><TrackIcon name="fit" size={12} /></button>
  </div>
  <span class="cpc-scale">griglia: 1 quadretto = {module} mm</span>
</div>

<style>
  .cpc {
    position: relative;
    border-radius: 10px;
    overflow: hidden;
    border: 1px solid #5a4630;
    background: #18120c;
    box-shadow: inset 0 0 40px rgba(0, 0, 0, 0.5);
  }
  .cpc-svg {
    display: block;
    width: 100%;
    height: 100%;
    touch-action: none;
    user-select: none;
    outline: none;
  }
  .cpc-svg:focus-visible {
    box-shadow: inset 0 0 0 2px var(--c-gold, #e6b04f);
  }
  .cpc-tools {
    position: absolute;
    top: 6px;
    right: 6px;
    display: flex;
    gap: 3px;
    flex-wrap: wrap;
    justify-content: flex-end;
    max-width: 75%;
  }
  .cpc-tools :global(.mini) {
    min-width: 24px;
    background: #2b2117e6;
    border-color: #6b5233;
    color: #f3e3c4;
  }
  .cpc-scale {
    position: absolute;
    left: 7px;
    bottom: 5px;
    font-size: 9.5px;
    color: #b59a72;
    background: #18120cc0;
    padding: 1px 6px;
    border-radius: 4px;
    pointer-events: none;
  }
</style>
