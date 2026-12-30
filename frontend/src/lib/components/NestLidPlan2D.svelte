<script lang="ts">
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import type { NestSelection } from '$lib/editor/nestBounds';

  type ModularCmd = Extract<MechanicalCommand, { kind: 'modular_nest' }>;
  type SideIdx = 0 | 1 | 2 | 3; // 0=left(-X), 1=right(+X), 2=bottom(-Y), 3=top(+Y)
  type DragTarget =
    | { kind: 'rim'; side: SideIdx }
    | { kind: 'panel'; side: SideIdx }
    | { kind: 'frame'; side: SideIdx }
    | { kind: 'screw'; index: number };
  type QuoteKey = 'lid_rim' | 'panel_inset' | 'frame_width' | 'screw_x' | 'screw_y';
  type ScrewSym = 'free' | 'x' | 'y' | 'xy';
  type SideMode = 'sym' | 'axis' | 'single';

  let {
    settings: settingsProp,
    height = 250,
    selection = null,
    onSelect,
    onChange
  }: {
    settings: ModularCmd;
    height?: number;
    selection?: NestSelection | null;
    onSelect?: (sel: NestSelection | null) => void;
    onChange: (patch: Partial<ModularCmd>) => void;
  } = $props();

  let svgEl = $state<SVGSVGElement | null>(null);
  let drag = $state<DragTarget | null>(null);
  let dragPatch = $state<Partial<ModularCmd> | null>(null);
  let settings = $derived(dragPatch ? { ...settingsProp, ...dragPatch } : settingsProp);
  let sideMode = $state<SideMode>('sym');
  let screwSym = $state<ScrewSym>('xy');
  let selectedScrewIdx = $state<number | null>(null);
  let editingQuote = $state<QuoteKey | null>(null);
  let editValue = $state('');
  let quoteInputEl = $state<HTMLInputElement | null>(null);

  $effect(() => {
    if (editingQuote && quoteInputEl) {
      quoteInputEl.focus();
      quoteInputEl.select();
    }
  });

  const VIEW_W = 468;
  const VIEW_H = 266;
  const PLAN_CX = 184;
  const PLAN_CY = 132;
  const PLAN_W = 272;
  const PLAN_H = 186;

  let w = $derived(Math.max(20, settings.width));
  let l = $derived(Math.max(20, settings.length));
  let h = $derived(Math.max(10, settings.height));
  let t = $derived(settings.wall);
  let mode = $derived(settings.lid_mode ?? 'recess');
  let framed = $derived(mode === 'frame');
  let recessed = $derived(mode !== 'surface');

  const toSides = (scalar: number, custom?: [number, number, number, number] | null): [number, number, number, number] =>
    custom ? [custom[0], custom[1], custom[2], custom[3]] : [scalar, scalar, scalar, scalar];

  // Exact LidStack math matching backend/forma/cad/lid_stack.py (supports asymmetric per-side insets!)
  let lidDepth = $derived((settings.lid_recess_depth ?? -1) === -1 ? settings.lid : (settings.lid_recess_depth ?? settings.lid));
  let lidZ = $derived(recessed ? h - lidDepth : h);
  let lidRim = $derived(settings.lid_rim ?? 1.2);
  let rimS = $derived<[number, number, number, number]>(toSides(lidRim, settings.lid_rim_sides));
  let lidG = $derived(settings.lid_fit_clearance ?? 0.25);
  let lidInsetS = $derived<[number, number, number, number]>([rimS[0] + lidG, rimS[1] + lidG, rimS[2] + lidG, rimS[3] + lidG]);
  let lidInset = $derived(lidInsetS[0]);
  let pg = $derived((settings.panel_fit_clearance ?? -1) === -1 ? lidG : (settings.panel_fit_clearance ?? lidG));
  let panelInset = $derived(settings.panel_inset ?? 10);
  let panelInsetS = $derived<[number, number, number, number]>(toSides(panelInset, settings.panel_inset_sides));
  let panelPocketS = $derived<[number, number, number, number]>([
    panelInsetS[0] - pg, panelInsetS[1] - pg, panelInsetS[2] - pg, panelInsetS[3] - pg
  ]);
  let frameWidth = $derived(settings.frame_width ?? 14);
  let frameWidthS = $derived<[number, number, number, number]>(toSides(frameWidth, settings.frame_width_sides));
  let openInsetS = $derived<[number, number, number, number]>([
    lidInsetS[0] + frameWidthS[0],
    lidInsetS[1] + frameWidthS[1],
    lidInsetS[2] + frameWidthS[2],
    lidInsetS[3] + frameWidthS[3]
  ]);
  let openInset = $derived(openInsetS[0]);
  let panelZ = $derived(framed ? lidZ - (settings.panel_gap ?? 0) - (settings.panel_thickness ?? 2) : lidZ);
  let supportBase = $derived(panelZ - (settings.lid_support_thickness ?? 4));
  let supportOverlap = $derived(settings.panel_support_overlap ?? 1.5);
  let supportInsetS = $derived<[number, number, number, number]>(
    framed
      ? ([0, 1, 2, 3].map((i) => Math.max(t, openInsetS[i], panelInsetS[i] + supportOverlap)) as [number, number, number, number])
      : ([0, 1, 2, 3].map((i) => Math.max(t, lidInsetS[i] + supportOverlap, t + settings.rim_width)) as [number, number, number, number])
  );
  let isAsymmetric = $derived(Boolean(settings.lid_rim_sides || settings.panel_inset_sides || settings.frame_width_sides));
  let sealWidth = $derived(settings.seal_width ?? 0);
  let sealInset = $derived(settings.seal_inset ?? 3);
  let sealDepth = $derived(settings.seal_depth ?? 1);
  let sealOuter = $derived(Math.max(0.2, sealInset - sealWidth / 2));
  let sealInner = $derived(Math.max(sealOuter + 0.4, sealInset + sealWidth / 2));
  let sealBad = $derived.by(() => {
    if (sealWidth <= 0) return '';
    if ((settings.layout ?? 'assembly') !== 'assembly') return 'Guarnizione visibile solo in posa Assemblato.';
    const minValid = framed ? Math.max(...panelInsetS) + 0.8 : recessed ? Math.max(...lidInsetS) + 0.8 : t + 0.8;
    const maxValid = framed ? Math.min(...supportInsetS) - 0.8 : recessed ? Math.min(...supportInsetS) - 0.8 : t + settings.rim_width - 0.8;
    if (sealOuter < minValid - 1e-3 || sealInner > maxValid + 1e-3) {
      return `Gola guarnizione (${fmt(sealInset)} mm) fuori dalla battuta utile [${fmt(minValid)}–${fmt(maxValid)} mm].`;
    }
    return '';
  });
  // Exact gate slot footprints matching backend/forma/cad/nest.py:98-110
  let gateSlots = $derived.by<{ side: string; x: number; y: number; du: number; dv: number; bad: boolean; innerMm: number; minFw: number; isFemale: boolean }[]>(() => {
    const g = settings.clearance;
    const sw = settings.gate_thickness + 2 * g;
    const sl = settings.opening_width + 2 * settings.gate_overlap + 2 * g;
    const blockw = sw + 2 * settings.gate_rail;
    const extent = t + settings.overlap_depth + settings.collar + g;
    const list: { side: string; x: number; y: number; du: number; dv: number; bad: boolean; innerMm: number; minFw: number; isFemale: boolean }[] = [];
    const add = (side: string, sIdx: SideIdx, x: number, y: number, du: number, dv: number, innerMm: number, isFemale: boolean) => {
      const winIn = openInsetS[sIdx];
      const bad = framed && innerMm + 0.8 > winIn;
      const minFw = Number((innerMm + 0.8 - lidInsetS[sIdx]).toFixed(1));
      list.push({ side, x, y, du, dv, bad, innerMm: Number(innerMm.toFixed(1)), minFw, isFemale });
    };
    if (settings.left_enabled ?? true) {
      const xx = -w / 2 + extent + blockw / 2;
      add('−X', 0, xx, settings.left_offset, sw, sl, w / 2 - (Math.abs(xx) - sw / 2), true);
    }
    if (settings.right_enabled ?? true) {
      const xx = w / 2 - t - blockw / 2;
      add('+X', 1, xx, settings.right_offset, sw, sl, w / 2 - (Math.abs(xx) - sw / 2), false);
    }
    if (settings.top_enabled) {
      const yy = l / 2 - t - blockw / 2;
      add('+Y', 3, settings.top_offset ?? 0, yy, sl, sw, l / 2 - (Math.abs(yy) - sw / 2), false);
    }
    if (settings.bottom_enabled) {
      const yy = -l / 2 + extent + blockw / 2;
      add('−Y', 2, settings.bottom_offset ?? 0, yy, sl, sw, l / 2 - (Math.abs(yy) - sw / 2), true);
    }
    return list;
  });
  let badGateSlot = $derived(gateSlots.find((s) => s.bad) ?? null);
  let rOut = $derived(Math.min(settings.corner_radius ?? 0, Math.min(w, l) / 2));

  // Validation matching backend/forma/cad/lid_stack.py:16-26
  let lidErr = $derived.by(() => {
    if (!recessed) return '';
    if (lidDepth < settings.lid || supportBase < settings.floor + 1) {
      return `Profondità scasso / battuta eccessiva (base ${supportBase.toFixed(1)} mm < fondo+1 ${(settings.floor + 1).toFixed(1)} mm).`;
    }
    if (framed) {
      const names = ['Sinistra (−X)', 'Destra (+X)', 'Basso (−Y)', 'Alto (+Y)'];
      for (let i = 0; i < 4; i++) {
        if (panelPocketS[i] < lidInsetS[i] + 0.8) {
          return `Scasso lastra (${names[i]}) troppo esterno: aumenta ad almeno ${(lidInsetS[i] + pg + 0.8).toFixed(1)} mm.`;
        }
        if (openInsetS[i] - panelInsetS[i] < 0.8) {
          return `Finestra cornice (${names[i]}) troppo vicina al bordo lastra.`;
        }
      }
    }
    if (Math.min(w - supportInsetS[0] - supportInsetS[1], l - supportInsetS[2] - supportInsetS[3]) < 4) {
      return 'Apertura interna battuta troppo piccola.';
    }
    return '';
  });

  let scale = $derived(Math.min(PLAN_W / w, PLAN_H / l));
  const sx = (x: number) => PLAN_CX + x * scale;
  const sy = (y: number) => PLAN_CY - y * scale;
  const fmt = (n: number) => Number(n.toFixed(1)).toString();

  function rectAttrs(inset: number | [number, number, number, number]) {
    const ins: [number, number, number, number] = typeof inset === 'number' ? [inset, inset, inset, inset] : inset;
    const rw = Math.max(2, w - ins[0] - ins[1]);
    const rl = Math.max(2, l - ins[2] - ins[3]);
    const cx = (ins[0] - ins[1]) / 2;
    const cy = (ins[2] - ins[3]) / 2;
    const rr = Math.max(0, rOut - Math.min(...ins)) * scale;
    return { x: sx(cx - rw / 2), y: sy(cy + rl / 2), width: rw * scale, height: rl * scale, rx: rr };
  }
  let rOuter = $derived(rectAttrs(0));
  let rSup = $derived(rectAttrs(recessed ? supportInsetS : t));
  let rRim = $derived(rectAttrs(rimS));
  let rPanel = $derived(rectAttrs(panelPocketS));
  let rWin = $derived(rectAttrs(openInsetS));

  let autoScrews = $derived.by<[number, number][]>(() => {
    const cnt = settings.screw_count;
    if (cnt <= 0) return [];
    const edge = settings.screw_edge;
    const yOff =
      mode === 'surface'
        ? l / 2 - t - settings.rim_width / 2
        : l / 2 - lidRim - lidG - settings.screw_diameter / 2 - 1.2;
    const pts: [number, number][] = [];
    for (const sgn of [-1, 1] as const) {
      for (let i = 0; i < cnt; i++) {
        const x = cnt === 1 ? 0 : -w / 2 + edge + (i * (w - 2 * edge)) / (cnt - 1);
        pts.push([Number(x.toFixed(2)), Number((sgn * yOff).toFixed(2))]);
      }
    }
    return pts;
  });

  let screwPts = $derived<[number, number][]>(settings.lid_holes ?? autoScrews);

  let activeScrewIdx = $derived.by<number | null>(() => {
    if (selectedScrewIdx !== null && selectedScrewIdx < screwPts.length) return selectedScrewIdx;
    if (selection?.kind === 'screw' && selection.index < screwPts.length) return selection.index;
    return screwPts.length ? 0 : null;
  });
  let activeScrewPt = $derived<[number, number] | null>(
    activeScrewIdx !== null ? screwPts[activeScrewIdx] : null
  );
  let activeScrewDistX = $derived(activeScrewPt ? Number((w / 2 - Math.abs(activeScrewPt[0])).toFixed(1)) : 0);
  let activeScrewDistY = $derived(activeScrewPt ? Number((l / 2 - Math.abs(activeScrewPt[1])).toFixed(1)) : 0);

  function buildSymScrews(x: number, y: number, mode: ScrewSym, idx: number): [number, number][] {
    const ax = Number(Math.abs(x).toFixed(2));
    const ay = Number(Math.abs(y).toFixed(2));
    if (mode === 'xy') {
      const xs = ax > 0.2 ? [-ax, ax] : [0];
      const ys = ay > 0.2 ? [-ay, ay] : [0];
      return ys.flatMap((py) => xs.map((px): [number, number] => [px, py]));
    }
    const base = screwPts.map((p) => [p[0], p[1]] as [number, number]);
    if (!base[idx]) return base;
    const orig = base[idx];
    const next = base.map((p, i): [number, number] => {
      if (i === idx) return [Number(x.toFixed(2)), Number(y.toFixed(2))];
      if (mode === 'x' && Math.abs(p[1] - orig[1]) < 1.2 && Math.sign(p[0] || 1) === -Math.sign(orig[0] || 1)) {
        return [Number((-x).toFixed(2)), Number(y.toFixed(2))];
      }
      if (mode === 'y' && Math.abs(p[0] - orig[0]) < 1.2 && Math.sign(p[1] || 1) === -Math.sign(orig[1] || 1)) {
        return [Number(x.toFixed(2)), Number((-y).toFixed(2))];
      }
      return p;
    });
    return next;
  }

  function applyScrewSymmetry(mode: ScrewSym) {
    screwSym = mode;
    if (mode === 'free' || activeScrewPt === null || activeScrewIdx === null) return;
    const next = buildSymScrews(activeScrewPt[0], activeScrewPt[1], mode, activeScrewIdx);
    onChange({ lid_holes: next });
    if (mode === 'xy') selectedScrewIdx = 0;
  }

  function isScrewInvalid(x: number, y: number): boolean {
    if (!recessed) return false;
    const m = settings.screw_diameter / 2 + 0.8;
    const outsideLid =
      x - m < -w / 2 + lidInsetS[0] ||
      x + m > w / 2 - lidInsetS[1] ||
      y - m < -l / 2 + lidInsetS[2] ||
      y + m > l / 2 - lidInsetS[3];
    if (outsideLid) return true;
    if (framed) {
      const insidePanel =
        x + m > -w / 2 + panelPocketS[0] &&
        x - m < w / 2 - panelPocketS[1] &&
        y + m > -l / 2 + panelPocketS[2] &&
        y - m < l / 2 - panelPocketS[3];
      const insideWin =
        x + m > -w / 2 + openInsetS[0] &&
        x - m < w / 2 - openInsetS[1] &&
        y + m > -l / 2 + openInsetS[2] &&
        y - m < l / 2 - openInsetS[3];
      if (insidePanel || insideWin) return true;
    }
    return false;
  }

  // Right-side vertical Z cross-section (shows the 2 stepped recesses cleanly!)
  const SEC_X = 342;
  const SEC_W = 104;
  const SEC_Y0 = 216;
  const SEC_H = 152;
  let totalTopZ = $derived((recessed ? lidZ : h) + settings.lid + (settings.opaque_cover ? (settings.opaque_cover_thickness ?? 2) : 0));
  let zScale = $derived(SEC_H / Math.max(16, totalTopZ + 4));
  const sz = (z: number) => SEC_Y0 - z * zScale;

  function clientToWorld(clientX: number, clientY: number): [number, number] | null {
    if (!svgEl) return null;
    const r = svgEl.getBoundingClientRect();
    const vx = ((clientX - r.left) / Math.max(1, r.width)) * VIEW_W;
    const vy = ((clientY - r.top) / Math.max(1, r.height)) * VIEW_H;
    return [(vx - PLAN_CX) / scale, (PLAN_CY - vy) / scale];
  }

  function startDrag(target: DragTarget, e: PointerEvent) {
    if (editingQuote) return;
    e.preventDefault();
    e.stopPropagation();
    drag = target;
    (e.currentTarget as Element).setPointerCapture?.(e.pointerId);
  }

  function updateSideValues(
    current: [number, number, number, number],
    side: SideIdx,
    val: number
  ): [number, number, number, number] {
    if (sideMode === 'sym') return [val, val, val, val];
    const next: [number, number, number, number] = [...current];
    if (sideMode === 'axis') {
      if (side === 0 || side === 1) {
        next[0] = val;
        next[1] = val;
      } else {
        next[2] = val;
        next[3] = val;
      }
      return next;
    }
    next[side] = val;
    return next;
  }

  function resetSymmetric() {
    onChange({
      lid_rim_sides: null,
      panel_inset_sides: null,
      frame_width_sides: null
    });
    sideMode = 'sym';
  }

  function onPointerMove(e: PointerEvent) {
    if (!drag) return;
    const pt = clientToWorld(e.clientX, e.clientY);
    if (!pt) return;
    const step = e.shiftKey ? 0.1 : 0.5;
    const round = (v: number) => Number((Math.round(v / step) * step).toFixed(2));
    const [wx, wy] = pt;

    if (drag.kind === 'rim' || drag.kind === 'panel' || drag.kind === 'frame') {
      const s = drag.side;
      const distFromEdge =
        s === 0 ? wx + w / 2 : s === 1 ? w / 2 - wx : s === 2 ? wy + l / 2 : l / 2 - wy;
      const maxSpan = s === 0 || s === 1 ? w / 2 - 3 : l / 2 - 3;
      if (drag.kind === 'rim') {
        const val = Math.max(0.8, Math.min(Math.min(12, maxSpan), round(distFromEdge)));
        dragPatch =
          sideMode === 'sym'
            ? { lid_rim: val, lid_rim_sides: null }
            : { lid_rim_sides: updateSideValues(rimS, s, val) };
      } else if (drag.kind === 'panel') {
        const minP = Math.max(2, lidInsetS[s] + pg + 0.8);
        const val = Math.max(minP, Math.min(Math.min(35, maxSpan), round(distFromEdge + pg)));
        dragPatch =
          sideMode === 'sym'
            ? { panel_inset: val, panel_inset_sides: null }
            : { panel_inset_sides: updateSideValues(panelInsetS, s, val) };
      } else {
        const minF = Math.max(2, framed ? panelInsetS[s] + 0.8 - lidInsetS[s] : 2);
        const val = Math.max(minF, Math.min(Math.min(40, maxSpan), round(distFromEdge - lidInsetS[s])));
        dragPatch =
          sideMode === 'sym'
            ? { frame_width: val, frame_width_sides: null }
            : { frame_width_sides: updateSideValues(frameWidthS, s, val) };
      }
    } else if (drag.kind === 'screw') {
      const idx = drag.index;
      const limX = w / 2 - t - settings.screw_diameter / 2 - 0.5;
      const limY = l / 2 - t - settings.screw_diameter / 2 - 0.5;
      const nx = Math.max(-limX, Math.min(limX, round(wx)));
      const ny = Math.max(-limY, Math.min(limY, round(wy)));
      const next = buildSymScrews(nx, ny, screwSym, idx);
      dragPatch = { lid_holes: next };
    }
  }

  function endDrag() {
    const finalPatch = dragPatch;
    drag = null;
    dragPatch = null;
    if (finalPatch) onChange(finalPatch);
  }

  function startEdit(key: QuoteKey, val: number) {
    editingQuote = key;
    editValue = String(Number(val.toFixed(2)));
  }

  function commitEdit() {
    if (!editingQuote) return;
    const k = editingQuote;
    const parsed = Number(String(editValue ?? '').trim().replace(',', '.'));
    editingQuote = null;
    if (!Number.isFinite(parsed) || parsed < 0) return;
    if (k === 'lid_rim') onChange({ lid_rim: Math.max(0.8, Math.min(12, parsed)) });
    else if (k === 'panel_inset') onChange({ panel_inset: Math.max(2, Math.min(35, parsed)) });
    else if (k === 'frame_width') onChange({ frame_width: Math.max(2, Math.min(40, parsed)) });
    else if (activeScrewPt && activeScrewIdx !== null) {
      const limX = w / 2 - t - settings.screw_diameter / 2 - 0.5;
      const limY = l / 2 - t - settings.screw_diameter / 2 - 0.5;
      if (k === 'screw_x') {
        const signX = activeScrewPt[0] < 0 ? -1 : 1;
        const nx = signX * Math.max(0, Math.min(limX, w / 2 - parsed));
        onChange({ lid_holes: buildSymScrews(nx, activeScrewPt[1], screwSym, activeScrewIdx) });
      } else {
        const signY = activeScrewPt[1] < 0 ? -1 : 1;
        const ny = signY * Math.max(0, Math.min(limY, l / 2 - parsed));
        onChange({ lid_holes: buildSymScrews(activeScrewPt[0], ny, screwSym, activeScrewIdx) });
      }
    }
  }
</script>

<div class="nlp-wrap" style="height:{height}px">
  <div class="nlp-quotes-bar">
    {#if recessed}
      <button type="button" class="nlp-qchip c-rim" onclick={() => startEdit('lid_rim', lidRim)} title="Clicca per modificare Bordo esterno residuo (Scasso 1)">
        Scasso 1 (bordo): <b>{fmt(lidRim)} mm</b>
      </button>
    {/if}
    {#if framed}
      <button type="button" class="nlp-qchip c-panel" onclick={() => startEdit('panel_inset', panelInset)} title="Clicca per modificare Rientro bordo lastra (Scasso 2)">
        Scasso 2 (lastra): <b>{fmt(panelInset)} mm</b>
      </button>
      <button type="button" class="nlp-qchip c-frame" onclick={() => startEdit('frame_width', frameWidth)} title="Clicca per modificare Larghezza cornice">
        Cornice: <b>{fmt(frameWidth)} mm</b>
      </button>
    {/if}
    {#if activeScrewPt}
      <button type="button" class="nlp-qchip c-screw" onclick={() => startEdit('screw_x', activeScrewDistX)} title="Distanza centro vite dal bordo X">
        Vite X: <b>{fmt(activeScrewDistX)}</b>
      </button>
      <button type="button" class="nlp-qchip c-screw" onclick={() => startEdit('screw_y', activeScrewDistY)} title="Distanza centro vite dal bordo Y">
        Vite Y: <b>{fmt(activeScrewDistY)}</b>
      </button>
    {/if}
    <div class="nlp-sym-group" role="group" aria-label="Ridimensionamento scassi">
      <span>Scassi:</span>
      <button type="button" class:active={sideMode === 'sym'} onclick={() => (sideMode = 'sym')} title="Ridimensiona tutti e 4 i lati insieme">Simm.</button>
      <button type="button" class:active={sideMode === 'axis'} onclick={() => (sideMode = 'axis')} title="Ridimensiona sinistra+destra oppure sopra+sotto insieme">Asse</button>
      <button type="button" class:active={sideMode === 'single'} onclick={() => (sideMode = 'single')} title="Ridimensiona ogni singolo lato indipendentemente">1 lato</button>
      {#if isAsymmetric}
        <button type="button" class="nlp-reset-sym" onclick={resetSymmetric} title="Ripristina scassi simmetrici su tutti i lati">↺ Simmetrico</button>
      {/if}
    </div>
    <div class="nlp-sym-group" role="group" aria-label="Simmetria viti">
      <span>Viti:</span>
      <button type="button" class:active={screwSym === 'free'} onclick={() => applyScrewSymmetry('free')}>Libere</button>
      <button type="button" class:active={screwSym === 'x'} onclick={() => applyScrewSymmetry('x')}>2·X</button>
      <button type="button" class:active={screwSym === 'y'} onclick={() => applyScrewSymmetry('y')}>2·Y</button>
      <button type="button" class:active={screwSym === 'xy'} onclick={() => applyScrewSymmetry('xy')}>4·Simm.</button>
    </div>
    {#if editingQuote}
      <div class="nlp-inline-edit">
        <span>{editingQuote === 'lid_rim' ? 'Bordo' : editingQuote === 'panel_inset' ? 'Lastra' : editingQuote === 'frame_width' ? 'Cornice' : editingQuote === 'screw_x' ? 'Vite X' : 'Vite Y'}:</span>
        <input
          bind:this={quoteInputEl}
          type="text"
          bind:value={editValue}
          onblur={commitEdit}
          onkeydown={(e) => {
            if (e.key === 'Enter') commitEdit();
            else if (e.key === 'Escape') editingQuote = null;
          }}
        />
        <span>mm</span>
      </div>
    {/if}
  </div>

  <svg
    bind:this={svgEl}
    viewBox="0 0 {VIEW_W} {VIEW_H}"
    class="nlp-svg"
    role="img"
    aria-label="Vista 2D e sezione degli scassi del coperchio: trascina i bordi per modificare le quote"
    onpointermove={onPointerMove}
    onpointerup={endDrag}
    onpointercancel={endDrag}
  >
    <!-- Outer body -->
    <rect {...rOuter} fill="#182633" stroke="#6ecbff" stroke-width="1.4" />

    <!-- Subtle internal walls ghost for orientation -->
    {#if settings.path_walls?.length}
      <g opacity="0.2" pointer-events="none">
        {#each settings.path_walls as pw, i (i)}
          {#if pw.kind === 'line'}
            <line x1={sx(pw.start[0])} y1={sy(pw.start[1])} x2={sx(pw.end[0])} y2={sy(pw.end[1])} stroke="#7aa3c4" stroke-width={Math.max(1.5, pw.thickness * scale)} />
          {/if}
        {/each}
      </g>
    {/if}

    <!-- Cavity / lower support opening -->
    <rect {...rSup} fill="#0e161f" stroke="#476177" stroke-width="0.9" stroke-dasharray="3 2" />

    <!-- Integrated gasket groove (2D ring!) -->
    {#if sealWidth > 0}
      {@const rSeal = rectAttrs(sealInset)}
      <rect
        {...rSeal}
        fill="none"
        stroke={sealBad ? '#ef6b73' : '#29966b'}
        stroke-width={Math.max(2.2, sealWidth * scale)}
        stroke-opacity="0.88"
        pointer-events="none"
      />
    {/if}

    <!-- Recess 1: outer lid / frame pocket (draggable edge per side!) -->
    {#if recessed}
      <rect {...rRim} fill="#254259" fill-opacity="0.35" stroke={drag?.kind === 'rim' ? '#ffd166' : '#5eb8ff'} stroke-width={drag?.kind === 'rim' ? 2.4 : 1.8} />
      <rect class="nlp-drag" x={rRim.x - 4} y={rRim.y - 4} width={rRim.width + 8} height={8} fill="transparent" role="slider" tabindex="0" aria-label="Bordo scasso 1 superiore" aria-valuenow={rimS[3]} onpointerdown={(e) => startDrag({ kind: 'rim', side: 3 }, e)}><title>Trascina lato +Y scasso 1 ({fmt(rimS[3])} mm)</title></rect>
      <rect class="nlp-drag" x={rRim.x - 4} y={rRim.y + rRim.height - 4} width={rRim.width + 8} height={8} fill="transparent" role="slider" tabindex="0" aria-label="Bordo scasso 1 inferiore" aria-valuenow={rimS[2]} onpointerdown={(e) => startDrag({ kind: 'rim', side: 2 }, e)}><title>Trascina lato −Y scasso 1 ({fmt(rimS[2])} mm)</title></rect>
      <rect class="nlp-drag-x" x={rRim.x - 4} y={rRim.y} width={8} height={rRim.height} fill="transparent" role="slider" tabindex="0" aria-label="Bordo scasso 1 sinistro" aria-valuenow={rimS[0]} onpointerdown={(e) => startDrag({ kind: 'rim', side: 0 }, e)}><title>Trascina lato −X scasso 1 ({fmt(rimS[0])} mm)</title></rect>
      <rect class="nlp-drag-x" x={rRim.x + rRim.width - 4} y={rRim.y} width={8} height={rRim.height} fill="transparent" role="slider" tabindex="0" aria-label="Bordo scasso 1 destro" aria-valuenow={rimS[1]} onpointerdown={(e) => startDrag({ kind: 'rim', side: 1 }, e)}><title>Trascina lato +X scasso 1 ({fmt(rimS[1])} mm)</title></rect>
    {/if}

    <!-- Recess 2: transparent panel seat (draggable edge per side!) -->
    {#if framed}
      <rect {...rPanel} fill="#f2be5c" fill-opacity="0.16" stroke={drag?.kind === 'panel' ? '#ffe599' : '#f2be5c'} stroke-width={drag?.kind === 'panel' ? 2.4 : 1.7} stroke-dasharray="5 2.5" />
      <rect class="nlp-drag" x={rPanel.x - 4} y={rPanel.y - 4} width={rPanel.width + 8} height={8} fill="transparent" role="slider" tabindex="0" aria-label="Scasso lastra superiore" aria-valuenow={panelInsetS[3]} onpointerdown={(e) => startDrag({ kind: 'panel', side: 3 }, e)}><title>Trascina lato +Y lastra ({fmt(panelInsetS[3])} mm)</title></rect>
      <rect class="nlp-drag" x={rPanel.x - 4} y={rPanel.y + rPanel.height - 4} width={rPanel.width + 8} height={8} fill="transparent" role="slider" tabindex="0" aria-label="Scasso lastra inferiore" aria-valuenow={panelInsetS[2]} onpointerdown={(e) => startDrag({ kind: 'panel', side: 2 }, e)}><title>Trascina lato −Y lastra ({fmt(panelInsetS[2])} mm)</title></rect>
      <rect class="nlp-drag-x" x={rPanel.x - 4} y={rPanel.y} width={8} height={rPanel.height} fill="transparent" role="slider" tabindex="0" aria-label="Scasso lastra sinistro" aria-valuenow={panelInsetS[0]} onpointerdown={(e) => startDrag({ kind: 'panel', side: 0 }, e)}><title>Trascina lato −X lastra ({fmt(panelInsetS[0])} mm)</title></rect>
      <rect class="nlp-drag-x" x={rPanel.x + rPanel.width - 4} y={rPanel.y} width={8} height={rPanel.height} fill="transparent" role="slider" tabindex="0" aria-label="Scasso lastra destro" aria-valuenow={panelInsetS[1]} onpointerdown={(e) => startDrag({ kind: 'panel', side: 1 }, e)}><title>Trascina lato +X lastra ({fmt(panelInsetS[1])} mm)</title></rect>

      <!-- Upper frame opening (draggable edge per side!) -->
      <rect {...rWin} fill="#0e161f" fill-opacity="0.45" stroke={drag?.kind === 'frame' ? '#b8fff0' : '#4fd1b5'} stroke-width={drag?.kind === 'frame' ? 2.4 : 1.7} />
      <rect class="nlp-drag" x={rWin.x - 4} y={rWin.y - 4} width={rWin.width + 8} height={8} fill="transparent" role="slider" tabindex="0" aria-label="Finestra cornice superiore" aria-valuenow={frameWidthS[3]} onpointerdown={(e) => startDrag({ kind: 'frame', side: 3 }, e)}><title>Trascina lato +Y cornice ({fmt(frameWidthS[3])} mm)</title></rect>
      <rect class="nlp-drag" x={rWin.x - 4} y={rWin.y + rWin.height - 4} width={rWin.width + 8} height={8} fill="transparent" role="slider" tabindex="0" aria-label="Finestra cornice inferiore" aria-valuenow={frameWidthS[2]} onpointerdown={(e) => startDrag({ kind: 'frame', side: 2 }, e)}><title>Trascina lato −Y cornice ({fmt(frameWidthS[2])} mm)</title></rect>
      <rect class="nlp-drag-x" x={rWin.x - 4} y={rWin.y} width={8} height={rWin.height} fill="transparent" role="slider" tabindex="0" aria-label="Finestra cornice sinistra" aria-valuenow={frameWidthS[0]} onpointerdown={(e) => startDrag({ kind: 'frame', side: 0 }, e)}><title>Trascina lato −X cornice ({fmt(frameWidthS[0])} mm)</title></rect>
      <rect class="nlp-drag-x" x={rWin.x + rWin.width - 4} y={rWin.y} width={8} height={rWin.height} fill="transparent" role="slider" tabindex="0" aria-label="Finestra cornice destra" aria-valuenow={frameWidthS[1]} onpointerdown={(e) => startDrag({ kind: 'frame', side: 1 }, e)}><title>Trascina lato +X cornice ({fmt(frameWidthS[1])} mm)</title></rect>

      <!-- Live per-side dimension callouts -->
      <line x1={rOuter.x} y1={PLAN_CY} x2={rWin.x} y2={PLAN_CY} stroke="#4fd1b5" stroke-width="0.9" stroke-dasharray="2 2" pointer-events="none" />
      <rect x={rOuter.x + (rWin.x - rOuter.x) / 2 - 14} y={PLAN_CY - 7} width="28" height="13" rx="3" fill="#0d161f" stroke="#4fd1b5" stroke-width="0.7" pointer-events="none" />
      <text x={rOuter.x + (rWin.x - rOuter.x) / 2} y={PLAN_CY + 2.5} text-anchor="middle" class="nlp-mini-txt" fill="#a8fff0">{fmt(openInsetS[0])}</text>

      {#if Math.abs(openInsetS[1] - openInsetS[0]) > 0.1}
        <line x1={rWin.x + rWin.width} y1={PLAN_CY} x2={rOuter.x + rOuter.width} y2={PLAN_CY} stroke="#4fd1b5" stroke-width="0.9" stroke-dasharray="2 2" pointer-events="none" />
        <rect x={rWin.x + rWin.width + (rOuter.x + rOuter.width - (rWin.x + rWin.width)) / 2 - 14} y={PLAN_CY - 7} width="28" height="13" rx="3" fill="#0d161f" stroke="#4fd1b5" stroke-width="0.7" pointer-events="none" />
        <text x={rWin.x + rWin.width + (rOuter.x + rOuter.width - (rWin.x + rWin.width)) / 2} y={PLAN_CY + 2.5} text-anchor="middle" class="nlp-mini-txt" fill="#a8fff0">{fmt(openInsetS[1])}</text>
      {/if}

      <line x1={PLAN_CX} y1={rOuter.y} x2={PLAN_CX} y2={rPanel.y} stroke="#f2be5c" stroke-width="0.9" stroke-dasharray="2 2" pointer-events="none" />
      <rect x={PLAN_CX - 15} y={rOuter.y + Math.max(2, (rPanel.y - rOuter.y) / 2 - 6)} width="30" height="12" rx="3" fill="#0d161f" stroke="#f2be5c" stroke-width="0.7" pointer-events="none" />
      <text x={PLAN_CX} y={rOuter.y + Math.max(10, (rPanel.y - rOuter.y) / 2 + 2.5)} text-anchor="middle" class="nlp-mini-txt" fill="#ffe19e">{fmt(panelInsetS[3])}</text>
    {:else if recessed}
      <line x1={PLAN_CX} y1={rOuter.y} x2={PLAN_CX} y2={rRim.y} stroke="#5eb8ff" stroke-width="0.9" pointer-events="none" />
      <text x={PLAN_CX + 18} y={rOuter.y + 10} class="nlp-mini-txt" fill="#9ed8ff">bordo {fmt(rimS[3])}</text>
    {/if}

    <!-- Gate slots on lid / frame (turns RED if breaking into the open window!) -->
    {#each gateSlots as gs (gs.side)}
      <rect
        x={sx(gs.x - gs.du / 2)}
        y={sy(gs.y + gs.dv / 2)}
        width={Math.max(3, gs.du * scale)}
        height={Math.max(6, gs.dv * scale)}
        rx="1.2"
        fill={gs.bad ? '#ef6b73' : gs.isFemale ? '#f29c5c' : '#4fd1b5'}
        fill-opacity={gs.bad ? 0.72 : 0.5}
        stroke={gs.bad ? '#ffe0e2' : '#0d161f'}
        stroke-width={gs.bad ? 1.5 : 0.8}
      >
        <title>
          {gs.bad
            ? `Fessura porticina ${gs.side} esce nella finestra (${gs.innerMm} mm > ${fmt(openInset)} mm): aumenta Larghezza cornice a ≥ ${gs.minFw} mm`
            : `Fessura porticina ${gs.side} (${gs.innerMm} mm dal bordo)`}
        </title>
      </rect>
    {/each}

    <!-- Subtle symmetry axes when linked -->
    {#if screwSym === 'x' || screwSym === 'xy'}
      <line x1={sx(0)} y1={rOuter.y} x2={sx(0)} y2={rOuter.y + rOuter.height} stroke="#63d2ff" stroke-opacity="0.45" stroke-width="0.9" stroke-dasharray="4 3" pointer-events="none" />
    {/if}
    {#if screwSym === 'y' || screwSym === 'xy'}
      <line x1={rOuter.x} y1={sy(0)} x2={rOuter.x + rOuter.width} y2={sy(0)} stroke="#63d2ff" stroke-opacity="0.45" stroke-width="0.9" stroke-dasharray="4 3" pointer-events="none" />
    {/if}

    <!-- Live edge quotes for active screw -->
    {#if activeScrewPt}
      {@const asx = sx(activeScrewPt[0])}
      {@const asy = sy(activeScrewPt[1])}
      {@const edgeX = activeScrewPt[0] < 0 ? rOuter.x : rOuter.x + rOuter.width}
      {@const edgeY = activeScrewPt[1] < 0 ? rOuter.y + rOuter.height : rOuter.y}
      <line x1={edgeX} y1={asy} x2={asx} y2={asy} stroke="#dfe8f2" stroke-opacity="0.7" stroke-width="0.9" stroke-dasharray="2 2" pointer-events="none" />
      <line x1={asx} y1={edgeY} x2={asx} y2={asy} stroke="#dfe8f2" stroke-opacity="0.7" stroke-width="0.9" stroke-dasharray="2 2" pointer-events="none" />
      <text x={(edgeX + asx) / 2} y={asy - 4} text-anchor="middle" class="nlp-mini-txt" fill="#eaf3fc" pointer-events="none">{fmt(activeScrewDistX)}</text>
      <text x={asx + (activeScrewPt[0] < 0 ? 12 : -12)} y={(edgeY + asy) / 2 + 2.5} text-anchor="middle" class="nlp-mini-txt" fill="#eaf3fc" pointer-events="none">{fmt(activeScrewDistY)}</text>
    {/if}

    <!-- Screws (draggable!) -->
    {#each screwPts as [px, py], i (i)}
      {@const bad = isScrewInvalid(px, py)}
      {@const isSel = activeScrewIdx === i}
      <circle
        class="nlp-drag-all"
        cx={sx(px)}
        cy={sy(py)}
        r={Math.max(4, (settings.screw_diameter / 2) * scale)}
        fill={bad ? '#ef6b73' : '#dfe8f2'}
        stroke={bad ? '#ffe0e2' : isSel ? '#ffd166' : '#274057'}
        stroke-width={bad || isSel ? 2.2 : 1.3}
        role="slider"
        tabindex="0"
        aria-label="Vite {i + 1}"
        aria-valuenow={px}
        onpointerdown={(e) => { selectedScrewIdx = i; onSelect?.({ kind: 'screw', index: i }); startDrag({ kind: 'screw', index: i }, e); }}
      >
        <title>{bad ? 'Vite fuori dal bordo coperchio o troppo vicina allo scasso' : `Vite ${i + 1}: bordo X ${fmt(w / 2 - Math.abs(px))} mm, bordo Y ${fmt(l / 2 - Math.abs(py))} mm`}</title>
      </circle>
    {/each}

    <!-- Outer mm quotes -->
    <text x={PLAN_CX} y={rOuter.y + rOuter.height + 16} text-anchor="middle" class="nlp-dim">{fmt(w)} mm</text>
    <text x={Math.max(12, rOuter.x - 14)} y={PLAN_CY} text-anchor="middle" transform="rotate(-90 {Math.max(12, rOuter.x - 14)} {PLAN_CY})" class="nlp-dim">{fmt(l)} mm</text>

    <!-- Vertical Z cross-section on the right (edge profile of the stepped recesses!) -->
    <line x1={SEC_X - 10} y1="16" x2={SEC_X - 10} y2={VIEW_H - 16} stroke="#283d52" stroke-width="1" />
    <text x={SEC_X + SEC_W / 2} y="24" text-anchor="middle" class="nlp-sec-title">SEZIONE Z</text>

    <!-- Wall exterior & floor -->
    <rect x={SEC_X} y={sz(h)} width={SEC_W} height={h * zScale} fill="#233749" stroke="#5eb8ff" stroke-width="0.9" />
    <rect x={SEC_X + 10} y={sz(h)} width={SEC_W - 10} height={(h - settings.floor) * zScale} fill="#0e161f" />
    {#if recessed}
      <!-- Support ledge -->
      <rect x={SEC_X + 10} y={sz(panelZ)} width={44} height={(settings.lid_support_thickness ?? 4) * zScale} fill="#36556f" stroke="#7fb0d4" stroke-width="0.7" />
      <!-- Scasso 1 (lid/frame) -->
      <rect x={SEC_X + 10} y={sz(lidZ + settings.lid)} width={framed ? 36 : SEC_W - 10} height={settings.lid * zScale} fill="#5eb8ff" fill-opacity="0.5" stroke="#5eb8ff" stroke-width="1" />
      {#if framed}
        <!-- Scasso 2 (transparent panel) -->
        <rect x={SEC_X + 24} y={sz(panelZ + (settings.panel_thickness ?? 2))} width={SEC_W - 24} height={(settings.panel_thickness ?? 2) * zScale} fill="#f2be5c" fill-opacity="0.55" stroke="#f2be5c" stroke-width="1" />
      {/if}
    {:else}
      <rect x={SEC_X} y={sz(h + settings.lid)} width={SEC_W} height={settings.lid * zScale} fill="#5eb8ff" fill-opacity="0.5" stroke="#5eb8ff" stroke-width="1" />
    {/if}
    {#if settings.opaque_cover}
      {@const ocZ = (recessed ? lidZ : h) + settings.lid}
      <rect x={SEC_X} y={sz(ocZ + (settings.opaque_cover_thickness ?? 2))} width={SEC_W} height={(settings.opaque_cover_thickness ?? 2) * zScale} fill="#3c4c61" stroke="#b8cde0" stroke-width="0.9" />
    {/if}
    {#if sealWidth > 0}
      <rect x={SEC_X + 28} y={sz(panelZ)} width={Math.max(4, sealWidth * 2.5)} height={Math.max(2.5, sealDepth * zScale)} fill={sealBad ? '#ef6b73' : '#29966b'} stroke="#b8ffe0" stroke-width="0.6" />
    {/if}

    <!-- Section labels -->
    <text x={SEC_X + SEC_W} y={sz(totalTopZ) - 5} text-anchor="end" class="nlp-mini-txt" fill="#cfe4f5">Z max {fmt(totalTopZ)}</text>
    <text x={SEC_X} y={SEC_Y0 + 14} class="nlp-mini-txt" fill="#8bb4d4">Fondo {fmt(settings.floor)}</text>
    {#if recessed}
      <text x={SEC_X + SEC_W} y={sz(lidZ) + 9} text-anchor="end" class="nlp-mini-txt" fill="#8cd1ff">Scasso 1: −{fmt(lidDepth)}</text>
    {/if}
    {#if framed}
      <text x={SEC_X + SEC_W} y={sz(panelZ) + 9} text-anchor="end" class="nlp-mini-txt" fill="#f5d58e">Lastra: {fmt(settings.panel_thickness ?? 2)}</text>
    {/if}
  </svg>

  {#if lidErr || sealBad || badGateSlot}
    <div class="nlp-err" role="alert">
      {lidErr ||
        (badGateSlot
          ? `Fessura porticina ${badGateSlot.side} esce nella finestra cornice (${badGateSlot.innerMm} mm > ${fmt(openInset)} mm). Aumenta Larghezza cornice a ≥ ${badGateSlot.minFw} mm o riduci Profondità innesto.`
          : sealBad)}
    </div>
  {/if}

  <div class="nlp-legend">
    <span><i style="background:#5eb8ff"></i> Scasso 1 (bordo · trascina)</span>
    {#if framed}
      <span><i style="background:#f2be5c"></i> Scasso 2 (lastra · trascina)</span>
      <span><i style="background:#4fd1b5"></i> Finestra cornice (trascina)</span>
    {/if}
    {#if sealWidth > 0}
      <span><i style="background:#29966b"></i> Guarnizione</span>
    {/if}
    <span><i style="background:#dfe8f2"></i> Viti</span>
    <span><i style="background:#ef6b73"></i> Errore quota</span>
  </div>
</div>

<style>
  .nlp-wrap { display: flex; flex-direction: column; background: #0d161f; border: 1px solid #2b4054; border-radius: 6px; overflow: hidden; }
  .nlp-quotes-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; padding: 4px 8px; background: #121f2b; border-bottom: 1px solid #233446; }
  .nlp-qchip { padding: 2px 7px; font-size: 10px; border-radius: 4px; background: #0e1a24; color: #dbe9f5; border: 1px solid #385168; cursor: pointer; }
  .nlp-qchip.c-rim { border-color: #5eb8ff88; color: #bde3ff; }
  .nlp-qchip.c-panel { border-color: #f2be5c88; color: #ffe5a8; }
  .nlp-qchip.c-frame { border-color: #4fd1b588; color: #b8fff0; }
  .nlp-qchip.c-screw { border-color: #dfe8f266; color: #eef5fc; }
  .nlp-sym-group { display: inline-flex; align-items: center; gap: 3px; font-size: 9.5px; color: #9db6cc; margin-left: auto; }
  .nlp-sym-group button { padding: 2px 5px; font-size: 9.5px; border-radius: 4px; border: 1px solid #2b4257; background: #0e1a24; color: #c7dcf0; cursor: pointer; }
  .nlp-sym-group button.active { border-color: #63d2ff; background: #1d405c; color: #fff; font-weight: 700; }
  .nlp-reset-sym { border-color: #f2be5c88 !important; color: #ffe5a8 !important; background: #2c2414 !important; }
  .nlp-inline-edit { display: inline-flex; align-items: center; gap: 4px; font-size: 10px; color: #cbe6ff; margin-left: auto; }
  .nlp-inline-edit input { width: 48px; padding: 1px 4px; font-size: 10px; background: #0b141d; color: #fff; border: 1px solid #4fd1b5; border-radius: 4px; }
  .nlp-svg { flex: 1; width: 100%; height: 100%; user-select: none; touch-action: none; }
  .nlp-drag { cursor: ns-resize; }
  .nlp-drag-x { cursor: ew-resize; }
  .nlp-drag-all { cursor: grab; }
  .nlp-dim { fill: #8bb4d4; font-size: 10px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .nlp-mini-txt { font-size: 8.2px; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .nlp-sec-title { fill: #8fb4d2; font-size: 8.5px; font-weight: 700; letter-spacing: 0.08em; }
  .nlp-err { padding: 4px 8px; background: #361c20; color: #ffc2c7; border-top: 1px solid #964148; font-size: 10.5px; }
  .nlp-legend { display: flex; flex-wrap: wrap; gap: 10px; padding: 4px 8px; font-size: 9.5px; color: #9cb4c9; background: #121f2b; border-top: 1px solid #233446; }
  .nlp-legend span { display: inline-flex; align-items: center; gap: 4px; }
  .nlp-legend i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; }
</style>
