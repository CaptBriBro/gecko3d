<script lang="ts">
  import type { MechanicalCommand, NestPathWall } from '$lib/models/mechanical';
  import { getPortBounds, isPortEnabled, type NestPortSide, type NestSelection } from '$lib/editor/nestBounds';

  type ModularCmd = Extract<MechanicalCommand, { kind: 'modular_nest' }>;
  type DragTarget =
    | { kind: 'screw'; index: number }
    | { kind: 'port'; side: NestPortSide }
    | { kind: 'split'; index: number }
    | { kind: 'door'; index: number; startOffset: number; startY: number }
    | { kind: 'grid_x'; index: number }
    | { kind: 'grid_y'; index: number }
    | { kind: 'wall_pt'; wallIdx: number; ptKey: 'start' | 'end' | number }
    | { kind: 'wall_move'; wallIdx: number; startX: number; startY: number; orig: NestPathWall }
    | { kind: 'path_entry'; wallIdx: number; entryIdx: number };

  let {
    settings: settingsProp,
    height = 260,
    moveDoorsTogether = false,
    selection = null,
    onSelect,
    onChange
  }: {
    settings: ModularCmd;
    height?: number;
    moveDoorsTogether?: boolean;
    selection?: NestSelection | null;
    onSelect?: (sel: NestSelection | null) => void;
    onChange: (patch: Partial<ModularCmd>) => void;
  } = $props();

  let svgEl = $state<SVGSVGElement | null>(null);
  let drag = $state<DragTarget | null>(null);
  let dragPatch = $state<Partial<ModularCmd> | null>(null);
  let settings = $derived(dragPatch ? { ...settingsProp, ...dragPatch } : settingsProp);
  const emitDrag = (patch: Partial<ModularCmd>) => {
    dragPatch = dragPatch ? { ...dragPatch, ...patch } : patch;
  };
  let localSelectedWall = $state<number | null>(null);

  function setSelection(sel: NestSelection | null) {
    if (sel?.kind === 'wall') localSelectedWall = sel.index;
    else if (sel?.kind === 'entry') localSelectedWall = sel.wallIdx;
    else localSelectedWall = null;
    onSelect?.(sel);
  }

  let validSelectedWall = $derived.by<number | null>(() => {
    const idx =
      selection?.kind === 'wall'
        ? selection.index
        : selection?.kind === 'entry'
          ? selection.wallIdx
          : localSelectedWall;
    return idx !== null && settings.path_walls && idx < settings.path_walls.length ? idx : null;
  });

  let validSelectedEntry = $derived.by<{ wallIdx: number; entryIdx: number } | null>(() => {
    if (selection?.kind !== 'entry' || !settings.path_walls) return null;
    const w = settings.path_walls[selection.wallIdx];
    if (!w || selection.entryIdx >= w.entrances.length) return null;
    return { wallIdx: selection.wallIdx, entryIdx: selection.entryIdx };
  });

  function deleteSelectedWall() {
    if (validSelectedWall === null || !settings.path_walls) return;
    const next = settings.path_walls.filter((_, i) => i !== validSelectedWall);
    setSelection(null);
    onChange({ path_walls: next });
  }

  function deleteSelectedEntry() {
    if (!validSelectedEntry || !settings.path_walls) return;
    const { wallIdx, entryIdx } = validSelectedEntry;
    const next = settings.path_walls.map((w, i) =>
      i === wallIdx ? { ...w, entrances: w.entrances.filter((_, j) => j !== entryIdx) } : w
    );
    setSelection({ kind: 'wall', index: wallIdx });
    onChange({ path_walls: next });
  }

  function addDoorOnSelectedWall() {
    if (validSelectedWall === null || !settings.path_walls) return;
    const w = settings.path_walls[validSelectedWall];
    if (!w || w.entrances.length >= 8) return;
    let len = 1;
    if (w.kind === 'line') len = Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
    else if (w.kind === 'spline') {
      const p = w.points;
      len = Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]) + Math.hypot(p[2][0] - p[1][0], p[2][1] - p[1][1]) + Math.hypot(p[3][0] - p[2][0], p[3][1] - p[2][1]);
    } else len = Math.abs((w.sweep * Math.PI) / 180) * w.radius;
    const pos = Number((len / 2).toFixed(1));
    const maxH = Math.max(2, settings.height - settings.floor - settings.rim_thickness - 1);
    const dw = Math.max(3, Math.min(settings.passage_width, len - 4));
    const dh = Math.min(settings.passage_height, maxH);
    const nextEntryIdx = w.entrances.length;
    const next = settings.path_walls.map((pw, i) =>
      i === validSelectedWall ? { ...pw, entrances: [...pw.entrances, { position: pos, width: Number(dw.toFixed(1)), height: Number(dh.toFixed(1)) }] } : pw
    );
    onChange({ path_walls: next });
    setSelection({ kind: 'entry', wallIdx: validSelectedWall, entryIdx: nextEntryIdx });
  }

  function onSvgKeyDown(e: KeyboardEvent) {
    if (e.key === 'Delete' || e.key === 'Backspace') {
      if (validSelectedEntry) {
        e.preventDefault();
        deleteSelectedEntry();
      } else if (validSelectedWall !== null) {
        e.preventDefault();
        deleteSelectedWall();
      }
    } else if (e.key === 'Escape' && (validSelectedWall !== null || validSelectedEntry !== null)) {
      setSelection(null);
    }
  }

  const VIEW_W = 420;
  const VIEW_H = 270;
  const PAD = 38;

  let w = $derived(Math.max(20, settings.width));
  let l = $derived(Math.max(20, settings.length));
  let t = $derived(settings.wall);
  let rOut = $derived(Math.min(settings.corner_radius ?? 0, Math.min(w, l) / 2));
  let scale = $derived(Math.min((VIEW_W - PAD * 2) / w, (VIEW_H - PAD * 2) / l));
  const sx = (x: number) => VIEW_W / 2 + x * scale;
  const sy = (y: number) => VIEW_H / 2 - y * scale;
  const fmt = (n: number) => Number(n.toFixed(1)).toString();

  function clientToWorld(clientX: number, clientY: number): [number, number] | null {
    if (!svgEl) return null;
    const rect = svgEl.getBoundingClientRect();
    const vx = ((clientX - rect.left) / Math.max(1, rect.width)) * VIEW_W;
    const vy = ((clientY - rect.top) / Math.max(1, rect.height)) * VIEW_H;
    return [(vx - VIEW_W / 2) / scale, (VIEW_H / 2 - vy) / scale];
  }

  function pointOnWall(pw: NestPathWall, dist: number): [number, number] {
    if (pw.kind === 'line') {
      const dx = pw.end[0] - pw.start[0];
      const dy = pw.end[1] - pw.start[1];
      const len = Math.max(1e-4, Math.hypot(dx, dy));
      const f = Math.max(0, Math.min(1, dist / len));
      return [pw.start[0] + dx * f, pw.start[1] + dy * f];
    }
    if (pw.kind === 'spline') {
      const pts = pw.points;
      const samples = 24;
      let total = 0;
      const poly: [number, number, number][] = [[pts[0][0], pts[0][1], 0]];
      for (let i = 1; i <= samples; i++) {
        const u = i / samples;
        const m = 1 - u;
        const px = m ** 3 * pts[0][0] + 3 * m ** 2 * u * pts[1][0] + 3 * m * u ** 2 * pts[2][0] + u ** 3 * pts[3][0];
        const py = m ** 3 * pts[0][1] + 3 * m ** 2 * u * pts[1][1] + 3 * m * u ** 2 * pts[2][1] + u ** 3 * pts[3][1];
        const prev = poly[poly.length - 1];
        total += Math.hypot(px - prev[0], py - prev[1]);
        poly.push([px, py, total]);
      }
      const target = Math.max(0, Math.min(total, dist));
      const idx = poly.findIndex((p) => p[2] >= target);
      if (idx <= 0) return [poly[0][0], poly[0][1]];
      const a = poly[idx - 1];
      const b = poly[idx];
      const f = (target - a[2]) / Math.max(1e-5, b[2] - a[2]);
      return [a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f];
    }
    const r = pw.radius;
    const sign = pw.sweep >= 0 ? 1 : -1;
    const ang = ((pw.start_angle + sign * (dist / Math.max(0.5, r)) * (180 / Math.PI)) * Math.PI) / 180;
    return [pw.center[0] + r * Math.cos(ang), pw.center[1] + r * Math.sin(ang)];
  }

  function nearestDistOnWall(pw: NestPathWall, tx: number, ty: number): number {
    const samples = 32;
    let bestD = 0;
    let bestDistSq = Infinity;
    let maxLen = 1;
    if (pw.kind === 'line') maxLen = Math.hypot(pw.end[0] - pw.start[0], pw.end[1] - pw.start[1]);
    else if (pw.kind === 'spline') {
      const p = pw.points;
      maxLen = Math.hypot(p[1][0] - p[0][0], p[1][1] - p[0][1]) + Math.hypot(p[2][0] - p[1][0], p[2][1] - p[1][1]) + Math.hypot(p[3][0] - p[2][0], p[3][1] - p[2][1]);
    } else maxLen = Math.abs((pw.sweep * Math.PI) / 180) * pw.radius;
    for (let i = 0; i <= samples; i++) {
      const d = (maxLen * i) / samples;
      const [px, py] = pointOnWall(pw, d);
      const ds = (px - tx) ** 2 + (py - ty) ** 2;
      if (ds < bestDistSq) {
        bestDistSq = ds;
        bestD = d;
      }
    }
    return Number(Math.max(2, Math.min(maxLen - 2, bestD)).toFixed(1));
  }

  function splinePathD(pts: [number, number][]): string {
    return `M ${sx(pts[0][0])} ${sy(pts[0][1])} C ${sx(pts[1][0])} ${sy(pts[1][1])}, ${sx(pts[2][0])} ${sy(pts[2][1])}, ${sx(pts[3][0])} ${sy(pts[3][1])}`;
  }

  let autoScrews = $derived.by<[number, number][]>(() => {
    const cnt = settings.screw_count;
    if (cnt <= 0) return [];
    const edge = settings.screw_edge;
    const yOff =
      (settings.lid_mode ?? 'recess') === 'surface'
        ? l / 2 - t - settings.rim_width / 2
        : l / 2 - (settings.lid_rim ?? 1.2) - (settings.lid_fit_clearance ?? 0.25) - settings.screw_diameter / 2 - 1.2;
    const pts: [number, number][] = [];
    for (const sySign of [-1, 1] as const) {
      for (let i = 0; i < cnt; i++) {
        const x = cnt === 1 ? 0 : -w / 2 + edge + (i * (w - 2 * edge)) / (cnt - 1);
        pts.push([Number(x.toFixed(2)), Number((sySign * yOff).toFixed(2))]);
      }
    }
    return pts;
  });

  let screwPts = $derived<[number, number][]>(settings.lid_holes ?? autoScrews);

  function spread(span: number, cnt: number, edge: number, mr: number): number[] {
    if (cnt <= 1) return [0];
    const margin = Math.min(Math.max(edge, mr + 1.2), span / 2 - mr - 0.5);
    if (margin * 2 >= span - 1) return [0];
    return Array.from({ length: cnt }, (_, i) => -span / 2 + margin + (i * (span - 2 * margin)) / (cnt - 1));
  }

  let portBoundsMap = $derived({
    left: getPortBounds(settings, 'left'),
    right: getPortBounds(settings, 'right'),
    top: getPortBounds(settings, 'top'),
    bottom: getPortBounds(settings, 'bottom')
  });
  let guideThick = $derived(settings.gate_thickness + 2 * settings.clearance + 2 * settings.gate_rail);
  let guideLen = $derived(settings.opening_width + 2 * settings.gate_overlap + 2 * settings.clearance + 2 * settings.gate_rail);
  let femExtent = $derived(t + settings.overlap_depth + settings.collar + settings.clearance);

  let magnetPts = $derived.by<{ x: number; y: number; side: string; skipped: boolean; reason: string }[]>(() => {
    if (!settings.magnet_enabled) return [];
    const md = (settings.magnet_diameter ?? 5) + 2 * (settings.magnet_clearance ?? 0.15);
    const mr = md / 2;
    const out: { x: number; y: number; side: string; skipped: boolean; reason: string }[] = [];
    const sidePortMap: Record<'left' | 'right' | 'top_side' | 'bottom_side', NestPortSide> = {
      left: 'left',
      right: 'right',
      top_side: 'top',
      bottom_side: 'bottom'
    };
    if (settings.magnet_items != null) {
      for (const it of settings.magnet_items) {
        const us = it.mirror_x && Math.abs(it.u) > 1e-4 ? [it.u, -it.u] : [it.u];
        const vs = it.mirror_y && Math.abs(it.v) > 1e-4 ? [it.v, -it.v] : [it.v];
        for (const u of us) {
          for (const v of vs) {
            if (it.face === 'top') {
              const hitScrew = screwPts.some(([sxv, syv]) => Math.hypot(u - sxv, v - syv) < mr + settings.screw_diameter / 2 + 0.6);
              const outB = Math.abs(u) + mr > w / 2 - 0.5 || Math.abs(v) + mr > l / 2 - 0.5;
              out.push({ x: u, y: v, side: 'top', skipped: hitScrew || outB, reason: outB ? 'Fuori bordo' : hitScrew ? 'Saltato: troppo vicino a una vite' : '' });
            } else {
              const pSide = sidePortMap[it.face];
              const pb = portBoundsMap[pSide];
              const pz = settings.height / 2 + v;
              const hitPort =
                isPortEnabled(settings, pSide) &&
                Math.abs(u - pb.currentOffset) < mr + pb.halfWidth + 0.5 &&
                pz + mr > pb.zMin - 0.5 &&
                pz - mr < pb.zMax + 0.5;
              const spanT = it.face === 'left' || it.face === 'right' ? l : w;
              const outB = Math.abs(u) + mr > spanT / 2 - 0.5 || pz - mr < 0.6 || pz + mr > settings.height - 0.6;
              const reason = outB ? 'Fuori parete' : hitPort ? `Saltato: sovrapposto a uscita ${pb.label}` : '';
              if (it.face === 'left') out.push({ x: -w / 2 + 1.2, y: u, side: it.face, skipped: outB || hitPort, reason });
              else if (it.face === 'right') out.push({ x: w / 2 - 1.2, y: u, side: it.face, skipped: outB || hitPort, reason });
              else if (it.face === 'top_side') out.push({ x: u, y: l / 2 - 1.2, side: it.face, skipped: outB || hitPort, reason });
              else out.push({ x: u, y: -l / 2 + 1.2, side: it.face, skipped: outB || hitPort, reason });
            }
          }
        }
      }
      return out;
    }
    const faces = new Set(settings.magnet_faces ?? ['top']);
    const cnt = settings.magnet_count ?? 4;
    const edge = settings.magnet_edge ?? 18;
    const zSide = (settings.magnet_z ?? 0) > 0 ? (settings.magnet_z ?? 0) : settings.height / 2;
    if (faces.has('top')) {
      const yMag =
        (settings.lid_mode ?? 'recess') === 'surface'
          ? l / 2 - t - settings.rim_width / 2
          : l / 2 - (settings.lid_rim ?? 1.2) - (settings.lid_fit_clearance ?? 0.25) - mr - 1.0;
      const pushTop = (x: number, y: number) => {
        const hitScrew = screwPts.some(([sxv, syv]) => Math.hypot(x - sxv, y - syv) < mr + settings.screw_diameter / 2 + 0.6);
        out.push({
          x,
          y,
          side: 'top',
          skipped: hitScrew,
          reason: hitScrew ? 'Saltato: troppo vicino a una vite' : ''
        });
      };
      if (cnt === 1) {
        pushTop(0, yMag);
      } else {
        const perSide = Math.max(1, Math.ceil(cnt / 2));
        const xs = spread(w, perSide, edge, mr);
        for (const sySign of [-1, 1] as const) {
          for (const x of xs) {
            if (out.length < cnt) pushTop(x, sySign * yMag);
          }
        }
      }
    }
    for (const fname of ['left', 'right', 'top_side', 'bottom_side'] as const) {
      if (!faces.has(fname)) continue;
      const isX = fname === 'left' || fname === 'right';
      const pSide = sidePortMap[fname];
      const pb = portBoundsMap[pSide];
      const pActive = isPortEnabled(settings, pSide);
      const coords = spread(isX ? l : w, cnt, edge, mr);
      for (const p of coords) {
        const hitPort =
          pActive &&
          Math.abs(p - pb.currentOffset) < mr + pb.halfWidth + 0.5 &&
          zSide + mr > pb.zMin - 0.5 &&
          zSide - mr < pb.zMax + 0.5;
        const reason = hitPort ? `Saltato: sovrapposto all’uscita ${pb.label}` : '';
        if (fname === 'left') out.push({ x: -w / 2 + 1.2, y: p, side: fname, skipped: hitPort, reason });
        else if (fname === 'right') out.push({ x: w / 2 - 1.2, y: p, side: fname, skipped: hitPort, reason });
        else if (fname === 'top_side') out.push({ x: p, y: l / 2 - 1.2, side: fname, skipped: hitPort, reason });
        else out.push({ x: p, y: -l / 2 + 1.2, side: fname, skipped: hitPort, reason });
      }
    }
    return out;
  });

  // Straight / Maze partition positions + per-door offsets
  let splitsFrac = $derived.by<number[]>(() => {
    const mode = settings.chamber_mode ?? 'straight';
    if (mode !== 'straight' && mode !== 'maze') return [];
    const n = settings.chambers;
    if (n <= 1) return [];
    return settings.chamber_splits ?? Array.from({ length: n - 1 }, (_, i) => (i + 1) / n);
  });

  let straightWallsX = $derived(splitsFrac.map((f) => -w / 2 + t + (w - 2 * t) * f));

  let effectivePassages = $derived.by<[number, number, number][]>(() => {
    const mode = settings.chamber_mode ?? 'straight';
    if (mode !== 'straight' && mode !== 'maze') return [];
    const n = Math.max(0, settings.chambers - 1);
    if (settings.chamber_passages && settings.chamber_passages.length === n) return settings.chamber_passages;
    return Array.from({ length: n }, (_, i) => [
      mode === 'maze' ? (i % 2 === 0 ? 1 : -1) * (settings.maze_offset ?? 12) : settings.passage_offset,
      settings.passage_width,
      settings.passage_height
    ]);
  });

  // Grid split positions
  let gridXFracs = $derived.by<number[]>(() => {
    if (settings.chamber_mode !== 'grid') return [];
    const n = settings.grid_columns ?? 2;
    return settings.grid_x_splits ?? Array.from({ length: Math.max(0, n - 1) }, (_, i) => (i + 1) / n);
  });
  let gridYFracs = $derived.by<number[]>(() => {
    if (settings.chamber_mode !== 'grid') return [];
    const n = settings.grid_rows ?? 2;
    return settings.grid_y_splits ?? Array.from({ length: Math.max(0, n - 1) }, (_, i) => (i + 1) / n);
  });
  let gridColsX = $derived(gridXFracs.map((f) => -w / 2 + t + (w - 2 * t) * f));
  let gridRowsY = $derived(gridYFracs.map((f) => -l / 2 + t + (l - 2 * t) * f));

  function startDrag(target: DragTarget, e: PointerEvent) {
    e.preventDefault();
    e.stopPropagation();
    drag = target;
    (e.currentTarget as Element).setPointerCapture?.(e.pointerId);
  }

  function clampInner(v: number, halfSpan: number): number {
    return Number(Math.max(-halfSpan + t + 1, Math.min(halfSpan - t - 1, v)).toFixed(1));
  }

  function onPointerMove(e: PointerEvent) {
    if (!drag) return;
    const pt = clientToWorld(e.clientX, e.clientY);
    if (!pt) return;
    const snap = e.shiftKey ? 0.1 : 1;
    const round = (v: number) => Math.round(v / snap) * snap;
    const [wx, wy] = pt;
    const d = drag;

    if (d.kind === 'screw') {
      const limX = w / 2 - t - settings.screw_diameter / 2 - 1;
      const limY = l / 2 - t - settings.screw_diameter / 2 - 1;
      const nx = Number(Math.max(-limX, Math.min(limX, round(wx))).toFixed(1));
      const ny = Number(Math.max(-limY, Math.min(limY, round(wy))).toFixed(1));
      emitDrag({ lid_holes: screwPts.map((p, i) => (i === d.index ? ([nx, ny] as [number, number]) : p)) });
    } else if (d.kind === 'port') {
      const pb = portBoundsMap[d.side];
      const raw = pb.rotated ? wx : wy;
      const val =
        pb.minOffset > pb.maxOffset
          ? 0
          : Number(Math.max(pb.minOffset, Math.min(pb.maxOffset, round(raw))).toFixed(1));
      if (d.side === 'left') emitDrag({ left_offset: val });
      else if (d.side === 'right') emitDrag({ right_offset: val });
      else if (d.side === 'top') emitDrag({ top_offset: val });
      else emitDrag({ bottom_offset: val });
    } else if (d.kind === 'split') {
      const frac = Math.max(0.08, Math.min(0.92, (wx - (-w / 2 + t)) / Math.max(1, w - 2 * t)));
      const next = [...splitsFrac];
      const lo = d.index > 0 ? next[d.index - 1] + 0.08 : 0.08;
      const hi = d.index < next.length - 1 ? next[d.index + 1] - 0.08 : 0.92;
      next[d.index] = Number(Math.max(lo, Math.min(hi, frac)).toFixed(3));
      emitDrag({ chamber_splits: next, chamber_widths: null });
    } else if (d.kind === 'door') {
      const maxY = l / 2 - t - effectivePassages[d.index][1] / 2 - 1.2;
      const delta = round(wy - d.startY);
      if (moveDoorsTogether) {
        const next = effectivePassages.map(([py, pw, ph]) => [
          Number(Math.max(-maxY, Math.min(maxY, py + delta)).toFixed(1)),
          pw,
          ph
        ] as [number, number, number]);
        emitDrag({ chamber_passages: next });
        drag = { ...d, startY: wy };
      } else {
        const ny = Number(Math.max(-maxY, Math.min(maxY, round(wy))).toFixed(1));
        const next = effectivePassages.map((p, i) => (i === d.index ? ([ny, p[1], p[2]] as [number, number, number]) : p));
        emitDrag({ chamber_passages: next });
      }
    } else if (d.kind === 'grid_x') {
      const frac = Math.max(0.08, Math.min(0.92, (wx - (-w / 2 + t)) / Math.max(1, w - 2 * t)));
      const next = [...gridXFracs];
      const lo = d.index > 0 ? next[d.index - 1] + 0.08 : 0.08;
      const hi = d.index < next.length - 1 ? next[d.index + 1] - 0.08 : 0.92;
      next[d.index] = Number(Math.max(lo, Math.min(hi, frac)).toFixed(3));
      emitDrag({ grid_x_splits: next });
    } else if (d.kind === 'grid_y') {
      const frac = Math.max(0.08, Math.min(0.92, (wy - (-l / 2 + t)) / Math.max(1, l - 2 * t)));
      const next = [...gridYFracs];
      const lo = d.index > 0 ? next[d.index - 1] + 0.08 : 0.08;
      const hi = d.index < next.length - 1 ? next[d.index + 1] - 0.08 : 0.92;
      next[d.index] = Number(Math.max(lo, Math.min(hi, frac)).toFixed(3));
      emitDrag({ grid_y_splits: next });
    } else if (d.kind === 'wall_pt') {
      const walls = [...(settings.path_walls ?? [])];
      const cur = walls[d.wallIdx];
      if (!cur) return;
      const nx = clampInner(round(wx), w / 2);
      const ny = clampInner(round(wy), l / 2);
      if (cur.kind === 'line' && (d.ptKey === 'start' || d.ptKey === 'end')) {
        walls[d.wallIdx] = { ...cur, [d.ptKey]: [nx, ny] };
      } else if (cur.kind === 'spline' && typeof d.ptKey === 'number') {
        const pts = cur.points.map((p, i) => (i === d.ptKey ? ([nx, ny] as [number, number]) : p)) as [[number, number], [number, number], [number, number], [number, number]];
        walls[d.wallIdx] = { ...cur, points: pts };
      }
      emitDrag({ path_walls: walls });
    } else if (d.kind === 'wall_move') {
      const walls = [...(settings.path_walls ?? [])];
      const dx = round(wx - d.startX);
      const dy = round(wy - d.startY);
      const orig = d.orig;
      if (orig.kind === 'line') {
        walls[d.wallIdx] = {
          ...orig,
          start: [clampInner(orig.start[0] + dx, w / 2), clampInner(orig.start[1] + dy, l / 2)],
          end: [clampInner(orig.end[0] + dx, w / 2), clampInner(orig.end[1] + dy, l / 2)]
        };
      } else if (orig.kind === 'spline') {
        const pts = orig.points.map(([px, py]) => [clampInner(px + dx, w / 2), clampInner(py + dy, l / 2)] as [number, number]) as [[number, number], [number, number], [number, number], [number, number]];
        walls[d.wallIdx] = { ...orig, points: pts };
      } else if (orig.kind === 'arc') {
        walls[d.wallIdx] = { ...orig, center: [clampInner(orig.center[0] + dx, w / 2), clampInner(orig.center[1] + dy, l / 2)] };
      }
      emitDrag({ path_walls: walls });
    } else if (d.kind === 'path_entry') {
      const walls = [...(settings.path_walls ?? [])];
      const cur = walls[d.wallIdx];
      if (!cur) return;
      const pos = nearestDistOnWall(cur, wx, wy);
      walls[d.wallIdx] = {
        ...cur,
        entrances: cur.entrances.map((en, i) => (i === d.entryIdx ? { ...en, position: pos } : en))
      };
      emitDrag({ path_walls: walls });
    }
  }

  function endDrag() {
    const finalPatch = dragPatch;
    drag = null;
    dragPatch = null;
    if (finalPatch) onChange(finalPatch);
  }
</script>

<div class="nest-plan-wrap" style="height:{height}px">
  {#if validSelectedEntry !== null}
    <div class="nest-plan-selbar">
      <span>Porta {validSelectedEntry.wallIdx + 1}.{validSelectedEntry.entryIdx + 1}</span>
      <button type="button" class="nest-plan-del" onclick={deleteSelectedEntry}>Rimuovi porta</button>
    </div>
  {:else if validSelectedWall !== null}
    <div class="nest-plan-selbar">
      <span>Parete P{validSelectedWall + 1}</span>
      <button type="button" class="nest-plan-add" onclick={addDoorOnSelectedWall}>+ Porta</button>
      <button type="button" class="nest-plan-del" onclick={deleteSelectedWall}>Elimina</button>
    </div>
  {/if}
  <svg
    bind:this={svgEl}
    viewBox="0 0 {VIEW_W} {VIEW_H}"
    class="nest-plan-svg"
    role="application"
    tabindex="0"
    aria-label="Pianta 2D interattiva: clicca una parete, porta, uscita o vite per modificarla. Premi Canc per eliminare."
    onkeydown={onSvgKeyDown}
    onpointerdown={() => { if (!drag) setSelection({ kind: 'box' }); }}
    onpointermove={onPointerMove}
    onpointerup={endDrag}
    onpointercancel={endDrag}
  >
    <!-- Outer body -->
    <rect x={sx(-w / 2)} y={sy(l / 2)} width={w * scale} height={l * scale} rx={rOut * scale} fill="#213547" stroke="#6ecbff" stroke-width="1.6" />
    <!-- Inner cavity -->
    <rect x={sx(-w / 2 + t)} y={sy(l / 2 - t)} width={Math.max(4, (w - 2 * t) * scale)} height={Math.max(4, (l - 2 * t) * scale)} rx={Math.max(0, rOut - t) * scale} fill="#121e28" stroke="#496a85" stroke-width="1" />

    <!-- Lid recess guide -->
    {#if (settings.lid_mode ?? 'recess') !== 'surface'}
      {@const rim = settings.lid_rim ?? 1.2}
      <rect x={sx(-w / 2 + rim)} y={sy(l / 2 - rim)} width={Math.max(4, (w - 2 * rim) * scale)} height={Math.max(4, (l - 2 * rim) * scale)} fill="none" stroke="#8fd6c6" stroke-width="0.9" stroke-dasharray="4 3" />
    {/if}

    <!-- Straight / Maze walls (draggable wall X + draggable internal doors!) -->
    {#each straightWallsX as wx, i (i)}
      {@const [py, pw] = effectivePassages[i] ?? [0, settings.passage_width, settings.passage_height]}
      <g class="drag-el-x" role="slider" tabindex="0" aria-label="Parete {i + 1}" aria-valuenow={wx} onpointerdown={(e) => startDrag({ kind: 'split', index: i }, e)}>
        <title>Trascina parete {i + 1} orizzontalmente (X)</title>
        <line x1={sx(wx)} y1={sy(l / 2 - t)} x2={sx(wx)} y2={sy(py + pw / 2)} stroke="#6898be" stroke-width={Math.max(2.5, settings.chamber_wall * scale)} />
        <line x1={sx(wx)} y1={sy(py - pw / 2)} x2={sx(wx)} y2={sy(-l / 2 + t)} stroke="#6898be" stroke-width={Math.max(2.5, settings.chamber_wall * scale)} />
        <line x1={sx(wx)} y1={sy(l / 2 - t)} x2={sx(wx)} y2={sy(-l / 2 + t)} stroke="transparent" stroke-width="12" />
      </g>
      <g class="drag-el-y" role="slider" tabindex="0" aria-label="Porta interna {i + 1}" aria-valuenow={py} onpointerdown={(e) => startDrag({ kind: 'door', index: i, startOffset: py, startY: py }, e)}>
        <title>Trascina porta interna P{i + 1} (Y={fmt(py)} mm){moveDoorsTogether ? ' · tutte insieme' : ''}</title>
        <rect x={sx(wx) - 5} y={sy(py + pw / 2)} width="10" height={Math.max(6, pw * scale)} rx="2" fill="#4fd1b5" fill-opacity="0.32" stroke="#4fd1b5" stroke-width="1.2" />
        <text x={sx(wx)} y={sy(py) + 3} text-anchor="middle" class="lbl-door">P{i + 1}</text>
      </g>
    {/each}

    <!-- Grid walls (draggable X and Y!) -->
    {#each gridColsX as gx, i (i)}
      <g class="drag-el-x" role="slider" tabindex="0" aria-label="Colonna griglia {i + 1}" aria-valuenow={gx} onpointerdown={(e) => startDrag({ kind: 'grid_x', index: i }, e)}>
        <line x1={sx(gx)} y1={sy(l / 2 - t)} x2={sx(gx)} y2={sy(-l / 2 + t)} stroke="#6898be" stroke-width={Math.max(2.5, settings.chamber_wall * scale)} stroke-dasharray="6 4" />
        <line x1={sx(gx)} y1={sy(l / 2 - t)} x2={sx(gx)} y2={sy(-l / 2 + t)} stroke="transparent" stroke-width="12" />
      </g>
    {/each}
    {#each gridRowsY as gy, i (i)}
      <g class="drag-el-y" role="slider" tabindex="0" aria-label="Riga griglia {i + 1}" aria-valuenow={gy} onpointerdown={(e) => startDrag({ kind: 'grid_y', index: i }, e)}>
        <line x1={sx(-w / 2 + t)} y1={sy(gy)} x2={sx(w / 2 - t)} y2={sy(gy)} stroke="#6898be" stroke-width={Math.max(2.5, settings.chamber_wall * scale)} stroke-dasharray="6 4" />
        <line x1={sx(-w / 2 + t)} y1={sy(gy)} x2={sx(w / 2 - t)} y2={sy(gy)} stroke="transparent" stroke-width="12" />
      </g>
    {/each}

    <!-- Inboard gate guide keepout zones (subtle so users see what walls must avoid) -->
    {#if settings.left_enabled ?? true}
      <rect x={sx(-w / 2 + femExtent)} y={sy(settings.left_offset + guideLen / 2)} width={guideThick * scale} height={guideLen * scale} fill="#f29c5c" fill-opacity="0.14" stroke="#f29c5c" stroke-opacity="0.45" stroke-width="0.8" stroke-dasharray="2 2" pointer-events="none" />
    {/if}
    {#if settings.right_enabled ?? true}
      <rect x={sx(w / 2 - t - guideThick)} y={sy(settings.right_offset + guideLen / 2)} width={guideThick * scale} height={guideLen * scale} fill="#4fd1b5" fill-opacity="0.14" stroke="#4fd1b5" stroke-opacity="0.45" stroke-width="0.8" stroke-dasharray="2 2" pointer-events="none" />
    {/if}
    {#if settings.top_enabled}
      <rect x={sx((settings.top_offset ?? 0) - guideLen / 2)} y={sy(l / 2 - t)} width={guideLen * scale} height={guideThick * scale} fill="#4fd1b5" fill-opacity="0.14" stroke="#4fd1b5" stroke-opacity="0.45" stroke-width="0.8" stroke-dasharray="2 2" pointer-events="none" />
    {/if}
    {#if settings.bottom_enabled}
      <rect x={sx((settings.bottom_offset ?? 0) - guideLen / 2)} y={sy(-l / 2 + femExtent + guideThick)} width={guideLen * scale} height={guideThick * scale} fill="#f29c5c" fill-opacity="0.14" stroke="#f29c5c" stroke-opacity="0.45" stroke-width="0.8" stroke-dasharray="2 2" pointer-events="none" />
    {/if}

    <!-- Unified free / oblique / curved path walls (ALL draggable & deletable!) -->
    {#if settings.chamber_mode === 'paths' && settings.path_walls?.length}
      {#each settings.path_walls as pw, wi (wi)}
        {@const isSel = validSelectedWall === wi}
        {#if pw.kind === 'line'}
          <line x1={sx(pw.start[0])} y1={sy(pw.start[1])} x2={sx(pw.end[0])} y2={sy(pw.end[1])} stroke={isSel ? '#ffd166' : '#6898be'} stroke-width={Math.max(3, pw.thickness * scale) + (isSel ? 2 : 0)} stroke-linecap="round" />
          <line class="drag-el" role="button" tabindex="0" aria-label="Sposta o seleziona parete {wi + 1}" x1={sx(pw.start[0])} y1={sy(pw.start[1])} x2={sx(pw.end[0])} y2={sy(pw.end[1])} stroke="transparent" stroke-width="14" onpointerdown={(e) => { setSelection({ kind: 'wall', index: wi }); const p = clientToWorld(e.clientX, e.clientY); if (p) startDrag({ kind: 'wall_move', wallIdx: wi, startX: p[0], startY: p[1], orig: structuredClone($state.snapshot(pw)) }, e); }} />
          <circle class="drag-el" role="slider" tabindex="0" aria-label="Estremo A parete {wi + 1}" aria-valuenow={pw.start[0]} cx={sx(pw.start[0])} cy={sy(pw.start[1])} r="5" fill={isSel ? '#ffd166' : '#7fc8ff'} stroke="#0d161f" stroke-width="1.2" onpointerdown={(e) => { setSelection({ kind: 'wall', index: wi }); startDrag({ kind: 'wall_pt', wallIdx: wi, ptKey: 'start' }, e); }} />
          <circle class="drag-el" role="slider" tabindex="0" aria-label="Estremo B parete {wi + 1}" aria-valuenow={pw.end[0]} cx={sx(pw.end[0])} cy={sy(pw.end[1])} r="5" fill={isSel ? '#ffd166' : '#7fc8ff'} stroke="#0d161f" stroke-width="1.2" onpointerdown={(e) => { setSelection({ kind: 'wall', index: wi }); startDrag({ kind: 'wall_pt', wallIdx: wi, ptKey: 'end' }, e); }} />
        {:else if pw.kind === 'spline'}
          <path d={splinePathD(pw.points)} fill="none" stroke={isSel ? '#ffd166' : '#6898be'} stroke-width={Math.max(3, pw.thickness * scale) + (isSel ? 2 : 0)} stroke-linecap="round" />
          <path class="drag-el" role="button" tabindex="0" aria-label="Sposta o seleziona parete curva {wi + 1}" d={splinePathD(pw.points)} fill="none" stroke="transparent" stroke-width="14" onpointerdown={(e) => { setSelection({ kind: 'wall', index: wi }); const p = clientToWorld(e.clientX, e.clientY); if (p) startDrag({ kind: 'wall_move', wallIdx: wi, startX: p[0], startY: p[1], orig: structuredClone($state.snapshot(pw)) }, e); }} />
          {#each pw.points as cp, pi (pi)}
            <circle class="drag-el" role="slider" tabindex="0" aria-label="Punto curva {pi + 1}" aria-valuenow={cp[0]} cx={sx(cp[0])} cy={sy(cp[1])} r={pi === 0 || pi === 3 ? 5 : 4} fill={isSel ? '#ffd166' : pi === 0 || pi === 3 ? '#7fc8ff' : '#a7b8c9'} stroke="#0d161f" stroke-width="1.2" onpointerdown={(e) => { setSelection({ kind: 'wall', index: wi }); startDrag({ kind: 'wall_pt', wallIdx: wi, ptKey: pi }, e); }} />
          {/each}
        {/if}
        {#each pw.entrances as en, ei (ei)}
          {@const [ex, ey] = pointOnWall(pw, en.position)}
          {@const isEntrySel = validSelectedEntry?.wallIdx === wi && validSelectedEntry?.entryIdx === ei}
          <circle class="drag-el" role="slider" tabindex="0" aria-label="Porta {wi + 1}.{ei + 1}" aria-valuenow={en.position} cx={sx(ex)} cy={sy(ey)} r={Math.max(4.5, (en.width / 2) * scale * 0.65) + (isEntrySel ? 1.5 : 0)} fill={isEntrySel ? '#ffd166' : '#4fd1b5'} fill-opacity={isEntrySel ? 0.92 : 0.72} stroke={isEntrySel ? '#fff9e6' : '#e9fff9'} stroke-width={isEntrySel ? 1.8 : 1.2} onpointerdown={(e) => { setSelection({ kind: 'entry', wallIdx: wi, entryIdx: ei }); startDrag({ kind: 'path_entry', wallIdx: wi, entryIdx: ei }, e); }}>
            <title>Porta {wi + 1}.{ei + 1} · {fmt(en.width)}×{fmt(en.height)} mm (trascina lungo P{wi + 1})</title>
          </circle>
        {/each}
      {/each}
    {/if}

    <!-- Safe port travel range indicator while dragging -->
    {#if drag?.kind === 'port'}
      {@const pb = portBoundsMap[drag.side]}
      {#if pb.rotated}
        {@const wyLine = drag.side === 'top' ? l / 2 : -l / 2}
        <line x1={sx(pb.minOffset)} y1={sy(wyLine)} x2={sx(pb.maxOffset)} y2={sy(wyLine)} stroke="#4fd1b5" stroke-width="2.5" stroke-dasharray="4 3" />
      {:else}
        {@const wxLine = drag.side === 'right' ? w / 2 : -w / 2}
        <line x1={sx(wxLine)} y1={sy(pb.minOffset)} x2={sx(wxLine)} y2={sy(pb.maxOffset)} stroke="#4fd1b5" stroke-width="2.5" stroke-dasharray="4 3" />
      {/if}
    {/if}

    <!-- External ports (draggable & validated!) -->
    {#if settings.left_enabled ?? true}
      {@const pb = portBoundsMap.left}
      {@const bad = !pb.offsetValid || !pb.bottomValid}
      {@const cy = sy(settings.left_offset)}
      {@const ph = Math.max(8, settings.opening_width * scale)}
      <g class="drag-el" role="slider" tabindex="0" aria-label="Uscita sinistra" aria-valuenow={settings.left_offset} onpointerdown={(e) => { setSelection({ kind: 'port', side: 'left' }); startDrag({ kind: 'port', side: 'left' }, e); }}>
        <title>Sinistra (−X): {fmt(settings.left_offset)} mm · limite [{fmt(pb.minOffset)}, {fmt(pb.maxOffset)}] mm</title>
        <rect x={sx(-w / 2) - 8} y={cy - ph / 2} width={14} height={ph} rx="2" fill={bad ? '#ef6b73' : '#f29c5c'} stroke={bad ? '#ffe0e2' : selection?.kind === 'port' && selection.side === 'left' ? '#ffd166' : '#ffe2ca'} stroke-width={bad || (selection?.kind === 'port' && selection.side === 'left') ? 2.2 : 1} />
        <text x={sx(-w / 2) - 12} y={cy + 3} text-anchor="end" class="lbl-port" class:lbl-bad={bad}>−X</text>
      </g>
    {/if}
    {#if settings.right_enabled ?? true}
      {@const pb = portBoundsMap.right}
      {@const bad = !pb.offsetValid || !pb.bottomValid}
      {@const cy = sy(settings.right_offset)}
      {@const ph = Math.max(8, settings.opening_width * scale)}
      <g class="drag-el" role="slider" tabindex="0" aria-label="Uscita destra" aria-valuenow={settings.right_offset} onpointerdown={(e) => { setSelection({ kind: 'port', side: 'right' }); startDrag({ kind: 'port', side: 'right' }, e); }}>
        <title>Destra (+X): {fmt(settings.right_offset)} mm · limite [{fmt(pb.minOffset)}, {fmt(pb.maxOffset)}] mm</title>
        <rect x={sx(w / 2) - 6} y={cy - ph / 2} width={14} height={ph} rx="2" fill={bad ? '#ef6b73' : '#4fd1b5'} stroke={bad ? '#ffe0e2' : selection?.kind === 'port' && selection.side === 'right' ? '#ffd166' : '#d8fff5'} stroke-width={bad || (selection?.kind === 'port' && selection.side === 'right') ? 2.2 : 1} />
        <text x={sx(w / 2) + 12} y={cy + 3} text-anchor="start" class="lbl-port" class:lbl-bad={bad}>+X</text>
      </g>
    {/if}
    {#if settings.top_enabled}
      {@const pb = portBoundsMap.top}
      {@const bad = !pb.offsetValid || !pb.bottomValid}
      {@const cx = sx(settings.top_offset ?? 0)}
      {@const pw = Math.max(8, settings.opening_width * scale)}
      <g class="drag-el" role="slider" tabindex="0" aria-label="Uscita alta" aria-valuenow={settings.top_offset ?? 0} onpointerdown={(e) => { setSelection({ kind: 'port', side: 'top' }); startDrag({ kind: 'port', side: 'top' }, e); }}>
        <title>Alto (+Y): {fmt(settings.top_offset ?? 0)} mm · limite [{fmt(pb.minOffset)}, {fmt(pb.maxOffset)}] mm</title>
        <rect x={cx - pw / 2} y={sy(l / 2) - 8} width={pw} height={14} rx="2" fill={bad ? '#ef6b73' : '#4fd1b5'} stroke={bad ? '#ffe0e2' : selection?.kind === 'port' && selection.side === 'top' ? '#ffd166' : '#d8fff5'} stroke-width={bad || (selection?.kind === 'port' && selection.side === 'top') ? 2.2 : 1} />
        <text x={cx} y={sy(l / 2) - 12} text-anchor="middle" class="lbl-port" class:lbl-bad={bad}>+Y</text>
      </g>
    {/if}
    {#if settings.bottom_enabled}
      {@const pb = portBoundsMap.bottom}
      {@const bad = !pb.offsetValid || !pb.bottomValid}
      {@const cx = sx(settings.bottom_offset ?? 0)}
      {@const pw = Math.max(8, settings.opening_width * scale)}
      <g class="drag-el" role="slider" tabindex="0" aria-label="Uscita bassa" aria-valuenow={settings.bottom_offset ?? 0} onpointerdown={(e) => { setSelection({ kind: 'port', side: 'bottom' }); startDrag({ kind: 'port', side: 'bottom' }, e); }}>
        <title>Basso (−Y): {fmt(settings.bottom_offset ?? 0)} mm · limite [{fmt(pb.minOffset)}, {fmt(pb.maxOffset)}] mm</title>
        <rect x={cx - pw / 2} y={sy(-l / 2) - 6} width={pw} height={14} rx="2" fill={bad ? '#ef6b73' : '#f29c5c'} stroke={bad ? '#ffe0e2' : selection?.kind === 'port' && selection.side === 'bottom' ? '#ffd166' : '#ffe2ca'} stroke-width={bad || (selection?.kind === 'port' && selection.side === 'bottom') ? 2.2 : 1} />
        <text x={cx} y={sy(-l / 2) + 17} text-anchor="middle" class="lbl-port" class:lbl-bad={bad}>−Y</text>
      </g>
    {/if}

    <!-- Magnets -->
    {#each magnetPts as m, i (i)}
      <circle
        class="drag-el"
        role="button"
        tabindex="0"
        aria-label="Magnete {m.side}"
        cx={sx(m.x)}
        cy={sy(m.y)}
        r={Math.max(3, ((settings.magnet_diameter ?? 5) / 2) * scale)}
        fill={m.skipped ? '#ef6b73' : '#f2be5c'}
        fill-opacity={m.skipped ? 0.25 : 0.72}
        stroke={m.skipped ? '#ef6b73' : '#fff3cf'}
        stroke-width={m.skipped ? 1.4 : 1}
        stroke-dasharray={m.skipped ? '2.5 2' : undefined}
        onpointerdown={(e) => { e.stopPropagation(); setSelection({ kind: 'magnets' }); }}
      >
        <title>{m.skipped ? m.reason : `Magnete (${m.side}) Ø ${settings.magnet_diameter ?? 5} mm`}</title>
      </circle>
    {/each}

    <!-- Screws (draggable!) -->
    {#each screwPts as [px, py], i (i)}
      <circle class="drag-el" role="slider" tabindex="0" aria-label="Vite {i + 1}" aria-valuenow={px} cx={sx(px)} cy={sy(py)} r={Math.max(4, (settings.screw_diameter / 2) * scale)} fill="#dfe8f2" stroke={selection?.kind === 'screw' && selection.index === i ? '#ffd166' : '#274057'} stroke-width={selection?.kind === 'screw' && selection.index === i ? 2.2 : 1.3} onpointerdown={(e) => { setSelection({ kind: 'screw', index: i }); startDrag({ kind: 'screw', index: i }, e); }}>
        <title>Trascina vite {i + 1}: ({fmt(px)}, {fmt(py)}) mm</title>
      </circle>
    {/each}

    <!-- Outer mm quotes -->
    <text x={VIEW_W / 2} y={sy(-l / 2) + 27} text-anchor="middle" class="lbl-dim">{fmt(w)} mm</text>
    <text x={sx(-w / 2) - 24} y={VIEW_H / 2} text-anchor="middle" transform="rotate(-90 {sx(-w / 2) - 24} {VIEW_H / 2})" class="lbl-dim">{fmt(l)} mm</text>
  </svg>
  <div class="nest-plan-legend">
    <span><i style="background:#6898be"></i> Pareti (clic + Canc)</span>
    <span><i style="background:#4fd1b5"></i> Porte / uscite +X/+Y</span>
    <span><i style="background:#f29c5c"></i> Uscite −X/−Y</span>
    <span><i style="background:#dfe8f2"></i> Viti</span>
    <span><i style="background:#f2be5c"></i> Magneti</span>
    <span><i style="background:#ef6b73"></i> Fuori limite / saltato</span>
  </div>
</div>

<style>
  .nest-plan-wrap { position: relative; display: flex; flex-direction: column; background: #0d161f; border: 1px solid #2b4054; border-radius: 6px; overflow: hidden; }
  .nest-plan-selbar { position: absolute; top: 6px; right: 6px; z-index: 2; display: inline-flex; align-items: center; gap: 6px; padding: 3px 6px 3px 8px; background: rgba(16, 24, 34, 0.92); border: 1px solid #ffd16688; border-radius: 5px; font-size: 10.5px; color: #ffe4a3; }
  .nest-plan-add { padding: 2px 7px; font-size: 10px; border-radius: 4px; border: 1px solid #3d8578; background: #193b35; color: #b7ffec; cursor: pointer; }
  .nest-plan-add:hover { background: #215048; }
  .nest-plan-del { padding: 2px 7px; font-size: 10px; border-radius: 4px; border: 1px solid #b84a52; background: #4a2026; color: #ffc2c7; cursor: pointer; }
  .nest-plan-del:hover { background: #662932; }
  .nest-plan-svg { flex: 1; width: 100%; height: 100%; user-select: none; touch-action: none; outline: none; }
  .drag-el { cursor: grab; }
  .drag-el:active { cursor: grabbing; }
  .drag-el-x { cursor: ew-resize; }
  .drag-el-y { cursor: ns-resize; }
  .lbl-port { fill: #cfe4f5; font-size: 9px; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .lbl-port.lbl-bad { fill: #ff9ea5; }
  .lbl-door { fill: #d8fff5; font-size: 7.5px; font-weight: 700; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; pointer-events: none; }
  .lbl-dim { fill: #8bb4d4; font-size: 10px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }
  .nest-plan-legend { display: flex; flex-wrap: wrap; gap: 10px; padding: 4px 8px; font-size: 9.5px; color: #9cb4c9; background: #121f2b; border-top: 1px solid #233446; }
  .nest-plan-legend span { display: inline-flex; align-items: center; gap: 4px; }
  .nest-plan-legend i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; }
</style>
