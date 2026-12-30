<script lang="ts">
  import { onMount } from 'svelte';
  import type { Feature, Point, PolygonProfile, Profile } from '$lib/models/parametric';
  import {
    adaptiveGridSteps,
    computeFitView,
    insertPolygonMidpoint,
    removePolygonVertex,
    resizeRectangleHandle,
    snapPoint,
    translateProfile,
    updatePolygonVertex,
    zoomViewAt,
    type RectHandle,
    type SketchViewBox
  } from '$lib/editor/sketchCad';

  type Tool = 'select' | 'rectangle' | 'circle' | 'polygon';

  let {
    profile,
    features = [],
    tool = 'select',
    snap = 0.5,
    snapEnabled = true,
    constrained = false,
    compact = true,
    fitNonce = 0,
    zoomDelta = null,
    onChange,
    onShapeDrawn,
    onCursorChange,
    onFinishTool,
    onOpenFull
  }: {
    profile: Profile;
    features?: Feature[];
    tool?: Tool;
    snap?: number;
    snapEnabled?: boolean;
    constrained?: boolean;
    compact?: boolean;
    fitNonce?: number;
    zoomDelta?: { factor: number; nonce: number } | null;
    onChange: (p: Profile) => void;
    onShapeDrawn?: (shape: Profile) => void;
    onCursorChange?: (pt: Point | null) => void;
    onFinishTool?: () => void;
    onOpenFull?: () => void;
  } = $props();

  type DragState =
    | { kind: 'pan'; startClientX: number; startClientY: number; startView: SketchViewBox }
    | { kind: 'move-profile'; startWorld: Point; startProfile: Profile }
    | { kind: 'rect-handle'; handle: RectHandle; startProfile: Extract<Profile, { kind: 'rectangle' }> }
    | { kind: 'circle-radius'; startProfile: Extract<Profile, { kind: 'circle' }> }
    | { kind: 'poly-vertex'; idx: number; startProfile: PolygonProfile };

  const uid = $props.id();
  let svg: SVGSVGElement | undefined = $state(undefined);
  let view = $state<SketchViewBox>({ cx: 0, cy: 0, halfW: 25, halfH: 17.2 });
  let hoverPt = $state<Point | null>(null);
  let draft = $state<Point[]>([]);
  let drag = $state<DragState | null>(null);
  let spaceDown = $state(false);
  let lastFitNonce = 0;
  let lastZoomNonce = 0;
  let lastProfileKind = '';

  const px = $derived(view.halfW / (compact ? 175 : 380));
  const steps = $derived(adaptiveGridSteps(view.halfW));
  const viewBoxAttr = $derived(
    `${view.cx - view.halfW} ${-(view.cy + view.halfH)} ${view.halfW * 2} ${view.halfH * 2}`
  );
  const labelFont = $derived(px * (compact ? 11 : 12));

  const xTicks = $derived.by(() => {
    const step = steps.major;
    const min = Math.ceil((view.cx - view.halfW) / step) * step;
    const max = Math.floor((view.cx + view.halfW) / step) * step;
    const out: number[] = [];
    for (let x = min; x <= max && out.length < 24; x += step) {
      if (Math.abs(x) > 1e-6) out.push(Number(x.toFixed(3)));
    }
    return out;
  });

  const yTicks = $derived.by(() => {
    const step = steps.major;
    const min = Math.ceil((view.cy - view.halfH) / step) * step;
    const max = Math.floor((view.cy + view.halfH) / step) * step;
    const out: number[] = [];
    for (let y = min; y <= max && out.length < 20; y += step) {
      if (Math.abs(y) > 1e-6) out.push(Number(y.toFixed(3)));
    }
    return out;
  });

  function currentAspect(): number {
    if (!svg || svg.clientWidth <= 0 || svg.clientHeight <= 0) return compact ? 1.45 : 1.65;
    return svg.clientWidth / svg.clientHeight;
  }

  function fit() {
    view = computeFitView(profile, currentAspect());
  }

  function clientToWorld(clientX: number, clientY: number): Point | null {
    const m = svg?.getScreenCTM();
    if (!m) return null;
    const p = new DOMPoint(clientX, clientY).matrixTransform(m.inverse());
    return [p.x, -p.y];
  }

  function fmt(n: number): string {
    return String(Number(n.toFixed(2)));
  }

  function polyStr(pts: Point[]): string {
    return pts.map((p) => `${p[0]},${-p[1]}`).join(' ');
  }

  $effect(() => {
    if (profile.kind !== lastProfileKind) {
      lastProfileKind = profile.kind;
      view = computeFitView(profile, currentAspect());
      draft = [];
    }
  });

  $effect(() => {
    if (fitNonce > 0 && fitNonce !== lastFitNonce) {
      lastFitNonce = fitNonce;
      fit();
    }
  });

  $effect(() => {
    if (zoomDelta && zoomDelta.nonce > 0 && zoomDelta.nonce !== lastZoomNonce) {
      lastZoomNonce = zoomDelta.nonce;
      view = zoomViewAt(view, view.cx, view.cy, zoomDelta.factor);
    }
  });

  $effect(() => {
    if (tool !== 'polygon' && draft.length > 0 && tool === 'select') {
      draft = [];
    }
  });

  onMount(() => {
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const w = clientToWorld(e.clientX, e.clientY);
      if (!w) return;
      const factor = e.deltaY > 0 ? 1.15 : 0.87;
      view = zoomViewAt(view, w[0], w[1], factor);
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.code === 'Space' && !isTypingTarget(e.target)) spaceDown = true;
      if (e.key === 'Escape' && draft.length) {
        draft = [];
      } else if (e.key === 'Backspace' && tool === 'polygon' && draft.length && !isTypingTarget(e.target)) {
        e.preventDefault();
        draft = draft.slice(0, -1);
      } else if (e.key === 'Enter' && tool === 'polygon' && draft.length >= 3 && !isTypingTarget(e.target)) {
        e.preventDefault();
        finishPolygon();
      }
    };
    const onKeyUp = (e: KeyboardEvent) => {
      if (e.code === 'Space') spaceDown = false;
    };
    const onWinMove = (e: PointerEvent) => {
      if (!drag) return;
      if (drag.kind === 'pan') {
        if (!svg || svg.clientWidth <= 0 || svg.clientHeight <= 0) return;
        const dx = ((e.clientX - drag.startClientX) / svg.clientWidth) * (drag.startView.halfW * 2);
        const dy = ((e.clientY - drag.startClientY) / svg.clientHeight) * (drag.startView.halfH * 2);
        view = { ...drag.startView, cx: drag.startView.cx - dx, cy: drag.startView.cy + dy };
        return;
      }
      const w = clientToWorld(e.clientX, e.clientY);
      if (!w) return;
      const useSnap = snapEnabled && !e.shiftKey;
      const sp = snapPoint(w[0], w[1], snap, useSnap);
      if (drag.kind === 'move-profile') {
        const dx = sp[0] - drag.startWorld[0];
        const dy = sp[1] - drag.startWorld[1];
        onChange(translateProfile(drag.startProfile, dx, dy));
      } else if (drag.kind === 'rect-handle') {
        onChange(resizeRectangleHandle(drag.startProfile, drag.handle, sp[0], sp[1]));
      } else if (drag.kind === 'circle-radius') {
        const r = Math.max(0.2, Math.hypot(sp[0] - drag.startProfile.x, sp[1] - drag.startProfile.y));
        onChange({ ...drag.startProfile, radius: Number(r.toFixed(3)) });
      } else if (drag.kind === 'poly-vertex') {
        onChange(updatePolygonVertex(drag.startProfile, drag.idx, sp));
      }
    };
    const onWinUp = () => {
      drag = null;
    };

    const el = svg;
    el?.addEventListener('wheel', onWheel, { passive: false });
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    window.addEventListener('pointermove', onWinMove);
    window.addEventListener('pointerup', onWinUp);
    return () => {
      el?.removeEventListener('wheel', onWheel);
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
      window.removeEventListener('pointermove', onWinMove);
      window.removeEventListener('pointerup', onWinUp);
    };
  });

  function isTypingTarget(target: EventTarget | null): boolean {
    const el = target as HTMLElement | null;
    return !!el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT');
  }

  function emitDrawn(shape: Profile) {
    if (onShapeDrawn) onShapeDrawn(shape);
    else onChange(shape);
  }

  function finishPolygon() {
    if (draft.length < 3 || constrained) return;
    emitDrawn({ kind: 'polygon', points: [...draft] });
    draft = [];
    onFinishTool?.();
  }

  function onSvgPointerDown(e: PointerEvent) {
    if (e.button === 1 || e.button === 2 || (e.button === 0 && spaceDown)) {
      e.preventDefault();
      drag = { kind: 'pan', startClientX: e.clientX, startClientY: e.clientY, startView: { ...view } };
      return;
    }
    if (e.button !== 0 || constrained || tool === 'select') return;
    const w = clientToWorld(e.clientX, e.clientY);
    if (!w) return;
    const sp = snapPoint(w[0], w[1], snap, snapEnabled && !e.shiftKey);

    if (tool === 'polygon') {
      if (draft.length >= 3) {
        const [fx, fy] = draft[0];
        if (Math.hypot(sp[0] - fx, sp[1] - fy) <= px * 12) {
          finishPolygon();
          return;
        }
      }
      if (!draft.some((p) => p[0] === sp[0] && p[1] === sp[1])) {
        draft = [...draft, sp];
      }
      return;
    }

    if (draft.length === 0) {
      draft = [sp];
      return;
    }
    const [a] = draft;
    if (tool === 'rectangle') {
      const rw = Math.abs(sp[0] - a[0]);
      const rl = Math.abs(sp[1] - a[1]);
      if (rw < 0.2 || rl < 0.2) return;
      emitDrawn({ kind: 'rectangle', x: Number(((a[0] + sp[0]) / 2).toFixed(3)), y: Number(((a[1] + sp[1]) / 2).toFixed(3)), width: Number(rw.toFixed(3)), length: Number(rl.toFixed(3)) });
      draft = [];
      onFinishTool?.();
    } else if (tool === 'circle') {
      const r = Math.hypot(sp[0] - a[0], sp[1] - a[1]);
      if (r < 0.2) return;
      emitDrawn({ kind: 'circle', x: a[0], y: a[1], radius: Number(r.toFixed(3)) });
      draft = [];
      onFinishTool?.();
    }
  }

  function onSvgPointerMove(e: PointerEvent) {
    const w = clientToWorld(e.clientX, e.clientY);
    if (!w) return;
    const sp = snapPoint(w[0], w[1], snap, snapEnabled && !e.shiftKey);
    hoverPt = sp;
    onCursorChange?.(sp);
  }

  function startHandle(e: PointerEvent, state: DragState) {
    if (e.button !== 0 || constrained || tool !== 'select' || spaceDown) return;
    e.stopPropagation();
    e.preventDefault();
    drag = state;
  }

  const rectHandles = $derived.by(() => {
    if (profile.kind !== 'rectangle') return [];
    const { x, y, width, length } = profile;
    const hw = width / 2;
    const hl = length / 2;
    return [
      { key: 'e' as RectHandle, hx: x + hw, hy: y, cur: 'ew-resize' },
      { key: 'w' as RectHandle, hx: x - hw, hy: y, cur: 'ew-resize' },
      { key: 'n' as RectHandle, hx: x, hy: y + hl, cur: 'ns-resize' },
      { key: 's' as RectHandle, hx: x, hy: y - hl, cur: 'ns-resize' },
      { key: 'ne' as RectHandle, hx: x + hw, hy: y + hl, cur: 'nesw-resize' },
      { key: 'nw' as RectHandle, hx: x - hw, hy: y + hl, cur: 'nwse-resize' },
      { key: 'se' as RectHandle, hx: x + hw, hy: y - hl, cur: 'nwse-resize' },
      { key: 'sw' as RectHandle, hx: x - hw, hy: y - hl, cur: 'nesw-resize' }
    ];
  });
</script>

<div class="cad2d-canvas-wrap" class:compact>
  <svg
    bind:this={svg}
    class="cad2d-svg"
    class:drawing={tool !== 'select' && !constrained}
    class:panning={drag?.kind === 'pan' || spaceDown}
    viewBox={viewBoxAttr}
    role="application"
    aria-label="Editor CAD 2D schizzo XY"
    onpointerdown={onSvgPointerDown}
    onpointermove={onSvgPointerMove}
    onpointerleave={() => { hoverPt = null; onCursorChange?.(null); }}
    ondblclick={() => { if (tool === 'polygon' && draft.length >= 3) finishPolygon(); }}
    oncontextmenu={(e) => e.preventDefault()}
  >
    <defs>
      <pattern id={`${uid}-minor`} width={steps.minor} height={steps.minor} patternUnits="userSpaceOnUse">
        <path d={`M${steps.minor} 0H0V${steps.minor}`} fill="none" stroke="#263344" stroke-width={px * 0.6} />
      </pattern>
      <pattern id={`${uid}-major`} width={steps.major} height={steps.major} patternUnits="userSpaceOnUse">
        <rect width={steps.major} height={steps.major} fill={`url(#${uid}-minor)`} />
        <path d={`M${steps.major} 0H0V${steps.major}`} fill="none" stroke="#35465c" stroke-width={px * 0.9} />
      </pattern>
    </defs>

    <!-- Background Grid -->
    <rect
      x={view.cx - view.halfW}
      y={-(view.cy + view.halfH)}
      width={view.halfW * 2}
      height={view.halfH * 2}
      fill={`url(#${uid}-major)`}
    />

    <!-- Axes -->
    <line x1={view.cx - view.halfW} y1="0" x2={view.cx + view.halfW} y2="0" stroke="#c96b65" stroke-width={px * 1.1} stroke-opacity="0.7" />
    <line x1="0" y1={-(view.cy + view.halfH)} x2="0" y2={-(view.cy - view.halfH)} stroke="#69b882" stroke-width={px * 1.1} stroke-opacity="0.7" />
    <circle cx="0" cy="0" r={px * 3} fill="#dce8f5" opacity="0.6" />

    <!-- Axis Ruler Ticks -->
    {#each xTicks as tx (tx)}
      <text x={tx} y={-px * 4} font-size={px * 9} fill="#88a0b8" text-anchor="middle">{tx}</text>
    {/each}
    {#each yTicks as ty (ty)}
      <text x={px * 4} y={-ty + px * 3} font-size={px * 9} fill="#88a0b8" text-anchor="start">{ty}</text>
    {/each}

    <!-- Profile Geometry -->
    {#if profile.kind === 'rectangle'}
      {@const rx = profile.x - profile.width / 2}
      {@const ry = -(profile.y + profile.length / 2)}
      <rect x={rx} y={ry} width={profile.width} height={profile.length} fill="#69c7b224" stroke="#69c7b2" stroke-width={px * 2} />
      <!-- Dimension lines -->
      <line x1={rx} y1={ry + profile.length + px * 14} x2={rx + profile.width} y2={ry + profile.length + px * 14} stroke="#8de0cd" stroke-width={px * 1} />
      <text x={profile.x} y={ry + profile.length + px * 26} font-size={labelFont} fill="#e6fbf6" text-anchor="middle" font-weight="600">{fmt(profile.width)} mm</text>
      <line x1={rx + profile.width + px * 14} y1={ry} x2={rx + profile.width + px * 14} y2={ry + profile.length} stroke="#8de0cd" stroke-width={px * 1} />
      <text x={rx + profile.width + px * 20} y={-profile.y + px * 4} font-size={labelFont} fill="#e6fbf6" text-anchor="start" font-weight="600">{fmt(profile.length)} mm</text>

      {#if tool === 'select' && !constrained}
        <polygon
          points={`${profile.x},${-profile.y - px * 5} ${profile.x + px * 5},${-profile.y} ${profile.x},${-profile.y + px * 5} ${profile.x - px * 5},${-profile.y}`}
          fill="#ffd180" stroke="#18222c" stroke-width={px * 1.2}
          style="cursor:move"
          role="button" tabindex="-1" aria-label="Sposta rettangolo"
          onpointerdown={(e) => {
            const w = clientToWorld(e.clientX, e.clientY);
            if (w) startHandle(e, { kind: 'move-profile', startWorld: snapPoint(w[0], w[1], snap, snapEnabled), startProfile: { ...profile } });
          }}
        />
        {#each rectHandles as h (h.key)}
          <rect
            x={h.hx - px * 4.5} y={-h.hy - px * 4.5} width={px * 9} height={px * 9} rx={px * 1.5}
            fill="#69c7b2" stroke="#111820" stroke-width={px * 1.2}
            style={`cursor:${h.cur}`}
            role="button" tabindex="-1" aria-label={`Ridimensiona ${h.key}`}
            onpointerdown={(e) => startHandle(e, { kind: 'rect-handle', handle: h.key, startProfile: { ...profile } })}
          />
        {/each}
      {/if}
    {:else if profile.kind === 'circle'}
      <circle cx={profile.x} cy={-profile.y} r={profile.radius} fill="#69c7b224" stroke="#69c7b2" stroke-width={px * 2} />
      <line x1={profile.x} y1={-profile.y} x2={profile.x + profile.radius} y2={-profile.y} stroke="#ffd180" stroke-width={px * 1.2} stroke-dasharray={`${px * 4} ${px * 3}`} />
      <text x={profile.x + profile.radius / 2} y={-profile.y - px * 8} font-size={labelFont} fill="#e6fbf6" text-anchor="middle" font-weight="600">R {fmt(profile.radius)} (Ø {fmt(profile.radius * 2)})</text>

      {#if tool === 'select' && !constrained}
        <circle
          cx={profile.x} cy={-profile.y} r={px * 5} fill="#ffd180" stroke="#18222c" stroke-width={px * 1.2}
          style="cursor:move"
          role="button" tabindex="-1" aria-label="Sposta cerchio"
          onpointerdown={(e) => {
            const w = clientToWorld(e.clientX, e.clientY);
            if (w) startHandle(e, { kind: 'move-profile', startWorld: snapPoint(w[0], w[1], snap, snapEnabled), startProfile: { ...profile } });
          }}
        />
        <circle
          cx={profile.x + profile.radius} cy={-profile.y} r={px * 5} fill="#69c7b2" stroke="#111820" stroke-width={px * 1.2}
          style="cursor:ew-resize"
          role="button" tabindex="-1" aria-label="Ridimensiona raggio"
          onpointerdown={(e) => startHandle(e, { kind: 'circle-radius', startProfile: { ...profile } })}
        />
      {/if}
    {:else if profile.kind === 'polygon'}
      <polygon points={polyStr(profile.points)} fill="#69c7b224" stroke="#69c7b2" stroke-width={px * 2} />
      {#if !compact}
        {#each profile.points as p, i}
          {@const q = profile.points[(i + 1) % profile.points.length]}
          {@const len = Math.hypot(q[0] - p[0], q[1] - p[1])}
          <text x={(p[0] + q[0]) / 2} y={-((p[1] + q[1]) / 2) - px * 5} font-size={px * 9.5} fill="#b7d6e6" text-anchor="middle">{fmt(len)}</text>
        {/each}
      {/if}
      {#if tool === 'select' && !constrained}
        {#each profile.points as p, i}
          {@const q = profile.points[(i + 1) % profile.points.length]}
          <circle
            cx={(p[0] + q[0]) / 2} cy={-((p[1] + q[1]) / 2)} r={px * 3.5}
            fill="#1b2a38" stroke="#69c7b2" stroke-width={px * 1.1}
            style="cursor:copy"
            role="button" tabindex="-1" aria-label={`Aggiungi vertice su lato ${i + 1}`}
            onpointerdown={(e) => {
              e.stopPropagation();
              onChange(insertPolygonMidpoint(profile, i));
            }}
          />
          <circle
            cx={p[0]} cy={-p[1]} r={px * 4.8}
            fill="#69c7b2" stroke="#111820" stroke-width={px * 1.2}
            style="cursor:grab"
            role="button" tabindex="-1" aria-label={`Vertice P${i + 1}`}
            onpointerdown={(e) => {
              if (e.altKey) {
                e.stopPropagation();
                onChange(removePolygonVertex(profile, i));
                return;
              }
              startHandle(e, { kind: 'poly-vertex', idx: i, startProfile: { ...profile, points: profile.points.map((pt) => [...pt] as Point) } });
            }}
          />
          {#if !compact}
            <text x={p[0] + px * 7} y={-p[1] - px * 7} font-size={px * 9.5} fill="#e6f5f2">P{i + 1}</text>
          {/if}
        {/each}
      {/if}
    {/if}

    <!-- Active Features Overlay -->
    {#each features.filter((f) => f.enabled) as f (f.id)}
      {#if f.kind === 'polygon_cut' || f.kind === 'prism_add' || f.kind === 'prism_cut'}
        <polygon points={polyStr(f.points)} fill="#dca16a20" stroke="#f0b37b" stroke-width={px * 1.5} />
      {:else if f.kind === 'hole' || f.kind === 'boss' || f.kind === 'cylinder_add' || f.kind === 'cylinder_cut'}
        <circle cx={f.x} cy={-f.y} r={f.diameter / 2} fill="none" stroke={f.kind === 'hole' ? '#f0b37b' : '#9db8ec'} stroke-width={px * 1.5} stroke-dasharray={`${px * 4} ${px * 3}`} />
      {:else if f.kind === 'pocket' || f.kind === 'box_add' || f.kind === 'box_cut'}
        <rect x={f.x - f.width / 2} y={-f.y - f.length / 2} width={f.width} height={f.length} fill="#dca16a20" stroke="#f0b37b" stroke-width={px * 1.5} stroke-dasharray={`${px * 4} ${px * 3}`} />
      {/if}
    {/each}

    <!-- Live Drawing Preview -->
    {#if tool !== 'select' && !constrained && hoverPt}
      {#if tool === 'rectangle' && draft.length === 1}
        {@const a = draft[0]}
        {@const rw = Math.abs(hoverPt[0] - a[0])}
        {@const rl = Math.abs(hoverPt[1] - a[1])}
        <rect x={Math.min(a[0], hoverPt[0])} y={-Math.max(a[1], hoverPt[1])} width={rw} height={rl} fill="#ffd18022" stroke="#ffd180" stroke-width={px * 1.8} stroke-dasharray={`${px * 5} ${px * 3}`} />
        <text x={(a[0] + hoverPt[0]) / 2} y={-Math.max(a[1], hoverPt[1]) - px * 7} font-size={labelFont} fill="#ffe8b3" text-anchor="middle">{fmt(rw)} × {fmt(rl)} mm</text>
      {:else if tool === 'circle' && draft.length === 1}
        {@const a = draft[0]}
        {@const r = Math.hypot(hoverPt[0] - a[0], hoverPt[1] - a[1])}
        <circle cx={a[0]} cy={-a[1]} r={r} fill="#ffd18022" stroke="#ffd180" stroke-width={px * 1.8} stroke-dasharray={`${px * 5} ${px * 3}`} />
        <line x1={a[0]} y1={-a[1]} x2={hoverPt[0]} y2={-hoverPt[1]} stroke="#ffd180" stroke-width={px * 1.2} />
        <text x={hoverPt[0] + px * 8} y={-hoverPt[1] - px * 6} font-size={labelFont} fill="#ffe8b3">R {fmt(r)} (Ø {fmt(r * 2)})</text>
      {:else if tool === 'polygon' && draft.length >= 1}
        {@const last = draft[draft.length - 1]}
        <polyline points={polyStr([...draft, hoverPt])} fill="none" stroke="#ffd180" stroke-width={px * 1.8} />
        {#each draft as p, i}
          <circle cx={p[0]} cy={-p[1]} r={px * (i === 0 && draft.length >= 3 && Math.hypot(hoverPt[0] - p[0], hoverPt[1] - p[1]) <= px * 12 ? 7 : 4)} fill={i === 0 && draft.length >= 3 ? '#69c7b2' : '#ffd180'} />
        {/each}
        <text x={(last[0] + hoverPt[0]) / 2} y={-((last[1] + hoverPt[1]) / 2) - px * 6} font-size={px * 10} fill="#ffe8b3" text-anchor="middle">{fmt(Math.hypot(hoverPt[0] - last[0], hoverPt[1] - last[1]))} mm</text>
      {/if}
      <circle cx={hoverPt[0]} cy={-hoverPt[1]} r={px * 3.5} fill="#ffd180" opacity="0.9" pointer-events="none" />
      <text x={hoverPt[0] + px * 8} y={-hoverPt[1] + px * 13} font-size={px * 9.5} fill="#ffe29a" pointer-events="none">({fmt(hoverPt[0])}, {fmt(hoverPt[1])})</text>
    {/if}
  </svg>

  {#if compact}
    <div class="cad2d-overlay-btns">
      <button type="button" class="mini" onclick={fit} title="Adatta vista alla forma">Adatta</button>
      {#if onOpenFull}
        <button type="button" class="mini primary" onclick={onOpenFull} title="Apri l’Editor CAD 2D a schermo intero">
          Apri CAD 2D ⤢
        </button>
      {/if}
    </div>
  {/if}
</div>
