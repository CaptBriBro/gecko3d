<script lang="ts">
  import type { BodyTimeline, FeatureFace } from '$lib/models/parametric';
  import {
    FEATURE_FACES,
    applyEdgeMargin,
    computeFeatureFootprint,
    computeFeatureMargins,
    getFaceFrame,
    getFeatureFace,
    getSymmetricPositions,
    getTimelineBounds,
    snapFaceCenterOnRim,
    type MarginEdge,
    type PlacedFeature
  } from '$lib/editor/facePlacement';

  let {
    timeline,
    feature,
    previewShape,
    taper = 0.65,
    onPatch
  }: {
    timeline: BodyTimeline;
    feature: PlacedFeature;
    previewShape?: 'rect' | 'circle' | 'dovetail' | 'trapezoid';
    taper?: number;
    onPatch: (patch: Partial<PlacedFeature>) => void;
  } = $props();

  let svgEl = $state<SVGSVGElement | null>(null);
  let dragPos = $state<{ x: number; y: number } | null>(null);
  let dragStart = $state<{ ptX: number; ptY: number; fx: number; fy: number } | null>(null);
  let editingEdge = $state<MarginEdge | null>(null);
  let editValue = $state('');
  let quoteInputEl = $state<HTMLInputElement | null>(null);
  $effect(() => {
    if (editingEdge && quoteInputEl) {
      quoteInputEl.focus();
      quoteInputEl.select();
    }
  });

  let face = $derived(getFeatureFace(feature));
  let bounds = $derived(getTimelineBounds(timeline, feature.id));
  let frame = $derived(getFaceFrame(bounds, face));

  let activeFeature = $derived<PlacedFeature>(
    dragPos ? { ...feature, x: dragPos.x, y: dragPos.y } : feature
  );
  let fp = $derived(computeFeatureFootprint(activeFeature, frame.depthSpan));
  let margins = $derived(computeFeatureMargins(frame, activeFeature));
  let mirrorX = $derived(Boolean(feature.mirror_x));
  let mirrorY = $derived(Boolean(feature.mirror_y));
  let symPositions = $derived(
    getSymmetricPositions(activeFeature.x, activeFeature.y, mirrorX, mirrorY)
  );
  let symCount = $derived(symPositions.length);

  // SVG layout (fixed readable coordinate box with aspect-preserving scaling).
  const VIEW_W = 260;
  const VIEW_H = 172;
  const PAD_X = 44;
  const PAD_Y = 28;

  let scale = $derived(
    Math.min(
      (VIEW_W - PAD_X * 2) / Math.max(0.01, frame.width),
      (VIEW_H - PAD_Y * 2) / Math.max(0.01, frame.height)
    )
  );
  let cx = $derived(VIEW_W / 2);
  let cy = $derived(VIEW_H / 2);
  let midU = $derived((frame.uMin + frame.uMax) / 2);
  let midV = $derived((frame.vMin + frame.vMax) / 2);

  const sx = (u: number) => cx + (u - midU) * scale;
  const sy = (v: number) => cy - (v - midV) * scale;
  const fmt = (n: number) => Number(n.toFixed(1)).toString();

  let faceLeft = $derived(sx(frame.uMin));
  let faceRight = $derived(sx(frame.uMax));
  let faceTop = $derived(sy(frame.vMax));
  let faceBottom = $derived(sy(frame.vMin));
  let faceW = $derived(faceRight - faceLeft);
  let faceH = $derived(faceBottom - faceTop);

  let featX = $derived(sx(activeFeature.x));
  let featY = $derived(sy(activeFeature.y));
  let featW = $derived(Math.max(4, fp.w * scale));
  let featH = $derived(Math.max(4, fp.h * scale));
  let featLeft = $derived(sx(margins.uMin));
  let featRight = $derived(sx(margins.uMax));
  let featTop = $derived(sy(margins.vMax));
  let featBottom = $derived(sy(margins.vMin));

  let toneColor = $derived(
    margins.status === 'ok'
      ? '#4fd1b5'
      : margins.status === 'rim'
        ? '#f2be5c'
        : margins.status === 'cavity'
          ? '#f0944d'
          : '#ef6b73'
  );

  // Percentage coordinates for the floating HTML inline quote input.
  let editorPos = $derived.by(() => {
    if (!editingEdge) return null;
    if (editingEdge === 'left') {
      return { left: (Math.min(faceLeft, featLeft) - 22) / VIEW_W * 100, top: featY / VIEW_H * 100 };
    }
    if (editingEdge === 'right') {
      return { left: (Math.max(faceRight, featRight) + 22) / VIEW_W * 100, top: featY / VIEW_H * 100 };
    }
    if (editingEdge === 'top') {
      return { left: featX / VIEW_W * 100, top: (Math.min(faceTop, featTop) - 10) / VIEW_H * 100 };
    }
    return { left: featX / VIEW_W * 100, top: (Math.max(faceBottom, featBottom) + 12) / VIEW_H * 100 };
  });

  function startEditEdge(edge: MarginEdge, currentVal: number) {
    editingEdge = edge;
    editValue = String(Number(currentVal.toFixed(2)));
  }

  function commitEdgeEdit() {
    if (!editingEdge) return;
    const edge = editingEdge;
    const parsed = Number(String(editValue ?? '').trim().replace(',', '.'));
    editingEdge = null;
    if (!Number.isFinite(parsed)) return;
    const next = applyEdgeMargin(frame, feature, edge, parsed);
    onPatch(next);
  }

  function selectFace(nextFace: FeatureFace) {
    if (nextFace === face) return;
    const sameAxisGroup =
      ((face === '+Z' || face === '-Z') && (nextFace === '+Z' || nextFace === '-Z')) ||
      ((face === '+X' || face === '-X') && (nextFace === '+X' || nextFace === '-X')) ||
      ((face === '+Y' || face === '-Y') && (nextFace === '+Y' || nextFace === '-Y'));
    onPatch(sameAxisGroup ? { face: nextFace } : { face: nextFace, x: 0, y: 0 });
  }

  function setSymmetry(mx: boolean, my: boolean) {
    onPatch({ mirror_x: mx, mirror_y: my });
  }

  function clientToLocal(clientX: number, clientY: number): { u: number; v: number } | null {
    if (!svgEl) return null;
    const r = svgEl.getBoundingClientRect();
    const vx = ((clientX - r.left) / Math.max(1, r.width)) * VIEW_W;
    const vy = ((clientY - r.top) / Math.max(1, r.height)) * VIEW_H;
    return { u: midU + (vx - cx) / scale, v: midV - (vy - cy) / scale };
  }

  function onPointerDown(e: PointerEvent) {
    if (e.button !== 0 || editingEdge) return;
    const pt = clientToLocal(e.clientX, e.clientY);
    if (!pt) return;
    e.currentTarget && (e.currentTarget as Element).setPointerCapture(e.pointerId);
    dragStart = { ptX: pt.u, ptY: pt.v, fx: feature.x, fy: feature.y };
    dragPos = { x: feature.x, y: feature.y };
  }

  function onPointerMove(e: PointerEvent) {
    if (!dragStart) return;
    const pt = clientToLocal(e.clientX, e.clientY);
    if (!pt) return;
    const step = e.shiftKey ? 0.1 : 0.5;
    let nextX = Math.round((dragStart.fx + (pt.u - dragStart.ptX)) / step) * step;
    let nextY = Math.round((dragStart.fy + (pt.v - dragStart.ptY)) / step) * step;
    if (Math.abs(nextX) < 0.4) nextX = 0;
    if (Math.abs(nextY) < 0.4) nextY = 0;
    dragPos = { x: Number(nextX.toFixed(2)), y: Number(nextY.toFixed(2)) };
  }

  function onPointerUp(e: PointerEvent) {
    if (!dragStart) return;
    const final = dragPos;
    dragStart = null;
    dragPos = null;
    if (final && (Math.abs(final.x - feature.x) > 1e-4 || Math.abs(final.y - feature.y) > 1e-4)) {
      onPatch({ x: final.x, y: final.y });
    }
    try {
      e.currentTarget && (e.currentTarget as Element).releasePointerCapture(e.pointerId);
    } catch {
      // Ignore if capture already released.
    }
  }
</script>

<div class="face-placer">
  <div class="fp-label">Faccia di applicazione</div>
  <div class="fp-faces" role="radiogroup" aria-label="Scegli faccia">
    {#each FEATURE_FACES as opt (opt.id)}
      <button
        type="button"
        class="fp-face-btn"
        class:active={face === opt.id}
        aria-pressed={face === opt.id}
        onclick={() => selectFace(opt.id)}
      >
        {opt.label}
      </button>
    {/each}
  </div>

  <div class="fp-sym-row" role="group" aria-label="Simmetria e copie multiple">
    <span class="fp-label" style="margin-right:2px">Copie</span>
    <button type="button" class="fp-sym-btn" class:active={!mirrorX && !mirrorY} onclick={() => setSymmetry(false, false)}>1</button>
    <button type="button" class="fp-sym-btn" class:active={mirrorX && !mirrorY} onclick={() => setSymmetry(true, false)} title="2 copie specchiate orizzontalmente">2 · X/U</button>
    <button type="button" class="fp-sym-btn" class:active={!mirrorX && mirrorY} onclick={() => setSymmetry(false, true)} title="2 copie specchiate verticalmente">2 · Y/V</button>
    <button type="button" class="fp-sym-btn" class:active={mirrorX && mirrorY} onclick={() => setSymmetry(true, true)} title="4 copie simmetriche agli angoli">4 · Simm.</button>
  </div>

  <div class="fp-svg-wrap">
    <svg
      bind:this={svgEl}
      viewBox="0 0 {VIEW_W} {VIEW_H}"
      class="fp-svg"
      role="img"
      aria-label="Posizionamento su faccia {face}: trascina la forma o clicca una quota per modificarla"
      onpointermove={onPointerMove}
      onpointerup={onPointerUp}
      onpointercancel={onPointerUp}
    >
      <defs>
        <pattern id="fp-hatch-{feature.id}" width="6" height="6" patternTransform="rotate(45)" patternUnits="userSpaceOnUse">
          <line x1="0" y1="0" x2="0" y2="6" stroke="#476177" stroke-width="1.2" opacity="0.55" />
        </pattern>
      </defs>

      <!-- Outer face rectangle (tinted blue-teal to match 3D active face) -->
      <rect
        x={faceLeft}
        y={faceTop}
        width={faceW}
        height={faceH}
        rx="2"
        fill="#1e3c54"
        stroke="#5eb8ff"
        stroke-width="1.5"
      />

      <!-- Center crosshairs (symmetry axes highlighted when active) -->
      <line
        x1={sx(midU)} y1={faceTop} x2={sx(midU)} y2={faceBottom}
        stroke={mirrorX ? '#63d2ff' : '#445c73'}
        stroke-dasharray={mirrorX ? '4 2' : '2 3'}
        stroke-width={mirrorX ? '1.3' : '0.9'}
      />
      <line
        x1={faceLeft} y1={sy(midV)} x2={faceRight} y2={sy(midV)}
        stroke={mirrorY ? '#63d2ff' : '#445c73'}
        stroke-dasharray={mirrorY ? '4 2' : '2 3'}
        stroke-width={mirrorY ? '1.3' : '0.9'}
      />

      <!-- Shell cavity / inner wall indicator -->
      {#if frame.cavityRect}
        {@const c = frame.cavityRect}
        {@const cLeft = sx(c.uMin)}
        {@const cRight = sx(c.uMax)}
        {@const cTop = sy(c.vMax)}
        {@const cBottom = sy(c.vMin)}
        {#if frame.isShellOpening}
          <rect
            x={cLeft}
            y={cTop}
            width={Math.max(0, cRight - cLeft)}
            height={Math.max(0, cBottom - cTop)}
            fill="url(#fp-hatch-{feature.id})"
            stroke="#d8a254"
            stroke-width="1"
            stroke-dasharray="3 2"
          />
          <text x={(cLeft + cRight) / 2} y={(cTop + cBottom) / 2 + 3} text-anchor="middle" class="fp-cavity-txt">
            {frame.cavityDepth != null ? `Fondo −${fmt(frame.cavityDepth)} mm` : `Vuoto (parete ${fmt(frame.wallThickness ?? 0)} mm)`}
          </text>
        {:else}
          <rect
            x={cLeft}
            y={cTop}
            width={Math.max(0, cRight - cLeft)}
            height={Math.max(0, cBottom - cTop)}
            fill="none"
            stroke="#6e90ad"
            stroke-width="0.9"
            stroke-dasharray="3 3"
          />
        {/if}
      {/if}

      <!-- 4 live clickable edge distance callouts -->
      <g class="fp-dims" stroke={toneColor} fill={toneColor} opacity="0.95">
        <line x1={faceLeft} y1={featY} x2={featLeft} y2={featY} stroke-width="1" stroke-dasharray={margins.left < 0 ? '2 2' : 'none'} />
        <text
          x={Math.min(faceLeft, featLeft) - 5} y={featY + 3} text-anchor="end"
          role="button" tabindex="0" class="fp-dim-txt fp-clickable"
          onclick={() => startEditEdge('left', margins.left)}
          onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') startEditEdge('left', margins.left); }}
        ><title>Clicca per impostare distanza dal bordo sinistro</title>{fmt(margins.left)}</text>

        <line x1={featRight} y1={featY} x2={faceRight} y2={featY} stroke-width="1" stroke-dasharray={margins.right < 0 ? '2 2' : 'none'} />
        <text
          x={Math.max(faceRight, featRight) + 5} y={featY + 3} text-anchor="start"
          role="button" tabindex="0" class="fp-dim-txt fp-clickable"
          onclick={() => startEditEdge('right', margins.right)}
          onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') startEditEdge('right', margins.right); }}
        ><title>Clicca per impostare distanza dal bordo destro</title>{fmt(margins.right)}</text>

        <line x1={featX} y1={faceTop} x2={featX} y2={featTop} stroke-width="1" stroke-dasharray={margins.top < 0 ? '2 2' : 'none'} />
        <text
          x={featX} y={Math.min(faceTop, featTop) - 6} text-anchor="middle"
          role="button" tabindex="0" class="fp-dim-txt fp-clickable"
          onclick={() => startEditEdge('top', margins.top)}
          onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') startEditEdge('top', margins.top); }}
        ><title>Clicca per impostare distanza dal bordo superiore</title>{fmt(margins.top)}</text>

        <line x1={featX} y1={featBottom} x2={featX} y2={faceBottom} stroke-width="1" stroke-dasharray={margins.bottom < 0 ? '2 2' : 'none'} />
        <text
          x={featX} y={Math.max(faceBottom, featBottom) + 12} text-anchor="middle"
          role="button" tabindex="0" class="fp-dim-txt fp-clickable"
          onclick={() => startEditEdge('bottom', margins.bottom)}
          onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') startEditEdge('bottom', margins.bottom); }}
        ><title>Clicca per impostare distanza dal bordo inferiore</title>{fmt(margins.bottom)}</text>
      </g>

      <!-- Mirrored symmetric copies (drawn before primary handle) -->
      {#each symPositions.slice(1) as [mx, my], idx (idx)}
        {@const px = sx(mx)}
        {@const py = sy(my)}
        <g opacity="0.82" pointer-events="none">
          {#if fp.shape === 'rect'}
            <rect
              x={px - featW / 2} y={py - featH / 2} width={featW} height={featH} rx="1"
              fill={toneColor} fill-opacity="0.22" stroke={toneColor} stroke-width="1.3" stroke-dasharray="3 2"
            />
          {:else}
            <ellipse
              cx={px} cy={py} rx={featW / 2} ry={featH / 2}
              fill={toneColor} fill-opacity="0.22" stroke={toneColor} stroke-width="1.3" stroke-dasharray="3 2"
            />
          {/if}
          <circle cx={px} cy={py} r="1.6" fill={toneColor} />
        </g>
      {/each}

      <!-- Primary draggable feature shape -->
      <g class="fp-handle" onpointerdown={onPointerDown} role="slider" aria-label="Trascina lavorazione" aria-valuenow={activeFeature.x} tabindex="0">
        {#if previewShape === 'dovetail'}
          {@const neckH = featH * Math.max(0.25, Math.min(0.95, taper))}
          <!-- Outer flared dovetail footprint + inner narrow neck dashed rails -->
          <rect
            x={featX - featW / 2} y={featY - featH / 2} width={featW} height={featH} rx="1"
            fill={toneColor} fill-opacity="0.22" stroke={toneColor} stroke-width="1.4" stroke-dasharray="3 2"
          />
          <rect
            x={featX - featW / 2} y={featY - neckH / 2} width={featW} height={neckH} rx="0.5"
            fill={toneColor} fill-opacity="0.46" stroke={toneColor} stroke-width="1.6"
          />
        {:else if previewShape === 'trapezoid'}
          {@const topW = featW * Math.max(0.25, Math.min(1, taper))}
          <polygon
            points="{featX - featW / 2},{featY + featH / 2} {featX + featW / 2},{featY + featH / 2} {featX + topW / 2},{featY - featH / 2} {featX - topW / 2},{featY - featH / 2}"
            fill={toneColor} fill-opacity="0.38" stroke={toneColor} stroke-width="1.7"
          />
        {:else if fp.shape === 'rect'}
          <rect
            x={featX - featW / 2} y={featY - featH / 2} width={featW} height={featH} rx="1"
            fill={toneColor} fill-opacity="0.38" stroke={toneColor} stroke-width="1.7"
          />
        {:else}
          <ellipse
            cx={featX} cy={featY} rx={featW / 2} ry={featH / 2}
            fill={toneColor} fill-opacity="0.38" stroke={toneColor} stroke-width="1.7"
          />
        {/if}
        <circle cx={featX} cy={featY} r="2.3" fill="#fff" />
      </g>

      <text x={faceRight} y={VIEW_H - 3} text-anchor="end" class="fp-axis-txt">
        {frame.uLabel} {fmt(frame.width)} × {frame.vLabel} {fmt(frame.height)} mm
      </text>
    </svg>

    {#if editingEdge && editorPos}
      <input
        bind:this={quoteInputEl}
        type="text"
        inputmode="decimal"
        class="fp-quote-input"
        style="left:{Math.max(10, Math.min(90, editorPos.left))}%;top:{Math.max(10, Math.min(90, editorPos.top))}%"
        bind:value={editValue}
        aria-label="Nuova distanza in mm dal bordo"
        onkeydown={(e) => {
          if (e.key === 'Enter') { e.preventDefault(); commitEdgeEdit(); }
          else if (e.key === 'Escape') editingEdge = null;
        }}
        onblur={commitEdgeEdit}
      />
    {/if}
  </div>

  <div class="fp-status fp-{margins.status}">
    <span>{symCount > 1 ? `${symCount}× simmetrici · ` : ''}{margins.message}</span>
    <small>Clicca un numero verde per digitarlo · trascina in 2D o nel 3D (Shift = 0,1 mm)</small>
  </div>

  <div class="fp-quick-row">
    <button type="button" class="mini" onclick={() => onPatch({ x: 0, y: 0 })}>Centra (0,0)</button>
    {#if frame.isShellOpening}
      <button type="button" class="mini" onclick={() => onPatch(snapFaceCenterOnRim(frame, feature, 'left'))}>Bordo sx</button>
      <button type="button" class="mini" onclick={() => onPatch(snapFaceCenterOnRim(frame, feature, 'right'))}>Bordo dx</button>
      <button type="button" class="mini" onclick={() => onPatch(snapFaceCenterOnRim(frame, feature, 'top'))}>Bordo alto</button>
      <button type="button" class="mini" onclick={() => onPatch(snapFaceCenterOnRim(frame, feature, 'bottom'))}>Bordo basso</button>
    {/if}
  </div>
</div>

<style>
  .face-placer {
    display: flex;
    flex-direction: column;
    gap: 5px;
    background: #141e28;
    border: 1px solid #2e4256;
    border-radius: 6px;
    padding: 6px 7px;
    margin-bottom: 6px;
  }
  .fp-label {
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.4px;
    color: #9bb1c6;
  }
  .fp-faces {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 3px;
  }
  .fp-face-btn {
    padding: 3px 4px;
    font-size: 10px;
    background: #1b2836;
    border: 1px solid #354a60;
    color: #cfe0ef;
    border-radius: 4px;
    cursor: pointer;
    white-space: nowrap;
  }
  .fp-face-btn:hover { background: #243647; }
  .fp-face-btn.active {
    background: #1b4b6b;
    border-color: #5eb8ff;
    color: #edf7ff;
    font-weight: 600;
  }
  .fp-sym-row {
    display: flex;
    align-items: center;
    gap: 3px;
    flex-wrap: wrap;
  }
  .fp-sym-btn {
    flex: 1;
    min-width: 0;
    padding: 3px 5px;
    font-size: 10px;
    background: #1b2836;
    border: 1px solid #354a60;
    color: #cfe0ef;
    border-radius: 4px;
    cursor: pointer;
    white-space: nowrap;
  }
  .fp-sym-btn:hover { background: #243647; }
  .fp-sym-btn.active {
    background: #204c45;
    border-color: #5bc6af;
    color: #e9fff9;
    font-weight: 600;
  }
  .fp-svg-wrap {
    position: relative;
    background: #0f161e;
    border: 1px solid #253646;
    border-radius: 5px;
    overflow: hidden;
  }
  .fp-svg {
    display: block;
    width: 100%;
    height: auto;
    touch-action: none;
    user-select: none;
  }
  .fp-handle { cursor: grab; }
  .fp-handle:active { cursor: grabbing; }
  .fp-dim-txt {
    font-size: 9.5px;
    font-weight: 600;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    stroke: none;
  }
  .fp-clickable {
    cursor: text;
    text-decoration: underline dotted;
    text-underline-offset: 2px;
  }
  .fp-clickable:hover {
    fill: #ffffff;
  }
  .fp-quote-input {
    position: absolute;
    transform: translate(-50%, -50%);
    width: 52px;
    padding: 2px 4px;
    font-size: 11px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    text-align: center;
    background: #0d161f;
    color: #ffffff;
    border: 1.5px solid #5eb8ff;
    border-radius: 4px;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.55);
    z-index: 4;
  }
  .fp-cavity-txt {
    font-size: 8px;
    fill: #c9a774;
    pointer-events: none;
  }
  .fp-axis-txt {
    font-size: 8px;
    fill: #7f96ac;
    pointer-events: none;
  }
  .fp-status {
    display: flex;
    flex-direction: column;
    gap: 1px;
    font-size: 10.5px;
    padding: 4px 7px;
    border-radius: 4px;
    border: 1px solid #355064;
  }
  .fp-status small { font-size: 9.5px; opacity: 0.78; }
  .fp-ok { background: #16332c; border-color: #41947f; color: #bff5e6; }
  .fp-rim { background: #362c16; border-color: #b78d3a; color: #fde3a4; }
  .fp-cavity { background: #3a2617; border-color: #c5743c; color: #ffd5b5; }
  .fp-outside { background: #3b1d21; border-color: #b55259; color: #ffd0d3; }
  .fp-quick-row { display: flex; flex-wrap: wrap; gap: 3px; }
</style>
