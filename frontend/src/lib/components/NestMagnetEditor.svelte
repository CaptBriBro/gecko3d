<script lang="ts">
  import type { MechanicalCommand, NestMagnetItem } from '$lib/models/mechanical';
  import { getPortBounds, isPortEnabled, type NestPortSide } from '$lib/editor/nestBounds';
  import DimensionInput from './DimensionInput.svelte';

  type ModularCmd = Extract<MechanicalCommand, { kind: 'modular_nest' }>;
  type MagnetFace = NestMagnetItem['face'];
  type MarginEdge = 'left' | 'right' | 'top' | 'bottom';

  let {
    settings,
    part = 'full',
    selectedIdx = $bindable(0),
    viewFace = $bindable<MagnetFace>('top'),
    height = 240,
    onChange
  }: {
    settings: ModularCmd;
    part?: 'full' | 'controls' | 'canvas';
    selectedIdx?: number;
    viewFace?: MagnetFace;
    height?: number;
    onChange: (patch: Partial<ModularCmd>) => void;
  } = $props();

  const FACE_OPTIONS: { id: MagnetFace; label: string; short: string; port?: NestPortSide }[] = [
    { id: 'top', label: 'Sopra (+Z)', short: '+Z' },
    { id: 'left', label: 'Sinistra (−X)', short: '−X', port: 'left' },
    { id: 'right', label: 'Destra (+X)', short: '+X', port: 'right' },
    { id: 'top_side', label: 'Fronte (+Y)', short: '+Y', port: 'top' },
    { id: 'bottom_side', label: 'Retro (−Y)', short: '−Y', port: 'bottom' }
  ];

  const VIEW_W = 280;
  const VIEW_H = 178;
  const PAD_X = 46;
  const PAD_Y = 28;

  let svgEl = $state<SVGSVGElement | null>(null);
  let dragStart = $state<{ ptU: number; ptV: number; u0: number; v0: number } | null>(null);
  let dragPos = $state<{ u: number; v: number } | null>(null);
  let editingEdge = $state<MarginEdge | null>(null);
  let editValue = $state('');
  let quoteInputEl = $state<HTMLInputElement | null>(null);

  $effect(() => {
    if (editingEdge && quoteInputEl) {
      quoteInputEl.focus();
      quoteInputEl.select();
    }
  });

  let items = $derived<NestMagnetItem[]>(settings.magnet_items ?? []);
  let safeIdx = $derived(items.length && selectedIdx >= 0 ? Math.min(selectedIdx, items.length - 1) : -1);
  let current = $derived<NestMagnetItem>(
    safeIdx >= 0 ? items[safeIdx] : { face: viewFace, u: 0, v: 0, mirror_x: true, mirror_y: true }
  );
  let activeFace = $derived(safeIdx >= 0 ? items[safeIdx].face : viewFace);

  let countsByFace = $derived.by<Record<MagnetFace, number>>(() => {
    const out: Record<MagnetFace, number> = { top: 0, left: 0, right: 0, top_side: 0, bottom_side: 0 };
    for (const it of items) {
      const us = it.mirror_x && Math.abs(it.u) > 1e-4 ? 2 : 1;
      const vs = it.mirror_y && Math.abs(it.v) > 1e-4 ? 2 : 1;
      out[it.face] += us * vs;
    }
    return out;
  });
  let currentFaceHasMagnet = $derived(safeIdx >= 0 && items[safeIdx].face === activeFace);
  let md = $derived((settings.magnet_diameter ?? 5) + 2 * (settings.magnet_clearance ?? 0.15));
  let mr = $derived(md / 2);
  let mzD = $derived((settings.magnet_depth ?? 1.6) + (settings.magnet_clearance ?? 0.15));

  let frameW = $derived(
    activeFace === 'left' || activeFace === 'right' ? settings.length : settings.width
  );
  let frameH = $derived(activeFace === 'top' ? settings.length : settings.height);
  let wallMaxDepth = $derived(activeFace === 'top' ? settings.lid : settings.wall);
  let depthOk = $derived(mzD < wallMaxDepth - 0.3);

  let scale = $derived(
    Math.min((VIEW_W - PAD_X * 2) / Math.max(1, frameW), (VIEW_H - PAD_Y * 2) / Math.max(1, frameH))
  );
  const sx = (u: number) => VIEW_W / 2 + u * scale;
  const sy = (v: number) => VIEW_H / 2 - v * scale;
  const fmt = (n: number) => Number(n.toFixed(1)).toString();

  let activeU = $derived(dragPos ? dragPos.u : current.u);
  let activeV = $derived(dragPos ? dragPos.v : current.v);
  let mirrorX = $derived(Boolean(current.mirror_x));
  let mirrorY = $derived(Boolean(current.mirror_y));

  function symExpand(u: number, v: number, mx: boolean, my: boolean): [number, number][] {
    const us = mx && Math.abs(u) > 1e-4 ? [u, -u] : [u];
    const vs = my && Math.abs(v) > 1e-4 ? [v, -v] : [v];
    return us.flatMap((pu) => vs.map((pv): [number, number] => [pu, pv]));
  }

  let autoScrews = $derived.by<[number, number][]>(() => {
    if (settings.lid_holes) return settings.lid_holes;
    const cnt = settings.screw_count;
    if (cnt <= 0) return [];
    const edge = settings.screw_edge;
    const yOff =
      (settings.lid_mode ?? 'recess') === 'surface'
        ? settings.length / 2 - settings.wall - settings.rim_width / 2
        : settings.length / 2 -
          (settings.lid_rim ?? 1.2) -
          (settings.lid_fit_clearance ?? 0.25) -
          settings.screw_diameter / 2 -
          1.2;
    const out: [number, number][] = [];
    for (const sgn of [-1, 1] as const) {
      for (let i = 0; i < cnt; i++) {
        const x = cnt === 1 ? 0 : -settings.width / 2 + edge + (i * (settings.width - 2 * edge)) / (cnt - 1);
        out.push([x, sgn * yOff]);
      }
    }
    return out;
  });

  let activePortKeepout = $derived.by<{ uMin: number; uMax: number; vMin: number; vMax: number; label: string } | null>(() => {
    const opt = FACE_OPTIONS.find((f) => f.id === activeFace);
    if (!opt?.port || !isPortEnabled(settings, opt.port)) return null;
    const pb = getPortBounds(settings, opt.port);
    return {
      uMin: pb.currentOffset - pb.halfWidth - 0.5,
      uMax: pb.currentOffset + pb.halfWidth + 0.5,
      vMin: pb.zMin - settings.height / 2 - 0.5,
      vMax: pb.zMax - settings.height / 2 + 0.5,
      label: pb.label
    };
  });

  function checkHit(face: MagnetFace, u: number, v: number): string {
    if (Math.abs(u) + mr > frameW / 2 - 0.5 || Math.abs(v) + mr > frameH / 2 - 0.5) {
      return 'Fuori bordo';
    }
    if (face === 'top') {
      const hitScrew = autoScrews.some(
        ([scx, scy]) => Math.hypot(u - scx, v - scy) < mr + settings.screw_diameter / 2 + 0.6
      );
      if (hitScrew) return 'Vicino a vite';
    } else if (activePortKeepout) {
      const k = activePortKeepout;
      if (u + mr > k.uMin && u - mr < k.uMax && v + mr > k.vMin && v - mr < k.vMax) {
        return `Sovrapposto a uscita ${k.label}`;
      }
    }
    return '';
  }

  let primaryCopies = $derived(
    symExpand(activeU, activeV, mirrorX, mirrorY).map(([u, v], i) => ({
      u,
      v,
      isPrimary: i === 0,
      err: checkHit(activeFace, u, v)
    }))
  );
  let otherFaceCopies = $derived.by(() => {
    const out: { idx: number; u: number; v: number; err: string }[] = [];
    items.forEach((it, idx) => {
      if (idx === safeIdx || it.face !== activeFace) return;
      for (const [u, v] of symExpand(it.u, it.v, Boolean(it.mirror_x), Boolean(it.mirror_y))) {
        out.push({ idx, u, v, err: checkHit(activeFace, u, v) });
      }
    });
    return out;
  });

  let primaryErr = $derived(primaryCopies.find((c) => c.err)?.err ?? '');
  let mLeft = $derived(activeU - mr - -frameW / 2);
  let mRight = $derived(frameW / 2 - (activeU + mr));
  let mTop = $derived(frameH / 2 - (activeV + mr));
  let mBottom = $derived(activeV - mr - -frameH / 2);

  function defaultItemForFace(face: MagnetFace): NestMagnetItem {
    if (face === 'top') {
      const yOff =
        (settings.lid_mode ?? 'recess') === 'surface'
          ? settings.length / 2 - settings.wall - settings.rim_width / 2
          : settings.length / 2 - (settings.lid_rim ?? 1.2) - (settings.lid_fit_clearance ?? 0.25) - mr - 1;
      const xOff = Math.max(0, Number((settings.width / 2 - Math.min(24, settings.width * 0.28)).toFixed(1)));
      return { face: 'top', u: xOff, v: Number(Math.max(0, yOff).toFixed(1)), mirror_x: true, mirror_y: true };
    }
    const span = face === 'left' || face === 'right' ? settings.length : settings.width;
    const uOff = Number(Math.max(0, Math.min(span / 2 - mr - 4, span * 0.32)).toFixed(1));
    return { face, u: uOff, v: 0, mirror_x: true, mirror_y: false };
  }

  function enableMagnets() {
    onChange({
      magnet_enabled: true,
      magnet_items: items.length ? items : [defaultItemForFace('top')]
    });
    selectedIdx = 0;
  }

  function ensureItems(): NestMagnetItem[] {
    if (items.length) return items;
    return [defaultItemForFace('top')];
  }

  function patchCurrent(patch: Partial<NestMagnetItem>) {
    const base = ensureItems();
    const idx = safeIdx >= 0 ? safeIdx : 0;
    const next = base.map((it, i) => (i === idx ? { ...it, ...patch } : it));
    onChange({ magnet_enabled: true, magnet_items: next });
    selectedIdx = idx;
  }

  function addMagnetOnFace(face: MagnetFace) {
    if (items.length >= 24) return;
    const nextItem = defaultItemForFace(face);
    const next = [...items, nextItem];
    viewFace = face;
    onChange({ magnet_enabled: true, magnet_items: next });
    selectedIdx = next.length - 1;
  }

  function addMagnet() {
    addMagnetOnFace(activeFace);
  }

  function removeMagnet(idx: number) {
    const next = items.filter((_, i) => i !== idx);
    onChange({ magnet_items: next });
    selectedIdx = Math.max(0, Math.min(selectedIdx, next.length - 1));
  }

  function clearFace(face: MagnetFace) {
    const next = items.filter((it) => it.face !== face);
    viewFace = face;
    onChange({ magnet_items: next });
    selectedIdx = next.length ? Math.min(selectedIdx, next.length - 1) : 0;
  }

  function selectFace(face: MagnetFace) {
    viewFace = face;
    const existingOnFace = items.findIndex((it) => it.face === face);
    if (existingOnFace >= 0) {
      selectedIdx = existingOnFace;
      return;
    }
    if (!items.length) {
      addMagnetOnFace(face);
    } else {
      selectedIdx = -1;
    }
  }

  function clientToLocal(clientX: number, clientY: number): { u: number; v: number } | null {
    if (!svgEl) return null;
    const r = svgEl.getBoundingClientRect();
    const vx = ((clientX - r.left) / Math.max(1, r.width)) * VIEW_W;
    const vy = ((clientY - r.top) / Math.max(1, r.height)) * VIEW_H;
    return { u: (vx - VIEW_W / 2) / scale, v: (VIEW_H / 2 - vy) / scale };
  }

  function startDrag(e: PointerEvent) {
    if (e.button !== 0 || editingEdge) return;
    const pt = clientToLocal(e.clientX, e.clientY);
    if (!pt) return;
    e.stopPropagation();
    (e.currentTarget as Element).setPointerCapture?.(e.pointerId);
    dragStart = { ptU: pt.u, ptV: pt.v, u0: current.u, v0: current.v };
    dragPos = { u: current.u, v: current.v };
  }

  function onPointerMove(e: PointerEvent) {
    if (!dragStart) return;
    const pt = clientToLocal(e.clientX, e.clientY);
    if (!pt) return;
    const step = e.shiftKey ? 0.1 : 0.5;
    let nu = Math.round((dragStart.u0 + (pt.u - dragStart.ptU)) / step) * step;
    let nv = Math.round((dragStart.v0 + (pt.v - dragStart.ptV)) / step) * step;
    if (Math.abs(nu) < 0.4) nu = 0;
    if (Math.abs(nv) < 0.4) nv = 0;
    const maxU = Math.max(0, frameW / 2 - mr - 0.5);
    const maxV = Math.max(0, frameH / 2 - mr - 0.5);
    dragPos = {
      u: Number(Math.max(-maxU, Math.min(maxU, nu)).toFixed(2)),
      v: Number(Math.max(-maxV, Math.min(maxV, nv)).toFixed(2))
    };
  }

  function endDrag() {
    if (!dragStart) return;
    const final = dragPos;
    dragStart = null;
    dragPos = null;
    if (final) patchCurrent({ u: final.u, v: final.v });
  }

  function startEditEdge(edge: MarginEdge, val: number) {
    editingEdge = edge;
    editValue = String(Number(val.toFixed(2)));
  }

  function commitEdgeEdit() {
    if (!editingEdge) return;
    const edge = editingEdge;
    const parsed = Number(String(editValue ?? '').trim().replace(',', '.'));
    editingEdge = null;
    if (!Number.isFinite(parsed) || parsed < 0) return;
    if (edge === 'left') patchCurrent({ u: Number((-frameW / 2 + parsed + mr).toFixed(2)) });
    else if (edge === 'right') patchCurrent({ u: Number((frameW / 2 - parsed - mr).toFixed(2)) });
    else if (edge === 'top') patchCurrent({ v: Number((frameH / 2 - parsed - mr).toFixed(2)) });
    else patchCurrent({ v: Number((-frameH / 2 + parsed + mr).toFixed(2)) });
  }

  let faceLeft = $derived(sx(-frameW / 2));
  let faceRight = $derived(sx(frameW / 2));
  let faceTop = $derived(sy(frameH / 2));
  let faceBottom = $derived(sy(-frameH / 2));
  let magRpx = $derived(Math.max(4, mr * scale));
  let editorPos = $derived.by(() => {
    if (!editingEdge) return null;
    if (editingEdge === 'left') return { left: (faceLeft - 14) / VIEW_W * 100, top: sy(activeV) / VIEW_H * 100 };
    if (editingEdge === 'right') return { left: (faceRight + 14) / VIEW_W * 100, top: sy(activeV) / VIEW_H * 100 };
    if (editingEdge === 'top') return { left: sx(activeU) / VIEW_W * 100, top: (faceTop - 10) / VIEW_H * 100 };
    return { left: sx(activeU) / VIEW_W * 100, top: (faceBottom + 12) / VIEW_H * 100 };
  });
</script>

<div class="nme-wrap" class:nme-canvas-only={part === 'canvas'} style={part === 'canvas' ? `height:${height}px` : undefined}>
  {#if part !== 'canvas'}
  <label class="iris-check">
    <input
      type="checkbox"
      checked={settings.magnet_enabled ?? false}
      onchange={(e) => {
        if (e.currentTarget.checked) enableMagnets();
        else onChange({ magnet_enabled: false });
      }}
    />
    <b>Attiva sedi magneti</b>
  </label>
  {/if}

  {#if settings.magnet_enabled}
    {#if part !== 'canvas'}
    <div class="fp-label">Faccia magneti (numero giallo = magneti presenti)</div>
    <div class="fp-faces" role="radiogroup" aria-label="Scegli faccia magneti">
      {#each FACE_OPTIONS as opt (opt.id)}
        {@const cnt = countsByFace[opt.id]}
        <button
          type="button"
          class="fp-face-btn"
          class:active={activeFace === opt.id}
          class:has-mag={cnt > 0}
          onclick={() => selectFace(opt.id)}
        >
          <span>{opt.label}</span>
          {#if cnt > 0}
            <span class="fp-mag-badge">{cnt}</span>
          {/if}
        </button>
      {/each}
    </div>

    {#if currentFaceHasMagnet}
      <div class="fp-sym-row" role="group" aria-label="Simmetria magneti">
        <span class="fp-label" style="margin-right:2px">Copie</span>
        <button type="button" class="fp-sym-btn" class:active={!mirrorX && !mirrorY} onclick={() => patchCurrent({ mirror_x: false, mirror_y: false })}>1</button>
        <button type="button" class="fp-sym-btn" class:active={mirrorX && !mirrorY} onclick={() => patchCurrent({ mirror_x: true, mirror_y: false })}>2 · U</button>
        <button type="button" class="fp-sym-btn" class:active={!mirrorX && mirrorY} onclick={() => patchCurrent({ mirror_x: false, mirror_y: true })}>2 · V</button>
        <button type="button" class="fp-sym-btn" class:active={mirrorX && mirrorY} onclick={() => patchCurrent({ mirror_x: true, mirror_y: true })}>4 · Simm.</button>
        {#if countsByFace[activeFace] > 0}
          <button type="button" class="nme-clear-face" onclick={() => clearFace(activeFace)} title="Rimuovi tutti i magneti da questa faccia">Togli da {FACE_OPTIONS.find((f) => f.id === activeFace)?.short}</button>
        {/if}
      </div>
    {:else}
      <div class="nme-empty-face-row">
        <span>Nessun magnete su {FACE_OPTIONS.find((f) => f.id === activeFace)?.label}.</span>
        <button type="button" class="mini" onclick={() => addMagnetOnFace(activeFace)}>+ Aggiungi qui</button>
      </div>
    {/if}
    {/if}

    {#if part !== 'controls'}
    <div class="fp-svg-wrap" style={part === 'canvas' ? 'flex:1;display:flex;flex-direction:column;min-height:0' : undefined}>
      {#if part === 'canvas'}
        <div class="nme-canvas-head">
          <span>Vista 2D faccia: <b>{FACE_OPTIONS.find((f) => f.id === activeFace)?.label ?? activeFace}</b></span>
          <span>Trascina il magnete giallo o clicca le quote verdi (Shift = 0,1 mm)</span>
        </div>
      {/if}
      <svg
        bind:this={svgEl}
        viewBox="0 0 {VIEW_W} {VIEW_H}"
        class="fp-svg"
        style={part === 'canvas' ? 'flex:1;height:100%' : undefined}
        role="img"
        aria-label="Posizionamento 2D magneti su {activeFace}"
        onpointermove={onPointerMove}
        onpointerup={endDrag}
        onpointercancel={endDrag}
      >
        <rect x={faceLeft} y={faceTop} width={faceRight - faceLeft} height={faceBottom - faceTop} rx="2" fill="#1e3c54" stroke="#5eb8ff" stroke-width="1.5" />
        <line x1={sx(0)} y1={faceTop} x2={sx(0)} y2={faceBottom} stroke={mirrorX ? '#63d2ff' : '#445c73'} stroke-dasharray={mirrorX ? '4 2' : '2 3'} stroke-width={mirrorX ? 1.3 : 0.9} />
        <line x1={faceLeft} y1={sy(0)} x2={faceRight} y2={sy(0)} stroke={mirrorY ? '#63d2ff' : '#445c73'} stroke-dasharray={mirrorY ? '4 2' : '2 3'} stroke-width={mirrorY ? 1.3 : 0.9} />

        <!-- Keepouts (screws on top, exit port on side) -->
        {#if activeFace === 'top'}
          {#each autoScrews as [scx, scy], i (i)}
            <circle cx={sx(scx)} cy={sy(scy)} r={Math.max(3, (settings.screw_diameter / 2) * scale)} fill="#dfe8f2" fill-opacity="0.7" stroke="#263c50" stroke-width="1">
              <title>Vite {i + 1}</title>
            </circle>
          {/each}
        {:else if activePortKeepout}
          {@const k = activePortKeepout}
          <rect
            x={sx(k.uMin)}
            y={sy(k.vMax)}
            width={Math.max(4, (k.uMax - k.uMin) * scale)}
            height={Math.max(4, (k.vMax - k.vMin) * scale)}
            fill="#f29c5c"
            fill-opacity="0.18"
            stroke="#f29c5c"
            stroke-width="1"
            stroke-dasharray="3 2"
          >
            <title>Ingombro uscita {k.label}</title>
          </rect>
        {/if}

        <!-- Other magnets on same face -->
        {#each otherFaceCopies as c, i (i)}
          <circle
            cx={sx(c.u)}
            cy={sy(c.v)}
            r={magRpx}
            fill={c.err ? '#ef6b73' : '#f2be5c'}
            fill-opacity="0.3"
            stroke={c.err ? '#ef6b73' : '#ffe4a8'}
            stroke-width="1"
            class="nme-other"
            role="button"
            tabindex="0"
            aria-label="Seleziona gruppo magneti {c.idx + 1}"
            onclick={() => (selectedIdx = c.idx)}
            onkeydown={(e) => { if (e.key === 'Enter' || e.key === ' ') selectedIdx = c.idx; }}
          />
        {/each}

        <!-- Margin guide lines for primary magnet -->
        {#if currentFaceHasMagnet}
        <line x1={faceLeft} y1={sy(activeV)} x2={sx(activeU - mr)} y2={sy(activeV)} stroke={primaryErr ? '#ef6b73' : '#4fd1b5'} stroke-width="0.9" stroke-dasharray="2 2" />
        <line x1={sx(activeU + mr)} y1={sy(activeV)} x2={faceRight} y2={sy(activeV)} stroke={primaryErr ? '#ef6b73' : '#4fd1b5'} stroke-width="0.9" stroke-dasharray="2 2" />
        <line x1={sx(activeU)} y1={faceTop} x2={sx(activeU)} y2={sy(activeV + mr)} stroke={primaryErr ? '#ef6b73' : '#4fd1b5'} stroke-width="0.9" stroke-dasharray="2 2" />
        <line x1={sx(activeU)} y1={sy(activeV - mr)} x2={sx(activeU)} y2={faceBottom} stroke={primaryErr ? '#ef6b73' : '#4fd1b5'} stroke-width="0.9" stroke-dasharray="2 2" />

        <!-- Clickable margin pills -->
        <g class="nme-quote" role="button" tabindex="0" aria-label="Margine sinistro {fmt(mLeft)} mm" onclick={() => startEditEdge('left', mLeft)} onkeydown={(e) => { if (e.key === 'Enter') startEditEdge('left', mLeft); }}>
          <rect x={faceLeft - 38} y={sy(activeV) - 7} width="32" height="14" rx="3" fill="#0f1d29" stroke={mLeft < 0.5 ? '#ef6b73' : '#4fd1b5'} stroke-width="0.8" />
          <text x={faceLeft - 22} y={sy(activeV) + 3.2} text-anchor="middle" class="nme-qtxt">{fmt(mLeft)}</text>
        </g>
        <g class="nme-quote" role="button" tabindex="0" aria-label="Margine destro {fmt(mRight)} mm" onclick={() => startEditEdge('right', mRight)} onkeydown={(e) => { if (e.key === 'Enter') startEditEdge('right', mRight); }}>
          <rect x={faceRight + 6} y={sy(activeV) - 7} width="32" height="14" rx="3" fill="#0f1d29" stroke={mRight < 0.5 ? '#ef6b73' : '#4fd1b5'} stroke-width="0.8" />
          <text x={faceRight + 22} y={sy(activeV) + 3.2} text-anchor="middle" class="nme-qtxt">{fmt(mRight)}</text>
        </g>
        <g class="nme-quote" role="button" tabindex="0" aria-label="Margine superiore {fmt(mTop)} mm" onclick={() => startEditEdge('top', mTop)} onkeydown={(e) => { if (e.key === 'Enter') startEditEdge('top', mTop); }}>
          <rect x={sx(activeU) - 16} y={faceTop - 19} width="32" height="14" rx="3" fill="#0f1d29" stroke={mTop < 0.5 ? '#ef6b73' : '#4fd1b5'} stroke-width="0.8" />
          <text x={sx(activeU)} y={faceTop - 8.8} text-anchor="middle" class="nme-qtxt">{fmt(mTop)}</text>
        </g>
        <g class="nme-quote" role="button" tabindex="0" aria-label="Margine inferiore {fmt(mBottom)} mm" onclick={() => startEditEdge('bottom', mBottom)} onkeydown={(e) => { if (e.key === 'Enter') startEditEdge('bottom', mBottom); }}>
          <rect x={sx(activeU) - 16} y={faceBottom + 5} width="32" height="14" rx="3" fill="#0f1d29" stroke={mBottom < 0.5 ? '#ef6b73' : '#4fd1b5'} stroke-width="0.8" />
          <text x={sx(activeU)} y={faceBottom + 15.2} text-anchor="middle" class="nme-qtxt">{fmt(mBottom)}</text>
        </g>

        <!-- Primary + mirrored magnet copies (drag primary!) -->
        {#each primaryCopies as c, i (i)}
          <circle
            cx={sx(c.u)}
            cy={sy(c.v)}
            r={magRpx}
            fill={c.err ? '#ef6b73' : '#f2be5c'}
            fill-opacity={c.isPrimary ? 0.85 : 0.45}
            stroke={c.err ? '#ffe0e2' : c.isPrimary ? '#fff9e6' : '#f2be5c'}
            stroke-width={c.isPrimary ? 1.8 : 1.1}
            stroke-dasharray={c.isPrimary ? undefined : '2.5 2'}
            class={c.isPrimary ? 'nme-drag' : ''}
            role={c.isPrimary ? 'slider' : undefined}
            tabindex={c.isPrimary ? 0 : undefined}
            aria-label={c.isPrimary ? `Magnete ${activeFace}` : undefined}
            aria-valuenow={c.isPrimary ? c.u : undefined}
            onpointerdown={c.isPrimary ? startDrag : undefined}
          >
            <title>{c.err ? c.err : `Magnete (${fmt(c.u)}, ${fmt(c.v)}) mm · trascina per spostare (Shift = 0,1 mm)`}</title>
          </circle>
        {/each}
        {:else}
          <text x={VIEW_W / 2} y={VIEW_H / 2 + 4} text-anchor="middle" class="nme-dim" fill="#8fb0cc">Nessun magnete su questa faccia</text>
        {/if}
        <text x={VIEW_W - 6} y={VIEW_H - 4} text-anchor="end" class="nme-dim">{fmt(frameW)} × {fmt(frameH)} mm</text>
      </svg>

      {#if editingEdge && editorPos}
        <input
          bind:this={quoteInputEl}
          class="nme-inline-input"
          style="left:{editorPos.left}%;top:{editorPos.top}%"
          type="text"
          bind:value={editValue}
          onblur={commitEdgeEdit}
          onkeydown={(e) => {
            if (e.key === 'Enter') commitEdgeEdit();
            else if (e.key === 'Escape') editingEdge = null;
          }}
        />
      {/if}
    </div>

    {#if currentFaceHasMagnet}
    <div class="nme-status" class:err={!!primaryErr || !depthOk}>
      {#if !depthOk}
        Profondità sede ({fmt(mzD)} mm) eccessiva per lo spessore ({fmt(wallMaxDepth)} mm).
      {:else if primaryErr}
        {primaryErr} · trascina il magnete o clicca una quota.
      {:else}
        OK · {primaryCopies.length} {primaryCopies.length === 1 ? 'sede' : 'sedi'} · trascina in 2D o clicca i numeri (Shift = 0,1 mm).
      {/if}
    </div>
    {/if}
    {/if}

    {#if part !== 'canvas'}
    <div class="nme-list-head">
      <span>Gruppi magneti ({items.length})</span>
      <button type="button" class="mini" disabled={items.length >= 24} onclick={addMagnet}>+ Magnete</button>
    </div>
    <div class="nme-list">
      {#each items as it, idx (idx)}
        {@const copies = symExpand(it.u, it.v, Boolean(it.mirror_x), Boolean(it.mirror_y)).length}
        <div class="nme-item" class:active={idx === safeIdx}>
          <button type="button" onclick={() => (selectedIdx = idx)}>
            <b>M{idx + 1}</b> · {FACE_OPTIONS.find((f) => f.id === it.face)?.short ?? it.face} · ×{copies} ({fmt(it.u)}, {fmt(it.v)})
          </button>
          <button type="button" class="nme-del" onclick={() => removeMagnet(idx)} title="Elimina gruppo magneti">×</button>
        </div>
      {/each}
    </div>

    <div class="fields">
      <DimensionInput label="Diametro magnete (mm)" min={1.5} max={15} step={0.1} value={settings.magnet_diameter ?? 5} onChange={(v) => onChange({ magnet_diameter: v })} />
      <DimensionInput label="Profondità sede (mm)" min={0.4} max={6} step={0.1} value={settings.magnet_depth ?? 1.6} onChange={(v) => onChange({ magnet_depth: v })} />
      <DimensionInput label="Gioco magnete (mm)" min={0} max={0.8} step={0.05} value={settings.magnet_clearance ?? 0.15} onChange={(v) => onChange({ magnet_clearance: v })} />
    </div>
    <div class="row" style="gap:4px">
      <button type="button" class="mini" onclick={() => patchCurrent({ u: 0, v: 0 })}>Centra (0, 0)</button>
      {#if settings.magnet_items != null}
        <button type="button" class="mini" onclick={() => onChange({ magnet_items: null })}>Usa distribuzione automatica</button>
      {/if}
    </div>
    {/if}
  {:else if part === 'canvas'}
    <div class="nme-empty-canvas">Spunta <b>Attiva sedi magneti</b> a sinistra per aprire la vista 2D della faccia.</div>
  {/if}
</div>

<style>
  .nme-wrap { display: flex; flex-direction: column; gap: 6px; }
  .fp-label { font-size: 10.5px; color: #9ab3c9; font-weight: 600; }
  .fp-faces { display: flex; flex-wrap: wrap; gap: 3px; }
  .fp-face-btn { display: inline-flex; align-items: center; gap: 4px; padding: 3px 6px; font-size: 10px; border-radius: 4px; border: 1px solid #2b4257; background: #13202d; color: #c7dcf0; cursor: pointer; }
  .fp-face-btn.has-mag { border-color: #d4a13c; color: #ffe7a8; }
  .fp-face-btn.active { border-color: #5eb8ff; background: #1d405c; color: #e8f5ff; font-weight: 600; }
  .fp-mag-badge { display: inline-flex; align-items: center; justify-content: center; min-width: 14px; height: 14px; padding: 0 3px; border-radius: 99px; background: #f2be5c; color: #161d26; font-size: 9px; font-weight: 800; line-height: 1; }
  .nme-clear-face { margin-left: auto; padding: 2px 6px; font-size: 10px; border-radius: 4px; border: 1px solid #964148; background: #3b1d22; color: #ffb4ba; cursor: pointer; }
  .nme-clear-face:hover { background: #54252d; }
  .nme-empty-face-row { display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 5px 7px; border-radius: 5px; background: #121e29; border: 1px dashed #31485e; font-size: 10.5px; color: #9db6cc; }
  .fp-sym-row { display: flex; align-items: center; gap: 3px; flex-wrap: wrap; }
  .fp-sym-btn { padding: 2px 7px; font-size: 10px; border-radius: 4px; border: 1px solid #2b4257; background: #13202d; color: #c7dcf0; cursor: pointer; }
  .fp-sym-btn.active { border-color: #4fd1b5; background: #163b34; color: #c7fff1; font-weight: 600; }
  .fp-svg-wrap { position: relative; background: #0d161f; border: 1px solid #2b4054; border-radius: 6px; overflow: hidden; }
  .fp-svg { display: block; width: 100%; height: auto; user-select: none; touch-action: none; }
  .nme-drag { cursor: grab; }
  .nme-drag:active { cursor: grabbing; }
  .nme-other { cursor: pointer; }
  .nme-quote { cursor: pointer; }
  .nme-qtxt { fill: #b8f2e4; font-size: 8.5px; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .nme-dim { fill: #80a6c5; font-size: 8.5px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .nme-inline-input { position: absolute; transform: translate(-50%, -50%); width: 48px; padding: 2px 4px; font-size: 10px; text-align: center; background: #0b141d; color: #fff; border: 1px solid #4fd1b5; border-radius: 4px; }
  .nme-status { padding: 4px 7px; border-radius: 5px; font-size: 10.5px; background: #132b26; border: 1px solid #2f6b5f; color: #a9f0dc; }
  .nme-status.err { background: #361c20; border-color: #b84a52; color: #ffc2c7; }
  .nme-list-head { display: flex; align-items: center; justify-content: space-between; font-size: 10.5px; color: #9ab3c9; font-weight: 600; }
  .nme-list { display: flex; flex-direction: column; gap: 3px; max-height: 110px; overflow-y: auto; }
  .nme-item { display: flex; align-items: center; gap: 4px; padding: 2px 5px; background: #131f2b; border: 1px solid #2b3f52; border-radius: 5px; }
  .nme-item.active { border-color: #ffd166; background: #1e2c3a; }
  .nme-item button:first-child { flex: 1; background: none; border: none; color: #dbe9f5; font-size: 10.5px; text-align: left; cursor: pointer; padding: 2px 0; }
  .nme-del { display: inline-flex; align-items: center; justify-content: center; padding: 0; font-size: 13px; background: #3b1d22; border: 1px solid #964148; color: #ffb4ba; border-radius: 4px; width: 22px; height: 22px; cursor: pointer; line-height: 1; flex-shrink: 0; }
  .nme-canvas-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px; padding: 5px 8px; background: #121f2b; border-bottom: 1px solid #233446; font-size: 10.5px; color: #b8d3eb; }
  .nme-empty-canvas { flex: 1; display: grid; place-items: center; padding: 16px; text-align: center; font-size: 11.5px; color: #8ea7bd; background: #0d161f; border: 1px dashed #2d445a; border-radius: 6px; }
</style>
