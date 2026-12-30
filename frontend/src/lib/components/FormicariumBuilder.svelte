<script lang="ts">
  import { onDestroy } from 'svelte';
  import { api } from '$lib/services/api';
  import type { MechanicalCommand, NestPathWall } from '$lib/models/mechanical';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import type { InterferenceReport } from '$lib/models/interference';
  import {
    buildPartLabels,
    formatMechanicalError,
    getLayoutOptions,
    getLivePreviewDelay,
    summarizeInterference,
    type LayoutMode
  } from '$lib/editor/irisHelpers';
  import { clampAllPortsToBounds, getInvalidPorts, type NestPortSide, type NestSelection } from '$lib/editor/nestBounds';
  import { generateTrueMaze, getGateGuideBoxes, trimWallForGateGuides } from '$lib/editor/nestMaze';
  import DimensionInput from './DimensionInput.svelte';
  import NestWallInspector from './NestWallInspector.svelte';
  import NestMagnetEditor from './NestMagnetEditor.svelte';
  import NestLidPlan2D from './NestLidPlan2D.svelte';
  import NestPlan2D from './NestPlan2D.svelte';
  import PreviewInspector from './PreviewInspector.svelte';

  type PresetKind = 'modular_nest' | 'tower_nest' | 'modular_outworld';
  type ModularCmd = Extract<MechanicalCommand, { kind: 'modular_nest' }>;
  type TowerCmd = Extract<MechanicalCommand, { kind: 'tower_nest' }>;
  type ArenaCmd = Extract<MechanicalCommand, { kind: 'modular_outworld' }>;
  type MagnetFace = 'top' | 'left' | 'right' | 'top_side' | 'bottom_side';

  let {
    project,
    initialPreset = 'modular_nest',
    initialRecipe = null,
    editingGroupId = null,
    onAddToScene
  }: {
    project: Project;
    initialPreset?: PresetKind;
    initialRecipe?: MechanicalCommand | null;
    editingGroupId?: string | null;
    onAddToScene: (parts: CadObject[], replaceGroupId?: string | null) => void;
    onOpenAdvanced?: () => void;
  } = $props();

  const baseModular = (): ModularCmd => ({
    kind: 'modular_nest',
    width: 110, length: 68, height: 26, wall: 3, floor: 2, lid: 2.5,
    corner_radius: 0,
    opening_width: 12, opening_height: 8,
    left_offset: 0, right_offset: 0, left_bottom: 8, right_bottom: 8,
    top_offset: 0, bottom_offset: 0, top_bottom: 8, bottom_bottom: 8,
    left_enabled: true, right_enabled: true, top_enabled: false, bottom_enabled: false,
    overlap_depth: 7, collar: 2.4, clearance: 0.25,
    gate_thickness: 1.8, gate_overlap: 1.5, gate_rail: 1.5, gate_grip: 5,
    lock_diameter: 2.4, lock_pilot: 1.8, lock_depth: 1.5,
    chambers: 3, chamber_mode: 'paths', maze_offset: 12,
    grid_columns: 3, grid_rows: 2,
    chamber_wall: 2, passage_width: 8, passage_height: 6, passage_offset: 0,
    path_walls: [
      { kind: 'line', start: [-17.3, -30.5], end: [-17.3, 30.5], thickness: 2, entrances: [{ position: 30.5, width: 8, height: 6 }] },
      { kind: 'line', start: [17.3, -30.5], end: [17.3, 30.5], thickness: 2, entrances: [{ position: 30.5, width: 8, height: 6 }] }
    ],
    rim_width: 7, rim_thickness: 4,
    lid_mode: 'recess',
    frame_width: 16,
    screw_style: 'rail', screw_boss_diameter: 8, screw_pilot_depth: 6,
    screw_count: 2, screw_diameter: 3.2, pilot_diameter: 2.2, screw_edge: 12,
    lid_holes: null,
    magnet_enabled: false, magnet_faces: ['top'], magnet_count: 4,
    magnet_diameter: 5, magnet_depth: 1.6, magnet_clearance: 0.15, magnet_edge: 20, magnet_z: 0,
    left_open: false, right_open: false, lock_screw: true,
    layout: 'assembly'
  });

  const baseTower = (): TowerCmd => ({
    kind: 'tower_nest',
    diameter: 80, tube_height: 120, tube_wall: 2, base_height: 10, base_margin: 6,
    seat_depth: 3, lid_thickness: 4, clearance: 0.25, top_chamber_height: 8,
    levels: 7, shelf_thickness: 3, shaft_diameter: 14, passage_diameter: 12,
    passage_offset: 24, top_port: true, top_port_diameter: 12, top_port_wall: 2,
    top_port_height: 10, top_port_x: 0, layout: 'assembly'
  });

  const baseArena = (): ArenaCmd => ({
    kind: 'modular_outworld',
    vent_count: 4, vent_width: 1.5, vent_length: 15, vent_pitch: 3, vent_x: 0, vent_y: 0,
    width: 120, length: 100, height: 80, base_height: 24, floor: 3, rim: 10,
    corner_radius: 4, panel_thickness: 3, clearance: 0.25, seat_depth: 3,
    roof_thickness: 9, hatch_thickness: 2.5, hatch_overlap: 2, hatch_grip: 5,
    screw_diameter: 3.2, pilot_diameter: 2.2, pilot_depth: 5,
    side_ports: [], side_rails: [], vertical_ports: [], layout: 'assembly'
  });

  const MAGNET_FACE_OPTIONS: { id: MagnetFace; label: string }[] = [
    { id: 'top', label: 'Sopra (corpo+cop.)' },
    { id: 'left', label: 'Sinistra (−X)' },
    { id: 'right', label: 'Destra (+X)' },
    { id: 'top_side', label: 'Fronte (+Y)' },
    { id: 'bottom_side', label: 'Retro (−Y)' }
  ];

  let activePreset = $state<PresetKind>('modular_nest');
  let activeTab = $state<'box' | 'walls' | 'ports' | 'lid' | 'magnets'>('walls');
  let planSelection = $state<NestSelection | null>(null);
  let selectedPort = $state<NestPortSide>('right');
  let selectedMagnetIdx = $state(0);
  let magnetViewFace = $state<MagnetFace>('top');
  let viewMode = $state<'both' | '2d' | '3d'>('both');

  function handlePlanSelect(sel: NestSelection | null) {
    planSelection = sel;
    if (!sel) return;
    if (sel.kind === 'box') activeTab = 'box';
    else if (sel.kind === 'wall' || sel.kind === 'entry') activeTab = 'walls';
    else if (sel.kind === 'port') {
      activeTab = 'ports';
      selectedPort = sel.side;
    } else if (sel.kind === 'screw' || sel.kind === 'lid') activeTab = 'lid';
    else if (sel.kind === 'magnets') activeTab = 'magnets';
  }

  let mazeSeed = (Date.now() ^ Math.floor(Math.random() * 0x7fffffff)) >>> 0;
  function handleQuickPreset(preset: 'chambers3' | 'grid' | 'maze' | 'clear', cols = 3, rows = 2) {
    planSelection = null;
    if (preset === 'chambers3') generateQuickChambers(Math.max(2, Math.min(7, cols)));
    else if (preset === 'grid') generateQuickGrid(Math.max(2, Math.min(7, cols)), Math.max(1, Math.min(5, rows)));
    else if (preset === 'maze') generateWindingMaze(Math.max(2, Math.min(7, cols)), Math.max(2, Math.min(5, rows)));
    else patchModular({ ...clearIncompatibleForPaths(), path_walls: [] });
  }
  let fullscreen = $state(false);
  let moveDoorsTogether = $state(false);
  let modular = $state<ModularCmd>(baseModular());
  let tower = $state<TowerCmd>(baseTower());
  let arena = $state<ArenaCmd>(baseArena());
  let lastInit: PresetKind | '' = '';
  let lastEditGroupId: string | null = null;

  let busy = $state(false);
  let checkingCollisions = $state(false);
  let livePreview = $state(true);
  let stale = $state(false);
  let error = $state('');
  let warnings = $state<string[]>([]);
  let generated = $state<CadObject[]>([]);
  let previewMeshes = $state.raw<Mesh[]>([]);
  let interference = $state<InterferenceReport | null>(null);
  let showAllIssues = $state(false);

  let previewTicket = 0;
  let liveTimer: ReturnType<typeof setTimeout> | undefined;

  onDestroy(() => {
    previewTicket++;
    if (liveTimer !== undefined) clearTimeout(liveTimer);
  });

  function cancelLiveTimer() {
    if (liveTimer !== undefined) {
      clearTimeout(liveTimer);
      liveTimer = undefined;
    }
  }

  function currentCommand(): ModularCmd | TowerCmd | ArenaCmd {
    return activePreset === 'modular_nest' ? modular : activePreset === 'tower_nest' ? tower : arena;
  }

  let layoutOptions = $derived(getLayoutOptions(activePreset));
  let currentLayout = $derived(currentCommand().layout);
  let partLabels = $derived(buildPartLabels(generated));
  let panelOpacities = $derived.by(() => {
    const map: Record<string, number> = {};
    for (const o of generated) {
      if (o.name.toLowerCase().includes('pannello intermedio')) {
        map[o.id] = 0.35;
      }
    }
    return map;
  });
  let summary = $derived(summarizeInterference(interference, partLabels));
  let visiblePairs = $derived(showAllIssues ? summary.pairs : summary.pairs.slice(0, 4));
  let invalidPorts = $derived(activePreset === 'modular_nest' ? getInvalidPorts(modular) : []);
  let magnetNotices = $derived(
    warnings.filter((w) => /magnete|saltat/i.test(w))
  );
  let otherWarnings = $derived(
    warnings.filter((w) => !/magnete|saltat/i.test(w))
  );

  function fixPortBounds() {
    const patch = clampAllPortsToBounds(modular);
    if (Object.keys(patch).length) {
      modular = { ...modular, ...patch };
    }
    schedulePreview(true);
  }

  let statusPill = $derived.by(() => {
    if (busy) return { cls: 'busy', text: 'Calcolo…' };
    if (error) return { cls: 'err', text: 'Errore' };
    if (stale) return { cls: 'warn', text: 'Da aggiornare' };
    if (!generated.length) return { cls: 'idle', text: 'Pronto' };
    if (summary.state === 'warn') return { cls: 'err', text: summary.label };
    if (summary.state === 'incomplete') return { cls: 'warn', text: summary.label };
    if (summary.state === 'ok') return { cls: 'ok', text: summary.label };
    return { cls: 'idle', text: `${generated.length} pezzi` };
  });

  function schedulePreview(immediate = false) {
    cancelLiveTimer();
    stale = generated.length > 0;
    error = '';
    if (!livePreview) return;
    const delay = immediate ? 0 : getLivePreviewDelay(activePreset);
    liveTimer = setTimeout(() => {
      liveTimer = undefined;
      void calculate(false, true);
    }, delay);
  }

  function selectPreset(preset: PresetKind) {
    cancelLiveTimer();
    error = '';
    warnings = [];
    activePreset = preset;
    schedulePreview(true);
  }

  function setLayout(mode: LayoutMode) {
    if (mode !== 'assembly' && mode !== 'exploded' && mode !== 'print') return;
    if (activePreset === 'modular_nest') modular = { ...modular, layout: mode };
    else if (activePreset === 'tower_nest') tower = { ...tower, layout: mode };
    else arena = { ...arena, layout: mode };
    schedulePreview(true);
  }

  $effect(() => {
    if (editingGroupId && editingGroupId !== lastEditGroupId && initialRecipe) {
      lastEditGroupId = editingGroupId;
      if (initialRecipe.kind === 'modular_nest') {
        activePreset = 'modular_nest';
        modular = { ...baseModular(), ...structuredClone($state.snapshot(initialRecipe)) };
        lastInit = 'modular_nest';
        schedulePreview(true);
      } else if (initialRecipe.kind === 'tower_nest') {
        activePreset = 'tower_nest';
        tower = { ...baseTower(), ...structuredClone($state.snapshot(initialRecipe)) };
        lastInit = 'tower_nest';
        schedulePreview(true);
      } else if (initialRecipe.kind === 'modular_outworld') {
        activePreset = 'modular_outworld';
        arena = { ...baseArena(), ...structuredClone($state.snapshot(initialRecipe)) };
        lastInit = 'modular_outworld';
        schedulePreview(true);
      }
      return;
    }
    if (!editingGroupId && lastEditGroupId) {
      lastEditGroupId = null;
    }
    if (initialPreset !== lastInit) {
      lastInit = initialPreset;
      activePreset = initialPreset;
      schedulePreview(true);
    }
  });

  async function calculate(addImmediately = false, keepLastOnError = false) {
    cancelLiveTimer();
    const ticket = ++previewTicket;
    busy = true;
    error = '';
    if (!keepLastOnError) {
      generated = [];
      previewMeshes = [];
      interference = null;
      warnings = [];
      stale = false;
    }
    const cmd = $state.snapshot(currentCommand());
    try {
      const r = await api.mechanical(project, cmd);
      if (ticket !== previewTicket) return;
      const objs = r.objects;
      warnings = r.warnings ?? [];
      if (addImmediately) {
        fullscreen = false;
        onAddToScene(objs, editingGroupId);
        return;
      }
      const m = await api.mesh(objs, false);
      if (ticket !== previewTicket) return;
      if (m.errors.length) throw Error(m.errors.join('; '));
      generated = objs;
      previewMeshes = m.meshes.filter((x) =>
        [...r.printable_ids, ...(r.reference_ids ?? [])].includes(x.id)
      );
      interference = null;
      stale = false;
      error = '';
    } catch (e) {
      if (ticket !== previewTicket) return;
      error = formatMechanicalError(e);
      stale = generated.length > 0;
    } finally {
      if (ticket === previewTicket) busy = false;
    }
  }

  async function checkCollisions() {
    if (!generated.length || stale || busy) return;
    const ticket = previewTicket;
    checkingCollisions = true;
    try {
      const m = await api.mesh(generated, true);
      if (ticket !== previewTicket) return;
      interference = m.interference ?? null;
    } catch (e) {
      if (ticket !== previewTicket) return;
      error = formatMechanicalError(e);
    } finally {
      if (ticket === previewTicket) checkingCollisions = false;
    }
  }

  function ensureGridGateClearance(next: ModularCmd): ModularCmd {
    const rows = next.grid_rows ?? 2;
    if (next.chamber_mode !== 'grid' || rows % 2 !== 0) return next;
    const minLen = Math.max(84, next.length);
    const usable = minLen - 2 * next.wall - 2 * next.rim_width;
    const offset = Math.round(Math.max(0, usable / 4));
    const needOffset = next.left_offset === 0 && next.right_offset === 0;
    const bumpedLen = next.length < 74;
    if (!needOffset && !bumpedLen) return next;
    return {
      ...next,
      length: bumpedLen ? minLen : next.length,
      left_offset: needOffset || bumpedLen ? -offset : next.left_offset,
      right_offset: needOffset || bumpedLen ? offset : next.right_offset
    };
  }

  function currentPassages(): [number, number, number][] {
    const mode = modular.chamber_mode ?? 'straight';
    const n = Math.max(0, modular.chambers - 1);
    if (modular.chamber_passages && modular.chamber_passages.length === n) return modular.chamber_passages;
    return Array.from({ length: n }, (_, i) => [
      mode === 'maze' ? (i % 2 === 0 ? 1 : -1) * (modular.maze_offset ?? 12) : modular.passage_offset,
      modular.passage_width,
      modular.passage_height
    ]);
  }

  function updateSinglePassage(idx: number, field: 0 | 1 | 2, val: number) {
    const cur = currentPassages();
    if (!cur.length) return;
    if (field === 0 && moveDoorsTogether) {
      const delta = val - cur[idx][0];
      const maxY = modular.length / 2 - modular.wall - modular.passage_width / 2 - 1.2;
      const next = cur.map(([py, pw, ph]) => [Number(Math.max(-maxY, Math.min(maxY, py + delta)).toFixed(1)), pw, ph] as [number, number, number]);
      patchModular({ chamber_passages: next });
      return;
    }
    const next = cur.map((p, i) => {
      if (i !== idx) return p;
      const copy: [number, number, number] = [...p];
      copy[field] = val;
      return copy;
    });
    patchModular({ chamber_passages: next });
  }

  function convertCurrentToPathWalls(): NestPathWall[] {
    if (modular.chamber_mode === 'paths' && modular.path_walls?.length) {
      return [...modular.path_walls];
    }
    const w = modular.width;
    const l = modular.length;
    const t = modular.wall;
    const wallT = modular.chamber_wall;
    const halfH = l / 2 - t - 0.5;
    const out: NestPathWall[] = [];
    const n = Math.max(1, modular.chambers);
    const splits = modular.chamber_splits ?? Array.from({ length: Math.max(0, n - 1) }, (_, i) => (i + 1) / n);
    const pass = currentPassages();
    for (let i = 0; i < splits.length; i++) {
      const x = Number((-w / 2 + t + (w - 2 * t) * splits[i]).toFixed(1));
      const [py, pw, ph] = pass[i] ?? [0, modular.passage_width, modular.passage_height];
      out.push({
        kind: 'line',
        start: [x, -halfH],
        end: [x, halfH],
        thickness: wallT,
        entrances: [{ position: Number((py + halfH).toFixed(1)), width: pw, height: ph }]
      });
    }
    return out;
  }

  function clearIncompatibleForPaths(): Partial<ModularCmd> {
    return {
      chamber_mode: 'paths',
      chamber_splits: null,
      chamber_widths: null,
      chamber_passages: null,
      grid_x_splits: null,
      grid_y_splits: null,
      grid_edges: null,
      free_walls: null
    };
  }

  function addPathWall(kind: 'vertical' | 'horizontal' | 'diagonal' | 'spline') {
    const walls = convertCurrentToPathWalls();
    if (walls.length >= 24) return;
    const t = modular.chamber_wall;
    const hw = modular.width / 2 - modular.wall - 4;
    const hh = modular.length / 2 - modular.wall - 4;
    const ph = Math.min(modular.passage_height, Math.max(3, modular.height - modular.floor - modular.rim_thickness - 2));
    if (kind === 'vertical') {
      walls.push({ kind: 'line', start: [0, -hh], end: [0, hh], thickness: t, entrances: [{ position: Number(hh.toFixed(1)), width: modular.passage_width, height: ph }] });
    } else if (kind === 'horizontal') {
      walls.push({ kind: 'line', start: [-hw * 0.7, 0], end: [hw * 0.7, 0], thickness: t, entrances: [{ position: Number((hw * 0.7).toFixed(1)), width: modular.passage_width, height: ph }] });
    } else if (kind === 'diagonal') {
      const len = Math.hypot(hw * 0.8, hh * 1.4);
      walls.push({ kind: 'line', start: [-hw * 0.4, -hh * 0.7], end: [hw * 0.4, hh * 0.7], thickness: t, entrances: [{ position: Number((len / 2).toFixed(1)), width: modular.passage_width, height: ph }] });
    } else {
      walls.push({ kind: 'spline', points: [[-hw * 0.6, -hh * 0.3], [-hw * 0.2, hh * 0.6], [hw * 0.2, -hh * 0.6], [hw * 0.6, hh * 0.3]], thickness: t, entrances: [{ position: 24, width: modular.passage_width, height: ph }] });
    }
    const newIdx = walls.length - 1;
    patchModular({ ...clearIncompatibleForPaths(), path_walls: walls });
    planSelection = { kind: 'wall', index: newIdx };
    activeTab = 'walls';
  }

  function generateQuickChambers(count = 3) {
    const hw = modular.width / 2 - modular.wall - 0.5;
    const hh = modular.length / 2 - modular.wall - 0.5;
    const t = modular.chamber_wall;
    const pw = Math.max(4, modular.passage_width);
    const ph = Math.min(modular.passage_height, Math.max(3, modular.height - modular.floor - modular.rim_thickness - 2));
    const walls: NestPathWall[] = [];
    for (let i = 1; i < count; i++) {
      const x = Number((-hw + (2 * hw * i) / count).toFixed(1));
      walls.push({ kind: 'line', start: [x, -hh], end: [x, hh], thickness: t, entrances: [{ position: Number(hh.toFixed(1)), width: pw, height: ph }] });
    }
    patchModular({ ...clearIncompatibleForPaths(), chambers: count, path_walls: walls });
  }

  function generateQuickGrid(cols = 3, rows = 2) {
    const hw = modular.width / 2 - modular.wall - 0.5;
    const hh = modular.length / 2 - modular.wall - 0.5;
    const t = modular.chamber_wall;
    const cellH = (2 * hh) / Math.max(1, rows);
    const cellW = (2 * hw) / Math.max(1, cols);
    const pw = Math.min(10, Math.max(3.5, Math.min(modular.passage_width, cellH - t - 2.5, cellW - t - 2.5)));
    const ph = Math.min(modular.passage_height, Math.max(3, modular.height - modular.floor - modular.rim_thickness - 2));
    const guides = getGateGuideBoxes(modular, 0.8);
    const walls: NestPathWall[] = [];
    const colXs: number[] = [];
    // Vertical dividers: place door strictly at the center of an alternating row (never on a horizontal wall!).
    for (let i = 1; i < cols; i++) {
      const x = Number((-hw + cellW * i).toFixed(1));
      colXs.push(x);
      const targetRow = i % 2 === 1 ? 0 : Math.max(0, rows - 1);
      const doorPos = Number((cellH * (targetRow + 0.5)).toFixed(1));
      const vWall = trimWallForGateGuides(
        {
          kind: 'line',
          start: [x, -hh],
          end: [x, hh],
          thickness: t,
          entrances: cellH >= pw + 2.4 ? [{ position: doorPos, width: Number(pw.toFixed(1)), height: ph }] : []
        },
        guides
      );
      if (vWall) walls.push(vWall);
    }
    // Horizontal dividers: automatically trimmed around every active gate guide (-X/+X/+Y/-Y)!
    for (let j = 1; j < rows; j++) {
      const y = Number((-hh + cellH * j).toFixed(1));
      const xs = [-hw, ...colXs, hw];
      for (let i = 0; i < xs.length - 1; i++) {
        const a = Number((xs[i] + (i === 0 ? 0 : t / 2 + 0.5)).toFixed(1));
        const b = Number((xs[i + 1] - (i === xs.length - 2 ? 0 : t / 2 + 0.5)).toFixed(1));
        if (b - a < 3.4) continue;
        const hWall = trimWallForGateGuides(
          {
            kind: 'line',
            start: [a, y],
            end: [b, y],
            thickness: t,
            entrances: b - a >= pw + 2.4 ? [{ position: Number(((b - a) / 2).toFixed(1)), width: Number(pw.toFixed(1)), height: ph }] : []
          },
          guides
        );
        if (hWall) walls.push(hWall);
      }
    }
    patchModular({
      ...clearIncompatibleForPaths(),
      grid_columns: cols,
      grid_rows: rows,
      path_walls: walls.slice(0, 24)
    });
  }

  function generateWindingMaze(cols = 4, rows = 3) {
    mazeSeed = ((mazeSeed * 1664525 + 1013904223) ^ Math.floor(Math.random() * 0xffffffff)) >>> 0;
    const guides = getGateGuideBoxes(modular, 0.8);
    const walls = generateTrueMaze({
      width: modular.width,
      length: modular.length,
      wall: modular.wall,
      height: modular.height,
      floor: modular.floor,
      rimThickness: modular.rim_thickness,
      chamberWall: modular.chamber_wall,
      passageWidth: modular.passage_width,
      passageHeight: modular.passage_height,
      cols,
      rows,
      seed: mazeSeed,
      gateGuides: guides
    });
    patchModular({ ...clearIncompatibleForPaths(), grid_columns: cols, grid_rows: rows, path_walls: walls });
  }

  function ensureCurvedPaths(next: ModularCmd): ModularCmd {
    if (next.chamber_mode === 'paths' && (!next.path_walls || !next.path_walls.length)) {
      return {
        ...next,
        width: Math.max(110, next.width),
        length: Math.max(76, next.length),
        path_walls: [
          {
            kind: 'spline',
            points: [[-35, -12], [-10, 18], [15, -18], [38, 12]],
            thickness: 2,
            entrances: [{ position: 25, width: 9, height: 6 }]
          }
        ]
      };
    }
    return next;
  }

  function patchModular(changes: Partial<ModularCmd>) {
    let next: ModularCmd = { ...modular, ...changes };
    if ('chamber_mode' in changes || 'grid_rows' in changes) {
      next = ensureCurvedPaths(ensureGridGateClearance(next));
    }
    modular = next;
    schedulePreview(false);
  }

  function updateModular<K extends keyof ModularCmd>(key: K, value: ModularCmd[K]) {
    patchModular({ [key]: value } as Partial<ModularCmd>);
  }

  function toggleMagnetFace(face: MagnetFace) {
    const cur = new Set<MagnetFace>(modular.magnet_faces ?? ['top']);
    if (cur.has(face)) cur.delete(face);
    else cur.add(face);
    updateModular('magnet_faces', [...cur]);
  }

  function enableCustomScrews() {
    const w = modular.width;
    const l = modular.length;
    const cnt = Math.max(1, modular.screw_count);
    const edge = modular.screw_edge;
    const yOff =
      (modular.lid_mode ?? 'recess') === 'surface'
        ? l / 2 - modular.wall - modular.rim_width / 2
        : l / 2 - (modular.lid_rim ?? 1.2) - (modular.lid_fit_clearance ?? 0.25) - modular.screw_diameter / 2 - 1.2;
    const pts: [number, number][] = [];
    for (const sy of [-1, 1] as const) {
      for (let i = 0; i < cnt; i++) {
        const x = cnt === 1 ? 0 : -w / 2 + edge + (i * (w - 2 * edge)) / (cnt - 1);
        pts.push([Number(x.toFixed(1)), Number((sy * yOff).toFixed(1))]);
      }
    }
    updateModular('lid_holes', pts);
  }

  function updateScrewHole(idx: number, axis: 0 | 1, val: number) {
    if (!modular.lid_holes) return;
    const next = modular.lid_holes.map((p, i) =>
      i === idx ? (axis === 0 ? ([val, p[1]] as [number, number]) : ([p[0], val] as [number, number])) : p
    );
    updateModular('lid_holes', next);
  }

  function addScrewHole() {
    const base = modular.lid_holes ?? [];
    if (base.length >= 12) return;
    updateModular('lid_holes', [...base, [0, 0]]);
  }

  function removeScrewHole(idx: number) {
    if (!modular.lid_holes) return;
    const next = modular.lid_holes.filter((_, i) => i !== idx);
    updateModular('lid_holes', next.length ? next : null);
  }

  function updateTower<K extends keyof TowerCmd>(key: K, value: TowerCmd[K]) {
    tower = { ...tower, [key]: value };
    schedulePreview(false);
  }

  function updateArena<K extends keyof ArenaCmd>(key: K, value: ArenaCmd[K]) {
    arena = { ...arena, [key]: value };
    schedulePreview(false);
  }
</script>

<div class="formicarium-builder" class:fb-fullscreen={fullscreen}>
  <div class="fb-topbar">
    <div class="preset-row" aria-label="Tipo formicaio">
      <button type="button" class="mini" class:toggled={activePreset === 'modular_nest'} onclick={() => selectPreset('modular_nest')}>Formicaio modulare</button>
      <button type="button" class="mini" class:toggled={activePreset === 'tower_nest'} onclick={() => selectPreset('tower_nest')}>Torre verticale</button>
      <button type="button" class="mini" class:toggled={activePreset === 'modular_outworld'} onclick={() => selectPreset('modular_outworld')}>Arena / Outworld</button>
    </div>
    <button
      type="button"
      class="mini fb-expand-btn"
      onclick={() => (fullscreen = !fullscreen)}
      title={fullscreen ? 'Torna al pannello laterale' : 'Espandi il configuratore su tutta la pagina'}
    >
      {fullscreen ? '↙ Riduci' : '⤢ Espandi pagina'}
    </button>
  </div>

  <div class="fb-workspace" class:split={fullscreen}>
    <div class="fb-controls">
      {#if activePreset === 'modular_nest'}
        <div class="tab-strip fb-tabs" role="tablist">
          <button type="button" role="tab" class:active={activeTab === 'box'} onclick={() => { activeTab = 'box'; planSelection = { kind: 'box' }; }}>Contenitore</button>
          <button type="button" role="tab" class:active={activeTab === 'walls'} onclick={() => (activeTab = 'walls')}>Pareti ({modular.path_walls?.length ?? 0})</button>
          <button type="button" role="tab" class:active={activeTab === 'ports'} onclick={() => { activeTab = 'ports'; planSelection = { kind: 'port', side: selectedPort }; }}>Uscite</button>
          <button type="button" role="tab" class:active={activeTab === 'lid'} onclick={() => { activeTab = 'lid'; planSelection = { kind: 'lid' }; }}>Coperchio</button>
          <button type="button" role="tab" class:active={activeTab === 'magnets'} onclick={() => { activeTab = 'magnets'; planSelection = { kind: 'magnets' }; }}>Magneti</button>
        </div>
        <p class="fb-hint">Clicca una parete, porta, uscita o vite nella pianta 2D per modificarla subito.</p>

        {#if activeTab === 'box'}
          <h3>Dimensioni esterne</h3>
          <div class="fields">
            <DimensionInput label="Larghezza (mm)" min={60} max={250} step={1} value={modular.width} onChange={(v) => updateModular('width', v)} />
            <DimensionInput label="Profondità (mm)" min={30} max={200} step={1} value={modular.length} onChange={(v) => updateModular('length', v)} />
            <DimensionInput label="Altezza (mm)" min={16} max={100} step={1} value={modular.height} onChange={(v) => updateModular('height', v)} />
            <DimensionInput label="Parete (mm)" min={2} max={8} step={0.2} value={modular.wall} onChange={(v) => updateModular('wall', v)} />
            <DimensionInput label="Fondo (mm)" min={1} max={8} step={0.2} value={modular.floor} onChange={(v) => updateModular('floor', v)} />
            <DimensionInput label="Raggio angoli (mm)" min={0} max={30} step={0.5} value={modular.corner_radius ?? 0} onChange={(v) => updateModular('corner_radius', v)} />
          </div>
          <details class="fb-adv">
            <summary>Angoli interni, bordi e impilamento</summary>
            <div class="fields">
              <DimensionInput label="Raggio interno (−1=auto)" min={-1} max={100} step={0.5} value={modular.inner_corner_radius ?? -1} onChange={(v) => updateModular('inner_corner_radius', v)} />
              <DimensionInput label="Bordo viti (mm)" min={4} max={15} step={0.2} value={modular.rim_width} onChange={(v) => updateModular('rim_width', v)} />
              <DimensionInput label="Spessore bordo viti" min={2} max={10} step={0.2} value={modular.rim_thickness} onChange={(v) => updateModular('rim_thickness', v)} />
            </div>
            <label class="check"><input type="checkbox" checked={modular.stack_posts ?? false} onchange={(e) => updateModular('stack_posts', e.currentTarget.checked)} /> Piedini/fori impilamento verticale</label>
            {#if modular.stack_posts}
              <div class="fields">
                <DimensionInput label="Ø colonnina" min={8} max={30} step={0.5} value={modular.stack_post_diameter ?? 12} onChange={(v) => updateModular('stack_post_diameter', v)} />
                <DimensionInput label="Ø perno" min={3} max={20} step={0.5} value={modular.stack_pin_diameter ?? 6} onChange={(v) => updateModular('stack_pin_diameter', v)} />
                <DimensionInput label="Offset Y" min={5} max={90} step={0.5} value={modular.stack_offset_y ?? 18} onChange={(v) => updateModular('stack_offset_y', v)} />
                <DimensionInput label="Distanza moduli" min={0.5} max={20} step={0.5} value={modular.stack_gap ?? 3} onChange={(v) => updateModular('stack_gap', v)} />
              </div>
            {/if}
          </details>
        {:else if activeTab === 'walls'}
          <NestWallInspector
            settings={modular}
            selection={planSelection}
            onSelect={handlePlanSelect}
            onChangeWalls={(walls) => patchModular({ ...clearIncompatibleForPaths(), path_walls: walls })}
            onAddWall={addPathWall}
            onQuickPreset={handleQuickPreset}
          />
          <details class="fb-adv">
            <summary>Misure predefinite per nuove pareti/porte</summary>
            <div class="fields">
              <DimensionInput label="Spessore paratie" min={1} max={5} step={0.2} value={modular.chamber_wall} onChange={(v) => updateModular('chamber_wall', v)} />
              <DimensionInput label="Luce nuove porte" min={3} max={40} step={0.5} value={modular.passage_width} onChange={(v) => updateModular('passage_width', v)} />
              <DimensionInput label="Alt. nuove porte" min={2} max={30} step={0.5} value={modular.passage_height} onChange={(v) => updateModular('passage_height', v)} />
            </div>
          </details>
        {:else if activeTab === 'ports'}
          <h3>Scegli uscita da modificare</h3>
          <div class="fb-port-pills">
            {#each ([
              { side: 'left' as const, label: '−X Sinistra', role: 'femmina', enabled: modular.left_enabled ?? true, toggle: 'left_enabled' as const },
              { side: 'right' as const, label: '+X Destra', role: 'maschio', enabled: modular.right_enabled ?? true, toggle: 'right_enabled' as const },
              { side: 'top' as const, label: '+Y Alto', role: 'maschio', enabled: modular.top_enabled ?? false, toggle: 'top_enabled' as const },
              { side: 'bottom' as const, label: '−Y Basso', role: 'femmina', enabled: modular.bottom_enabled ?? false, toggle: 'bottom_enabled' as const }
            ]) as p (p.side)}
              <div class="fb-port-pill" class:active={selectedPort === p.side} class:off={!p.enabled}>
                <input type="checkbox" checked={p.enabled} aria-label="Attiva {p.label}" onchange={(e) => { updateModular(p.toggle, e.currentTarget.checked); if (e.currentTarget.checked) { selectedPort = p.side; planSelection = { kind: 'port', side: p.side }; } }} />
                <button type="button" onclick={() => { selectedPort = p.side; planSelection = { kind: 'port', side: p.side }; }}>
                  <b>{p.label}</b><small>{p.role}</small>
                </button>
              </div>
            {/each}
          </div>

          {#if selectedPort === 'left' && (modular.left_enabled ?? true)}
            <div class="fb-subcard">
              <div class="fields">
                <DimensionInput label="Posizione Y (−X)" min={-80} max={80} step={0.5} value={modular.left_offset} onChange={(v) => updateModular('left_offset', v)} />
                <DimensionInput label="Quota Z fondo" min={2} max={70} step={0.5} value={modular.left_bottom} onChange={(v) => updateModular('left_bottom', v)} />
              </div>
              <label class="check"><input type="checkbox" checked={modular.left_open ?? false} onchange={(e) => updateModular('left_open', e.currentTarget.checked)} /> Porticina −X aperta</label>
            </div>
          {:else if selectedPort === 'right' && (modular.right_enabled ?? true)}
            <div class="fb-subcard">
              <div class="fields">
                <DimensionInput label="Posizione Y (+X)" min={-80} max={80} step={0.5} value={modular.right_offset} onChange={(v) => updateModular('right_offset', v)} />
                <DimensionInput label="Quota Z fondo" min={2} max={70} step={0.5} value={modular.right_bottom} onChange={(v) => updateModular('right_bottom', v)} />
              </div>
              <label class="check"><input type="checkbox" checked={modular.right_open ?? false} onchange={(e) => updateModular('right_open', e.currentTarget.checked)} /> Porticina +X aperta</label>
            </div>
          {:else if selectedPort === 'top' && modular.top_enabled}
            <div class="fb-subcard">
              <div class="fields">
                <DimensionInput label="Posizione X (+Y)" min={-120} max={120} step={0.5} value={modular.top_offset ?? 0} onChange={(v) => updateModular('top_offset', v)} />
                <DimensionInput label="Quota Z fondo" min={2} max={70} step={0.5} value={modular.top_bottom ?? 8} onChange={(v) => updateModular('top_bottom', v)} />
              </div>
              <label class="check"><input type="checkbox" checked={modular.top_open ?? false} onchange={(e) => updateModular('top_open', e.currentTarget.checked)} /> Porticina +Y aperta</label>
            </div>
          {:else if selectedPort === 'bottom' && modular.bottom_enabled}
            <div class="fb-subcard">
              <div class="fields">
                <DimensionInput label="Posizione X (−Y)" min={-120} max={120} step={0.5} value={modular.bottom_offset ?? 0} onChange={(v) => updateModular('bottom_offset', v)} />
                <DimensionInput label="Quota Z fondo" min={2} max={70} step={0.5} value={modular.bottom_bottom ?? 8} onChange={(v) => updateModular('bottom_bottom', v)} />
              </div>
              <label class="check"><input type="checkbox" checked={modular.bottom_open ?? false} onchange={(e) => updateModular('bottom_open', e.currentTarget.checked)} /> Porticina −Y aperta</label>
            </div>
          {:else}
            <p class="muted" style="font-size:11px;margin:0">Questa uscita è spenta. Spunta la casella per attivarla.</p>
          {/if}

          <h3>Dimensioni comuni innesti</h3>
          <div class="fields">
            <DimensionInput label="Larghezza luce (mm)" min={4} max={40} step={0.5} value={modular.opening_width} onChange={(v) => updateModular('opening_width', v)} />
            <DimensionInput label="Altezza luce (mm)" min={3} max={30} step={0.5} value={modular.opening_height} onChange={(v) => updateModular('opening_height', v)} />
            <DimensionInput label="Profondità innesto" min={2} max={25} step={0.5} value={modular.overlap_depth} onChange={(v) => updateModular('overlap_depth', v)} />
            <DimensionInput label="Spessore collare" min={1.2} max={8} step={0.2} value={modular.collar} onChange={(v) => updateModular('collar', v)} />
          </div>

          <h3>Idratazione</h3>
          <label class="check"><input type="checkbox" checked={modular.hydration_enabled ?? false} onchange={(e) => updateModular('hydration_enabled', e.currentTarget.checked)} /> Aggiungi cartuccia di idratazione</label>
          {#if modular.hydration_enabled}
            <div class="fields">
              <DimensionInput label="Larghezza" min={10} max={100} step={1} value={modular.hydration_width ?? 25} onChange={(v) => updateModular('hydration_width', v)} />
              <DimensionInput label="Profondità" min={10} max={100} step={1} value={modular.hydration_length ?? 18} onChange={(v) => updateModular('hydration_length', v)} />
              <DimensionInput label="Altezza" min={5} max={50} step={1} value={modular.hydration_height ?? 10} onChange={(v) => updateModular('hydration_height', v)} />
              <DimensionInput label="Posizione X" min={-120} max={120} step={1} value={modular.hydration_x ?? 0} onChange={(v) => updateModular('hydration_x', v)} />
              <DimensionInput label="Posizione Y" min={-95} max={95} step={1} value={modular.hydration_y ?? 0} onChange={(v) => updateModular('hydration_y', v)} />
            </div>
          {/if}

          <details class="fb-adv">
            <summary>Opzioni tecniche porticine, viti blocco innesto e fori +Z/−Z</summary>
            <div class="fields">
              <DimensionInput label="Spessore porticina" min={1} max={5} step={0.1} value={modular.gate_thickness} onChange={(v) => updateModular('gate_thickness', v)} />
              <DimensionInput label="Sovrapp. porticina" min={1} max={5} step={0.1} value={modular.gate_overlap} onChange={(v) => updateModular('gate_overlap', v)} />
              <DimensionInput label="Guida porticina" min={1} max={4} step={0.1} value={modular.gate_rail} onChange={(v) => updateModular('gate_rail', v)} />
              <DimensionInput label="Presa porticina" min={2} max={15} step={0.5} value={modular.gate_grip} onChange={(v) => updateModular('gate_grip', v)} />
            </div>
            <label class="check"><input type="checkbox" checked={modular.lock_screw} onchange={(e) => updateModular('lock_screw', e.currentTarget.checked)} /> Vite di blocco sugli innesti</label>
            {#if modular.lock_screw}
              <div class="fields">
                <DimensionInput label="Ø vite blocco" min={1} max={5} step={0.1} value={modular.lock_diameter} onChange={(v) => updateModular('lock_diameter', v)} />
                <DimensionInput label="Ø pilota blocco" min={0.8} max={4} step={0.1} value={modular.lock_pilot} onChange={(v) => updateModular('lock_pilot', v)} />
                <DimensionInput label="Prof. pilota" min={0.5} max={4} step={0.1} value={modular.lock_depth} onChange={(v) => updateModular('lock_depth', v)} />
              </div>
            {/if}
            <div class="fields" style="margin-top:4px">
              {#if modular.left_enabled ?? true}<label class="check"><input type="checkbox" checked={modular.left_open ?? false} onchange={(e) => updateModular('left_open', e.currentTarget.checked)} /> Porticina −X aperta</label>{/if}
              {#if modular.right_enabled ?? true}<label class="check"><input type="checkbox" checked={modular.right_open ?? false} onchange={(e) => updateModular('right_open', e.currentTarget.checked)} /> Porticina +X aperta</label>{/if}
              {#if modular.top_enabled}<label class="check"><input type="checkbox" checked={modular.top_open ?? false} onchange={(e) => updateModular('top_open', e.currentTarget.checked)} /> Porticina +Y aperta</label>{/if}
              {#if modular.bottom_enabled}<label class="check"><input type="checkbox" checked={modular.bottom_open ?? false} onchange={(e) => updateModular('bottom_open', e.currentTarget.checked)} /> Porticina −Y aperta</label>{/if}
            </div>
            <div style="margin-top:6px">
              {#each modular.vertical_ports ?? [] as vp, vi (vi)}
                <div class="fields" style="margin-bottom:4px;padding:4px;border:1px solid #2b4054;border-radius:4px">
                  <label>Piano
                    <select value={vp.face} onchange={(e) => {
                      const next = (modular.vertical_ports ?? []).map((p, i) => i === vi ? { ...p, face: e.currentTarget.value as 'upper' | 'lower' } : p);
                      updateModular('vertical_ports', next);
                    }}>
                      <option value="upper">Coperchio (+Z)</option>
                      <option value="lower">Fondo (−Z)</option>
                    </select>
                  </label>
                  <DimensionInput label="X" min={-250} max={250} step={0.5} value={vp.x} onChange={(v) => updateModular('vertical_ports', (modular.vertical_ports ?? []).map((p, i) => i === vi ? { ...p, x: v } : p))} />
                  <DimensionInput label="Y" min={-250} max={250} step={0.5} value={vp.y} onChange={(v) => updateModular('vertical_ports', (modular.vertical_ports ?? []).map((p, i) => i === vi ? { ...p, y: v } : p))} />
                  <DimensionInput label="Ø sede" min={4} max={60} step={0.5} value={vp.diameter} onChange={(v) => updateModular('vertical_ports', (modular.vertical_ports ?? []).map((p, i) => i === vi ? { ...p, diameter: v } : p))} />
                  <label class="check"><input type="checkbox" checked={vp.plugged ?? false} onchange={(e) => updateModular('vertical_ports', (modular.vertical_ports ?? []).map((p, i) => i === vi ? { ...p, plugged: e.currentTarget.checked } : p))} /> Tappo</label>
                  <button type="button" class="mini" onclick={() => {
                    const next = (modular.vertical_ports ?? []).filter((_, i) => i !== vi);
                    updateModular('vertical_ports', next.length ? next : null);
                  }}>Elimina</button>
                </div>
              {/each}
              <button
                type="button"
                class="mini"
                disabled={(modular.vertical_ports ?? []).length >= 8}
                onclick={() => updateModular('vertical_ports', [...(modular.vertical_ports ?? []), { face: 'upper', x: 0, y: 0, diameter: 12, plugged: false }])}
              >+ Attacco verticale (+Z / −Z)</button>
            </div>
          </details>
        {:else if activeTab === 'lid'}
          <div class="mech-seg" style="width:100%" role="group" aria-label="Tipo sede coperchio">
            {#each [
              { id: 'surface', label: 'In appoggio' },
              { id: 'recess', label: 'Incassato' },
              { id: 'frame', label: 'Doppio (lastra)' }
            ] as m (m.id)}
              <button
                type="button"
                style="flex:1"
                class:active={(modular.lid_mode ?? 'recess') === m.id}
                onclick={() => {
                  const nextMode = m.id as ModularCmd['lid_mode'];
                  if (nextMode === 'frame') {
                    const g = modular.clearance;
                    const sw = modular.gate_thickness + 2 * g;
                    const extent = modular.wall + modular.overlap_depth + modular.collar + g;
                    const femSlotInner = extent + modular.gate_rail + sw;
                    const lidIn = (modular.lid_rim ?? 1.2) + (modular.lid_fit_clearance ?? 0.25);
                    const needFemale = (modular.left_enabled ?? true) || (modular.bottom_enabled ?? false);
                    const minFw = needFemale ? Math.ceil((femSlotInner + 0.9 - lidIn) * 2) / 2 : 14;
                    const fw = Math.max(modular.frame_width ?? 14, minFw);
                    const pg = (modular.panel_fit_clearance ?? -1) === -1 ? (modular.lid_fit_clearance ?? 0.25) : (modular.panel_fit_clearance ?? 0.25);
                    const pIn = Math.max(lidIn + pg + 0.9, Math.min(lidIn + fw - 0.9, modular.panel_inset ?? 10));
                    patchModular({
                      lid_mode: 'frame',
                      frame_width: fw,
                      frame_width_sides: null,
                      panel_inset: Number(pIn.toFixed(1)),
                      panel_inset_sides: null
                    });
                  } else {
                    updateModular('lid_mode', nextMode);
                  }
                }}
              >
                {m.label}
              </button>
            {/each}
          </div>

          <div class="fields">
            <DimensionInput label="Spessore coperchio / cornice" min={1} max={8} step={0.2} value={modular.lid} onChange={(v) => updateModular('lid', v)} />
            <DimensionInput label="Gioco montaggio" min={0.1} max={1} step={0.05} value={modular.clearance} onChange={(v) => updateModular('clearance', v)} />
            {#if (modular.lid_mode ?? 'recess') !== 'surface'}
              <DimensionInput label="Profondità scasso (−1=filo)" min={-1} max={30} step={0.2} value={modular.lid_recess_depth ?? -1} onChange={(v) => updateModular('lid_recess_depth', v)} />
              <DimensionInput label="Bordo esterno residuo" min={0.8} max={12} step={0.2} value={modular.lid_rim ?? 1.2} onChange={(v) => updateModular('lid_rim', v)} />
              <DimensionInput label="Gioco laterale sede" min={0.1} max={2} step={0.05} value={modular.lid_fit_clearance ?? 0.25} onChange={(v) => updateModular('lid_fit_clearance', v)} />
              <DimensionInput label="Battuta sotto sede" min={1} max={15} step={0.5} value={modular.lid_support_thickness ?? 4} onChange={(v) => updateModular('lid_support_thickness', v)} />
            {/if}
          </div>

          {#if modular.lid_mode === 'frame'}
            <h3>Lastra trasparente (sede inferiore)</h3>
            <div class="fields">
              <DimensionInput label="Spessore lastra" min={0.5} max={10} step={0.1} value={modular.panel_thickness ?? 2} onChange={(v) => updateModular('panel_thickness', v)} />
              <DimensionInput label="Rientro bordo lastra" min={2} max={35} step={0.5} value={modular.panel_inset ?? 10} onChange={(v) => updateModular('panel_inset', v)} />
              <DimensionInput label="Gioco verticale sopra" min={0} max={2} step={0.1} value={modular.panel_gap ?? 0} onChange={(v) => updateModular('panel_gap', v)} />
              <DimensionInput label="Larghezza cornice" min={2} max={40} step={0.5} value={modular.frame_width ?? 14} onChange={(v) => updateModular('frame_width', v)} />
            </div>
          {/if}

          <label class="iris-check" style="margin-top:2px">
            <input type="checkbox" checked={modular.opaque_cover ?? false} onchange={(e) => updateModular('opaque_cover', e.currentTarget.checked)} />
            <b>Doppio coperchio:</b> aggiungi coperchio opaco removibile sopra
          </label>
          {#if modular.opaque_cover}
            <DimensionInput label="Spessore coperchio opaco (mm)" min={0.8} max={8} step={0.2} value={modular.opaque_cover_thickness ?? 2} onChange={(v) => updateModular('opaque_cover_thickness', v)} />
          {/if}

          <h3>Viti (scasso + coperchio coordinati)</h3>
          <div class="fields">
            <label>
              Sede viti
              <select value={modular.screw_style ?? 'rail'} onchange={(e) => updateModular('screw_style', e.currentTarget.value as 'rail' | 'boss')}>
                <option value="rail">Bordo interno / scasso</option>
                <option value="boss">Colonnine dedicate</option>
              </select>
            </label>
            <DimensionInput label="Foro vite (mm)" min={1} max={8} step={0.1} value={modular.screw_diameter} onChange={(v) => updateModular('screw_diameter', v)} />
            <DimensionInput label="Foro pilota (mm)" min={0.8} max={6} step={0.1} value={modular.pilot_diameter} onChange={(v) => updateModular('pilot_diameter', v)} />
            <DimensionInput label="Svasatura testa (0=no)" min={0} max={15} step={0.2} value={modular.lid_countersink_diameter ?? 0} onChange={(v) => updateModular('lid_countersink_diameter', v)} />
            {#if !modular.lid_holes}
              <DimensionInput label="Viti per lato lungo" min={0} max={6} step={1} value={modular.screw_count} onChange={(v) => updateModular('screw_count', Math.round(v))} />
              <DimensionInput label="Distanza bordo X (mm)" min={3} max={40} step={0.5} value={modular.screw_edge} onChange={(v) => updateModular('screw_edge', v)} />
            {/if}
          </div>

          <div class="row" style="gap:4px;margin-top:4px">
            {#if !modular.lid_holes}
              <button type="button" class="mini" onclick={enableCustomScrews}>Personalizza posizioni viti (X, Y)</button>
            {:else}
              <button type="button" class="mini" onclick={addScrewHole}>+ Vite</button>
              <button type="button" class="mini" onclick={() => updateModular('lid_holes', null)}>Torna a viti automatiche</button>
            {/if}
          </div>
          {#if modular.lid_holes}
            <div class="screw-list">
              {#each modular.lid_holes as [sx, sy], i (i)}
                <div class="screw-row">
                  <span>V{i + 1}</span>
                  <DimensionInput label="X" value={sx} step={0.5} onChange={(v) => updateScrewHole(i, 0, v)} />
                  <DimensionInput label="Y" value={sy} step={0.5} onChange={(v) => updateScrewHole(i, 1, v)} />
                  <button type="button" class="mini" onclick={() => removeScrewHole(i)} title="Rimuovi vite">×</button>
                </div>
              {/each}
            </div>
          {/if}
          <details class="fb-adv" open={(modular.seal_width ?? 0) > 0}>
            <summary>Guarnizione nella battuta, svasatura e colonnine</summary>
            <label class="iris-check" style="margin-bottom:6px">
              <input
                type="checkbox"
                checked={(modular.seal_width ?? 0) > 0}
                onchange={(e) => {
                  if (e.currentTarget.checked) {
                    const mode = modular.lid_mode ?? 'recess';
                    const lidIn = (modular.lid_rim ?? 1.2) + (modular.lid_fit_clearance ?? 0.25);
                    const autoInset =
                      mode === 'frame'
                        ? Number(((modular.panel_inset ?? 10) + 2.0).toFixed(1))
                        : mode === 'recess'
                          ? Number((Math.max(modular.wall, lidIn) + 3.2).toFixed(1))
                          : Number((modular.wall + modular.rim_width / 2).toFixed(1));
                    patchModular({
                      layout: 'assembly',
                      seal_width: 1.6,
                      seal_inset: autoInset,
                      seal_depth: 1,
                      seal_clearance: 0.1
                    });
                  } else {
                    updateModular('seal_width', 0);
                  }
                }}
              />
              <b>Attiva guarnizione</b> (calcola automaticamente una sede valida sulla battuta)
            </label>
            <div class="fields">
              <DimensionInput label="Larghezza gola (0=no)" min={0} max={12} step={0.1} value={modular.seal_width ?? 0} onChange={(v) => patchModular({ layout: v > 0 ? 'assembly' : modular.layout, seal_width: v })} />
              <DimensionInput label="Distanza bordo gola" min={1} max={40} step={0.2} value={modular.seal_inset ?? 3} onChange={(v) => updateModular('seal_inset', v)} />
              <DimensionInput label="Profondità gola" min={0.5} max={8} step={0.1} value={modular.seal_depth ?? 1} onChange={(v) => updateModular('seal_depth', v)} />
              <DimensionInput label="Gioco guarnizione" min={0} max={0.8} step={0.05} value={modular.seal_clearance ?? 0.1} onChange={(v) => updateModular('seal_clearance', v)} />
              <DimensionInput label="Profondità svasatura" min={0.2} max={8} step={0.1} value={modular.lid_countersink_depth ?? 1} onChange={(v) => updateModular('lid_countersink_depth', v)} />
              {#if modular.screw_style === 'boss'}
                <DimensionInput label="Ø colonnina vite" min={3} max={24} step={0.5} value={modular.screw_boss_diameter ?? 8} onChange={(v) => updateModular('screw_boss_diameter', v)} />
                <DimensionInput label="Prof. pilota colonnina" min={1} max={30} step={0.5} value={modular.screw_pilot_depth ?? 6} onChange={(v) => updateModular('screw_pilot_depth', v)} />
              {/if}
              {#if (modular.lid_mode ?? 'recess') !== 'surface'}
                <DimensionInput label="Appoggio min. battuta" min={0.8} max={10} step={0.1} value={modular.panel_support_overlap ?? 1.5} onChange={(v) => updateModular('panel_support_overlap', v)} />
              {/if}
            </div>
          </details>
        {:else}
          <NestMagnetEditor settings={modular} part="controls" bind:selectedIdx={selectedMagnetIdx} bind:viewFace={magnetViewFace} onChange={patchModular} />
        {/if}
      {:else if activePreset === 'tower_nest'}
        <div class="fields">
          <DimensionInput label="Diametro (mm)" min={40} max={160} step={1} value={tower.diameter} onChange={(v) => updateTower('diameter', v)} />
          <DimensionInput label="Altezza tubo (mm)" min={40} max={240} step={2} value={tower.tube_height} onChange={(v) => updateTower('tube_height', v)} />
          <DimensionInput label="Numero ripiani" min={2} max={16} step={1} value={tower.levels} onChange={(v) => updateTower('levels', Math.round(v))} />
          <DimensionInput label="Ø passaggi (mm)" min={4} max={30} step={0.5} value={tower.passage_diameter} onChange={(v) => updateTower('passage_diameter', v)} />
        </div>
        <label>
          Nucleo interno
          <select value={tower.core_style ?? 'shelves'} onchange={(e) => updateTower('core_style', e.currentTarget.value as TowerCmd['core_style'])}>
            <option value="shelves">Ripiani circolari</option>
            <option value="organic">Camere organiche raccordate</option>
          </select>
        </label>
      {:else}
        <div class="fields">
          <DimensionInput label="Larghezza (mm)" min={50} max={300} step={2} value={arena.width} onChange={(v) => updateArena('width', v)} />
          <DimensionInput label="Profondità (mm)" min={50} max={300} step={2} value={arena.length} onChange={(v) => updateArena('length', v)} />
          <DimensionInput label="Altezza (mm)" min={35} max={250} step={2} value={arena.height} onChange={(v) => updateArena('height', v)} />
          <DimensionInput label="Feritoie aria" min={0} max={24} step={1} value={arena.vent_count ?? 0} onChange={(v) => updateArena('vent_count', Math.round(v))} />
        </div>
      {/if}
    </div>

    <div class="fb-preview-col">
      <div class="mech-preview-card">
        <div class="mech-mode-bar">
          {#if activePreset === 'modular_nest'}
            <div class="mech-seg" role="group" aria-label="Vista anteprima">
              <button type="button" class:active={viewMode === 'both'} onclick={() => (viewMode = 'both')}>2D + 3D</button>
              <button type="button" class:active={viewMode === '2d'} onclick={() => (viewMode = '2d')}>Pianta 2D</button>
              <button type="button" class:active={viewMode === '3d'} onclick={() => (viewMode = '3d')}>Vista 3D</button>
            </div>
          {/if}
          <div class="mech-seg" role="group" aria-label="Disposizione anteprima">
            {#each layoutOptions as opt (opt.value)}
              <button
                type="button"
                class:active={currentLayout === opt.value}
                onclick={() => setLayout(opt.value)}
              >
                {opt.label}
              </button>
            {/each}
          </div>
          <div class="mech-bar-right">
            <label class="mech-live-toggle" title="Aggiorna l’esempio 3D automaticamente">
              <input
                type="checkbox"
                checked={livePreview}
                onchange={(e) => {
                  livePreview = e.currentTarget.checked;
                  if (livePreview && (stale || !generated.length)) schedulePreview(true);
                }}
              />
              Live
            </label>
            <span class="mech-status-pill {statusPill.cls}">{statusPill.text}</span>
          </div>
        </div>

        {#if activePreset === 'modular_nest' && (viewMode === '2d' || viewMode === 'both')}
          {#if activeTab === 'lid'}
            <NestLidPlan2D
              settings={modular}
              selection={planSelection}
              onSelect={handlePlanSelect}
              height={fullscreen ? (viewMode === '2d' ? 520 : 280) : 260}
              onChange={patchModular}
            />
          {:else if activeTab === 'magnets'}
            <NestMagnetEditor
              settings={modular}
              part="canvas"
              bind:selectedIdx={selectedMagnetIdx}
              bind:viewFace={magnetViewFace}
              height={fullscreen ? (viewMode === '2d' ? 520 : 290) : 280}
              onChange={patchModular}
            />
          {:else}
            <NestPlan2D
              settings={modular}
              {moveDoorsTogether}
              selection={planSelection}
              onSelect={handlePlanSelect}
              height={fullscreen ? (viewMode === '2d' ? 520 : 280) : 240}
              onChange={patchModular}
            />
          {/if}
        {/if}

        {#if error}
          <div class="mech-inline-error" role="alert">
            <div><strong>Errore di calcolo:</strong> {error}</div>
            {#if activePreset === 'modular_nest' && (invalidPorts.length > 0 || /Porta:|ingombro|quota Z|angolo arrotondato/i.test(error))}
              <div class="fb-err-actions">
                <button type="button" class="mini fb-fix-btn" onclick={fixPortBounds}>Riallinea porte nei limiti</button>
                <button type="button" class="mini" onclick={() => (activeTab = 'ports')}>Vai a Uscite & Acqua</button>
              </div>
            {/if}
          </div>
        {/if}

        {#if magnetNotices.length && !error}
          <div class="fb-magnet-warn" role="status">
            {#each magnetNotices as mn}<p style="margin:0">{mn}</p>{/each}
          </div>
        {/if}

        {#if viewMode === '3d' || viewMode === 'both' || activePreset !== 'modular_nest'}
          {#if previewMeshes.length}
            {#if (stale || error) && !busy}
              <div class="mech-stale-banner" class:is-err={!!error}>
                <span>
                  {#if error}
                    ⚠ Anteprima 3D ferma all’ultima versione valida — risolvi l’errore sopra per aggiornare magneti e modifiche.
                  {:else}
                    Mostra l’ultima anteprima valida.
                  {/if}
                </span>
                {#if !error}
                  <button type="button" class="mini" onclick={() => calculate(false, true)}>Aggiorna ora</button>
                {/if}
              </div>
            {/if}

            <PreviewInspector
              meshes={previewMeshes}
              {partLabels}
              title="Anteprima Formicaio 3D"
              height={fullscreen ? (viewMode === '3d' ? 520 : 320) : 260}
              showExplodeSlider={false}
              forcedOpacities={panelOpacities}
            />

            {#if summary.state === 'warn' || summary.state === 'incomplete'}
              <div class="mech-collision-box" class:incomplete={summary.state === 'incomplete'}>
                <div class="mech-collision-head">
                  <strong>{summary.label}</strong>
                  <span class="muted" style="font-size:10px">{summary.testedPairs} coppie verificate</span>
                </div>
                {#if summary.pairs.length}
                  <ul class="mech-collision-list">
                    {#each visiblePairs as pair}
                      <li>
                        <span><b>{pair.firstName}</b> ↔ <b>{pair.secondName}</b></span>
                        {#if pair.volumeMm3 !== null && pair.volumeMm3 !== undefined}
                          <span class="vol">{pair.volumeMm3.toFixed(2)} mm³</span>
                        {:else}
                          <span class="vol">{pair.status}</span>
                        {/if}
                      </li>
                    {/each}
                  </ul>
                  {#if summary.pairs.length > 4}
                    <button type="button" class="mini" onclick={() => (showAllIssues = !showAllIssues)}>
                      {showAllIssues ? 'Mostra meno' : `Mostra tutte (${summary.pairs.length})`}
                    </button>
                  {/if}
                {/if}
              </div>
            {:else if summary.state === 'ok'}
              <div class="mech-ok-box">
                ✓ Nessuna interferenza nominale ({summary.testedPairs} coppie verificate).
              </div>
            {:else if summary.state === 'unknown' && !stale && !busy && !error}
              <div class="row" style="margin:0;align-items:center;justify-content:space-between">
                <span class="muted" style="font-size:10.5px">Anteprima veloce (collisioni non ancora verificate).</span>
                <button type="button" class="mini" disabled={checkingCollisions} onclick={checkCollisions}>
                  {checkingCollisions ? 'Verifica…' : 'Verifica collisioni'}
                </button>
              </div>
            {/if}
          {:else if busy}
            <div class="mech-empty">Calcolo modello 3D in corso…</div>
          {:else if !error}
            <div class="mech-empty">Premi <b>Aggiorna</b> per vedere il modello 3D.</div>
          {/if}
        {/if}
      </div>

      <div class="row" style="margin-top:8px">
        <button
          type="button"
          class="primary"
          disabled={busy || stale || !!error}
          onclick={() => (generated.length ? (() => { fullscreen = false; onAddToScene(generated, editingGroupId); })() : calculate(true))}
        >
          {busy
            ? 'Calcolo…'
            : editingGroupId
              ? generated.length
                ? `Aggiorna formicaio (${generated.length} pezzi)`
                : 'Aggiorna formicaio'
              : generated.length
                ? `Inserisci nella scena (${generated.length} pezzi)`
                : 'Inserisci nella scena'}
        </button>
        <button type="button" disabled={busy} onclick={() => calculate(false, true)}>
          Aggiorna
        </button>
      </div>

      {#if otherWarnings.length}
        <details style="margin-top:4px">
          <summary class="muted">ℹ Note tecniche ({otherWarnings.length})</summary>
          {#each otherWarnings as w}<p class="warning">{w}</p>{/each}
        </details>
      {/if}
    </div>
  </div>
</div>

<style>
  .formicarium-builder {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .formicarium-builder.fb-fullscreen {
    position: fixed;
    inset: 14px;
    z-index: 900;
    background: #101822;
    border: 1px solid #3c546c;
    border-radius: 10px;
    padding: 14px;
    box-shadow: 0 24px 64px rgba(0, 0, 0, 0.72);
    overflow: hidden;
  }
  .fb-topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }
  .fb-expand-btn {
    border-color: #4f7b9e;
    color: #cbe7ff;
    white-space: nowrap;
  }
  .fb-workspace {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
  }
  .fb-workspace.split {
    display: grid;
    grid-template-columns: minmax(340px, 420px) minmax(0, 1fr);
    gap: 14px;
    flex: 1;
    overflow: hidden;
  }
  .fb-controls,
  .fb-preview-col {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
  }
  .fb-controls > *,
  .fb-preview-col > * {
    flex-shrink: 0;
  }
  .fb-controls :global(.iris-check),
  .fb-controls :global(.check) {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 7px;
    text-align: left;
    font-size: 11px;
  }
  .fb-controls :global(.iris-check input),
  .fb-controls :global(.check input) {
    width: auto;
    margin: 0;
    flex-shrink: 0;
  }
  .fb-controls :global(.mech-seg) {
    flex-shrink: 0;
  }
  .fb-workspace.split .fb-controls,
  .fb-workspace.split .fb-preview-col {
    overflow-y: auto;
    padding-right: 4px;
  }
  .fb-face-checks {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px 8px;
    padding: 6px 8px;
    background: #15212d;
    border: 1px solid #2b3e52;
    border-radius: 6px;
  }
  .screw-list {
    display: flex;
    flex-direction: column;
    gap: 4px;
    max-height: 180px;
    overflow-y: auto;
  }
  .screw-row {
    display: grid;
    grid-template-columns: 28px 1fr 1fr auto;
    gap: 4px;
    align-items: end;
    font-size: 10.5px;
    color: #9eb6cc;
  }
  .fb-err-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-top: 6px;
  }
  .fb-fix-btn {
    border-color: #4fd1b5;
    color: #d8fff5;
    background: #1a3e38;
  }
  .fb-magnet-warn {
    padding: 5px 8px;
    border: 1px solid #d6a04488;
    background: #2f2516;
    color: #f4d38d;
    border-radius: 6px;
    font-size: 10.5px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .mech-stale-banner.is-err {
    border-color: #ef6b7388;
    background: #361c20;
    color: #ffc2c7;
  }
  .fb-adv {
    margin-top: 6px;
    padding: 5px 8px;
    background: #131f2b;
    border: 1px solid #2a3e52;
    border-radius: 6px;
    font-size: 11px;
  }
  .fb-adv summary {
    cursor: pointer;
    color: #9ec0dc;
    font-weight: 600;
  }
  .fb-adv[open] summary {
    margin-bottom: 6px;
  }
  .fb-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
  }
  .fb-tabs button {
    font-size: 10.5px;
    padding: 4px 7px;
  }
  .fb-hint {
    margin: -2px 0 0;
    font-size: 10.5px;
    color: #8fb0cc;
  }
  .fb-port-pills {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 5px;
  }
  .fb-port-pill {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 5px 7px;
    background: #131f2b;
    border: 1px solid #2b3f52;
    border-radius: 6px;
  }
  .fb-port-pill.active {
    border-color: #ffd166;
    background: #1b2a38;
  }
  .fb-port-pill.off {
    opacity: 0.6;
  }
  .fb-port-pill button {
    flex: 1;
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    background: none;
    border: none;
    padding: 0;
    color: #dbe9f5;
    cursor: pointer;
    font-size: 11px;
    line-height: 1.15;
  }
  .fb-port-pill button small {
    font-size: 9.5px;
    color: #8ca8c0;
  }
  .fb-subcard {
    padding: 6px 8px;
    background: #13202c;
    border: 1px solid #355068;
    border-radius: 6px;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
</style>
