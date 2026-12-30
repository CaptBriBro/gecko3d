<script lang="ts">
  import type { Project, CadObject, Mesh, Vec3 } from '$lib/models/project';
  import type { FaceHit, FaceKind, FaceFields, FaceCommand } from '$lib/models/face';
  import { faceDefaults } from '$lib/models/face';
  import type { MechanicalResult } from '$lib/models/mechanical';
  import { api } from '$lib/services/api';
  import { buildPartLabels, formatMechanicalError } from '$lib/editor/irisHelpers';
  import {
    FEATURE_FACES,
    getFaceFrame,
    getTimelineBounds,
    referenceToFaceLocal,
    type PlacedFeature
  } from '$lib/editor/facePlacement';
  import type { FeatureFace } from '$lib/models/parametric';
  import PreviewInspector from './PreviewInspector.svelte';
  import FeatureFacePlacer from './FeatureFacePlacer.svelte';
  import DimensionInput from './DimensionInput.svelte';

  import type { FeatureOverlayData } from './featureOverlay3d';

  let {
    project,
    hit,
    selectedId = '',
    lockedMode = null,
    faceMode = false,
    onEnableFaceMode,
    onClearFaceHit,
    onPreviewOverlay,
    onApply
  }: {
    project: Project;
    hit: FaceHit | null;
    selectedId?: string;
    lockedMode?: 'fastener' | 'grid' | 'opening' | 'hatch' | null;
    faceMode?: boolean;
    onEnableFaceMode?: () => void;
    onClearFaceHit?: () => void;
    onPreviewOverlay?: (data: FeatureOverlayData | null) => void;
    onApply: (objects: CadObject[], ids: string[]) => void;
  } = $props();

  let host = $state('');
  let featureId = $state('');
  let data = $state<FaceFields>({ ...faceDefaults.face_fastener });
  let lastLockedMode = $state<typeof lockedMode>(undefined as unknown as typeof lockedMode);
  $effect(() => {
    if (lockedMode !== lastLockedMode) {
      lastLockedMode = lockedMode;
      featureId = '';
      if (lockedMode === 'fastener') data = { ...faceDefaults.face_fastener };
      else if (lockedMode === 'grid') data = { ...faceDefaults.face_grid };
      else if (lockedMode === 'opening') data = { ...faceDefaults.face_opening };
      else if (lockedMode === 'hatch') data = { ...faceDefaults.face_hatch };
    }
  });
  let point = $state<Vec3>([0, 0, 0]);
  let normal = $state<Vec3>([0, 0, 1]);
  let direction = $state('auto');
  let quickFace = $state<FeatureFace>('+Z');
  let placeOffset = $state<{ x: number; y: number }>({ x: 0, y: 0 });
  let result = $state<MechanicalResult | null>(null);
  let base = $state.raw<Project | null>(null);
  let meshes = $state.raw<Mesh[]>([]);
  let busy = $state(false);
  let error = $state('');
  let autoUpdateTimer: ReturnType<typeof setTimeout> | null = null;
  let lastAutoSig = '';
  let liveApplied = $state(false);
  let liveCreatedId = $state('');

  let current = $derived(project.cad_objects.find((o) => o.id === host));
  let eligibleHosts = $derived(
    project.cad_objects.filter(
      (o) =>
        ['parametric', 'box', 'cylinder', 'extrusion'].includes(o.type) &&
        !o.generated_group &&
        !o.template_id &&
        !o.assembly_instance_id &&
        !o.reference_kind &&
        !o.cuts.length
    )
  );
  let existing = $derived(
    current?.timeline?.features.filter(
      (f): f is Extract<import('$lib/models/parametric').Feature, { kind: 'face_fastener' | 'face_grid' | 'face_opening' | 'face_hatch' | 'face_cartridge' }> => {
        if (lockedMode === 'fastener') return f.kind === 'face_fastener';
        if (lockedMode === 'grid') return f.kind === 'face_grid';
        if (lockedMode === 'opening') return f.kind === 'face_opening';
        if (lockedMode === 'hatch') return f.kind === 'face_hatch' || f.kind === 'face_cartridge';
        return (
          f.kind === 'face_fastener' ||
          f.kind === 'face_grid' ||
          f.kind === 'face_opening' ||
          f.kind === 'face_hatch' ||
          f.kind === 'face_cartridge'
        );
      }
    ) ?? []
  );
  let selectedFeature = $derived(existing.find((f) => f.id === featureId));
  let partLabels = $derived(result ? buildPartLabels(result.objects) : {});
  let isFaceRefError = $derived(/faccia|superficie|riferimento/i.test(error));
  let liveFitWarning = $derived.by<string>(() => {
    if (!current?.timeline) return '';
    const refLoc = selectedFeature
      ? referenceToFaceLocal(getTimelineBounds(current.timeline, selectedFeature.id), selectedFeature.reference)
      : null;
    const f = refLoc?.face ?? quickFace;
    const bounds = getTimelineBounds(current.timeline, selectedFeature?.id);
    const frame = getFaceFrame(bounds, f);
    if (data.kind === 'face_hatch' || data.kind === 'face_cartridge') {
      const totalW = data.opening_width + 2 * data.overlap;
      const totalH = data.opening_length + 2 * data.overlap;
      if (totalW > frame.width + 0.01 || totalH > frame.height + 0.01) {
        return `Telaio ${Number(totalW.toFixed(1))}×${Number(totalH.toFixed(1))} mm più grande della faccia ${Number(frame.width.toFixed(1))}×${Number(frame.height.toFixed(1))} mm: riduci apertura o sovrapposizione.`;
      }
      if (frame.cavityRect && frame.wallThickness != null && data.frame_thickness > frame.wallThickness + 0.01) {
        const halfH = totalH / 2;
        const cy = refLoc?.y ?? placeOffset.y;
        if (cy + halfH > frame.cavityRect.vMin + 0.01 && cy - halfH < frame.cavityRect.vMax - 0.01) {
          return `Lo sportello richiede ${data.frame_thickness} mm di parete piena, ma la zona svuotata ha parete da ${frame.wallThickness} mm.`;
        }
      }
    }
    if (data.kind === 'face_opening') {
      const totalW = data.width + 2 * data.border;
      const totalH = data.length + 2 * data.border;
      const cx0 = refLoc?.x ?? placeOffset.x;
      const cy0 = refLoc?.y ?? placeOffset.y;
      const mLeft = cx0 - totalW / 2 - frame.uMin;
      const mRight = frame.uMax - (cx0 + totalW / 2);
      const mBottom = cy0 - totalH / 2 - frame.vMin;
      const mTop = frame.vMax - (cy0 + totalH / 2);
      const minM = Math.min(mLeft, mRight, mBottom, mTop);
      if (minM < -1e-3) {
        return `Il bordo dell'apertura (${data.border} mm) esce di ${Number(Math.abs(minM).toFixed(2))} mm dal lato della faccia. Sposta verso il centro o riduci Bordo/Dimensioni.`;
      }
    }
    if (data.kind === 'face_grid') {
      if (frame.cavityRect && !frame.isShellOpening && frame.wallThickness != null) {
        const hasPartialCavity =
          frame.cavityRect.vMin > frame.vMin + 0.01 ||
          frame.cavityRect.vMax < frame.vMax - 0.01 ||
          frame.cavityRect.uMin > frame.uMin + 0.01 ||
          frame.cavityRect.uMax < frame.uMax - 0.01;
        if (hasPartialCavity && data.depth > frame.wallThickness + 0.01) {
          return `Parete non uniforme: questa faccia è in parte piena e in parte svuotata (${frame.wallThickness} mm). La griglia richiede una parete di spessore uniforme pari a ${data.depth} mm (es. un pannello piatto o un coperchio).`;
        }
      }
      if (data.pitch - data.web < 0.5) {
        return 'Passo troppo piccolo rispetto allo spessore delle nervature.';
      }
    }
    return '';
  });

  function closestAxisFace(n: Vec3): FeatureFace {
    const ax = Math.abs(n[0]);
    const ay = Math.abs(n[1]);
    const az = Math.abs(n[2]);
    if (ax >= ay && ax >= az) return n[0] >= 0 ? '+X' : '-X';
    if (ay >= ax && ay >= az) return n[1] >= 0 ? '+Y' : '-Y';
    return n[2] >= 0 ? '+Z' : '-Z';
  }

  let isDiagonalNormal = $derived(
    [Math.abs(normal[0]) > 1e-3, Math.abs(normal[1]) > 1e-3, Math.abs(normal[2]) > 1e-3].filter(Boolean).length > 1
  );

  function syncPointFromOffset(f: FeatureFace, ox: number, oy: number) {
    if (!current?.timeline) return;
    const bounds = getTimelineBounds(current.timeline);
    const frame = getFaceFrame(bounds, f);
    const lx = frame.origin[0] + frame.xDir[0] * ox + frame.yDir[0] * oy;
    const ly = frame.origin[1] + frame.xDir[1] * ox + frame.yDir[1] * oy;
    const lz = frame.origin[2] + frame.xDir[2] * ox + frame.yDir[2] * oy;
    point = [
      Number((current.position[0] + lx).toFixed(3)),
      Number((current.position[1] + ly).toFixed(3)),
      Number((current.position[2] + lz).toFixed(3))
    ];
    normal = [...frame.normal];
    direction = f === '+X' || f === '-X' ? 'y' : 'x';
  }

  function applyQuickFace(f: FeatureFace) {
    quickFace = f;
    placeOffset = { x: 0, y: 0 };
    onClearFaceHit?.();
    syncPointFromOffset(f, 0, 0);
    invalidate();
  }

  let virtualPlaceFeature = $derived.by<PlacedFeature | null>(() => {
    if (!current?.timeline) return null;
    if (data.kind === 'face_fastener') {
      if (data.style === 'magnet_rect') {
        return {
          id: 'virtual-fastener',
          enabled: true,
          kind: 'pocket',
          face: quickFace,
          x: data.x,
          y: data.y,
          width: Math.max(0.5, data.diameter),
          length: Math.max(0.5, data.length),
          depth: Math.max(0.3, data.depth),
          through: false,
          mirror_x: Boolean(data.mirror_x),
          mirror_y: Boolean(data.mirror_y)
        };
      }
      return {
        id: 'virtual-fastener',
        enabled: true,
        kind: 'hole',
        face: quickFace,
        x: data.x,
        y: data.y,
        diameter: Math.max(0.5, data.diameter),
        depth: Math.max(0.3, data.depth),
        through: false,
        mirror_x: Boolean(data.mirror_x),
        mirror_y: Boolean(data.mirror_y)
      };
    }
    if (data.kind === 'face_opening') {
      return {
        id: 'virtual-opening',
        enabled: true,
        kind: 'pocket',
        face: quickFace,
        x: placeOffset.x,
        y: placeOffset.y,
        width: Math.max(1, data.width),
        length: Math.max(1, data.length),
        depth: Math.max(0.3, data.depth),
        through: data.through
      };
    }
    if (data.kind === 'face_hatch' || data.kind === 'face_cartridge') {
      return {
        id: 'virtual-hatch',
        enabled: true,
        kind: 'pocket',
        face: quickFace,
        x: placeOffset.x,
        y: placeOffset.y,
        width: Math.max(2, data.opening_width + 2 * data.overlap),
        length: Math.max(2, data.opening_length + 2 * data.overlap),
        depth: Math.max(0.5, data.frame_thickness),
        through: false
      };
    }
    return null;
  });

  function handleVirtualPatch(changes: Partial<PlacedFeature>) {
    if (changes.face && changes.face !== quickFace) {
      applyQuickFace(changes.face);
      if (data.kind === 'face_fastener') {
        data = { ...data, x: 0, y: 0 };
      }
      return;
    }
    if (data.kind === 'face_fastener') {
      data = {
        ...data,
        ...(changes.x !== undefined ? { x: changes.x } : {}),
        ...(changes.y !== undefined ? { y: changes.y } : {}),
        ...(changes.mirror_x !== undefined ? { mirror_x: changes.mirror_x } : {}),
        ...(changes.mirror_y !== undefined ? { mirror_y: changes.mirror_y } : {})
      };
      invalidate();
      return;
    }
    if (changes.x !== undefined || changes.y !== undefined) {
      const nx = changes.x ?? placeOffset.x;
      const ny = changes.y ?? placeOffset.y;
      placeOffset = { x: nx, y: ny };
      syncPointFromOffset(quickFace, nx, ny);
      invalidate();
    }
  }

  $effect(() => {
    if (!onPreviewOverlay) return;
    if (current?.timeline) {
      const refLoc = selectedFeature
        ? referenceToFaceLocal(getTimelineBounds(current.timeline, selectedFeature.id), selectedFeature.reference)
        : null;
      const previewFace = refLoc?.face ?? quickFace;
      const previewX = refLoc?.x ?? placeOffset.x;
      const previewY = refLoc?.y ?? placeOffset.y;
      if (data.kind === 'face_fastener' && virtualPlaceFeature) {
        onPreviewOverlay({
          object: current,
          feature: { ...virtualPlaceFeature, face: previewFace },
          error: Boolean(error || liveFitWarning)
        });
      } else if (data.kind !== 'face_fastener') {
        const bounds = getTimelineBounds(current.timeline);
        const frame = getFaceFrame(bounds, previewFace);
        const w =
          data.kind === 'face_opening'
            ? data.width
            : data.kind === 'face_grid'
              ? Math.max(2, frame.width - 2 * data.border)
              : data.opening_width + 2 * data.overlap;
        const h =
          data.kind === 'face_opening'
            ? data.length
            : data.kind === 'face_grid'
              ? Math.max(2, frame.height - 2 * data.border)
              : data.opening_length + 2 * data.overlap;
        const d =
          data.kind === 'face_grid' || data.kind === 'face_opening'
            ? data.depth
            : data.frame_thickness;
        onPreviewOverlay({
          object: current,
          error: Boolean(error || liveFitWarning),
          feature: {
            id: selectedFeature?.id ?? 'virtual-face-preview',
            enabled: true,
            kind: 'pocket',
            face: previewFace,
            x: data.kind === 'face_grid' ? 0 : previewX,
            y: data.kind === 'face_grid' ? 0 : previewY,
            width: Math.max(1, w),
            length: Math.max(1, h),
            depth: Math.max(0.3, d),
            through: false
          },
          ...(data.kind === 'face_grid'
            ? {
                gridPreview: {
                  pattern: data.pattern,
                  pitch: data.pitch,
                  web: data.web,
                  border: data.border,
                  angle: data.angle,
                  protectX: data.protect_x,
                  protectY: data.protect_y,
                  protectRadius: data.protect_radius
                }
              }
            : data.kind === 'face_opening'
              ? {
                  openingPreview: {
                    width: data.width,
                    length: data.length,
                    border: data.border,
                    through: data.through
                  }
                }
              : data.kind === 'face_hatch'
                ? {
                    hatchPreview: {
                      openingWidth: data.opening_width,
                      openingLength: data.opening_length,
                      overlap: data.overlap,
                      railWall: data.rail_wall,
                      magnet: data.magnet === 'round',
                      magnetDiameter: data.magnet_diameter,
                      isOpen: data.layout === 'open'
                    }
                  }
                : {
                    hatchPreview: {
                      openingWidth: data.opening_width,
                      openingLength: data.opening_length,
                      overlap: data.overlap,
                      railWall: data.rail_wall,
                      isOpen: false
                    }
                  })
        });
      }
    } else {
      onPreviewOverlay(null);
    }
    return () => onPreviewOverlay(null);
  });

  function invalidate() {
    result = null;
    error = '';
    liveApplied = false;
  }

  let draftSig = $derived(
    JSON.stringify({
      host,
      kind: data.kind,
      quickFace,
      px: Number(placeOffset.x.toFixed(2)),
      py: Number(placeOffset.y.toFixed(2)),
      point: point.map((v) => Number(v.toFixed(3))),
      normal: normal.map((v) => Number(v.toFixed(3))),
      direction,
      data
    })
  );

  $effect(() => {
    const sig = draftSig;
    if (!current || !host || busy) return;
    if (sig === lastAutoSig) return;
    if (liveFitWarning) {
      lastAutoSig = sig;
      error = liveFitWarning;
      liveApplied = false;
      return;
    }
    if (autoUpdateTimer) clearTimeout(autoUpdateTimer);
    autoUpdateTimer = setTimeout(() => {
      if (sig !== lastAutoSig && current && !busy) {
        lastAutoSig = sig;
        void generate(false, true);
      }
    }, 320);
    return () => {
      if (autoUpdateTimer) clearTimeout(autoUpdateTimer);
    };
  });

  function setHost(id: string) {
    host = id;
    featureId = '';
    const nextObj = project.cad_objects.find((o) => o.id === id);
    if (nextObj?.timeline && !hit) {
      invalidate();
      // Snap initial point/normal to top face center of the chosen host.
      const frame = getFaceFrame(getTimelineBounds(nextObj.timeline), quickFace);
      point = [
        Number((nextObj.position[0] + frame.origin[0]).toFixed(3)),
        Number((nextObj.position[1] + frame.origin[1]).toFixed(3)),
        Number((nextObj.position[2] + frame.origin[2]).toFixed(3))
      ];
      normal = [...frame.normal];
      direction = quickFace === '+X' || quickFace === '-X' ? 'y' : 'x';
      return;
    }
    invalidate();
  }

  function repickFace() {
    featureId = '';
    onClearFaceHit?.();
    onEnableFaceMode?.();
    invalidate();
  }

  $effect(() => {
    if (hit) {
      host = hit.id;
      featureId = '';
      point = [...hit.point];
      normal = [...hit.normal];
      quickFace = closestAxisFace(hit.normal);
      direction = quickFace === '+X' || quickFace === '-X' ? 'y' : 'x';
      const hitObj = project.cad_objects.find((o) => o.id === hit.id);
      if (hitObj?.timeline) {
        const frame = getFaceFrame(getTimelineBounds(hitObj.timeline), quickFace);
        const rx = hit.point[0] - hitObj.position[0] - frame.origin[0];
        const ry = hit.point[1] - hitObj.position[1] - frame.origin[1];
        const rz = hit.point[2] - hitObj.position[2] - frame.origin[2];
        const u = rx * frame.xDir[0] + ry * frame.xDir[1] + rz * frame.xDir[2];
        const v = rx * frame.yDir[0] + ry * frame.yDir[1] + rz * frame.yDir[2];
        placeOffset = { x: Number(u.toFixed(2)), y: Number(v.toFixed(2)) };
      } else {
        placeOffset = { x: 0, y: 0 };
      }
      invalidate();
    } else if (!host && selectedId && eligibleHosts.some((o) => o.id === selectedId)) {
      setHost(selectedId);
    }
  });

  function selectFeature(id: string) {
    featureId = id;
    const f = existing.find((x) => x.id === id);
    if (
      f &&
      (f.kind === 'face_fastener' ||
        f.kind === 'face_grid' ||
        f.kind === 'face_opening' ||
        f.kind === 'face_hatch' ||
        f.kind === 'face_cartridge')
    ) {
      const { reference, id: _, enabled, label, ...fields } = f;
      data = fields as FaceFields;
    }
    invalidate();
  }

  function selectKind(kind: FaceKind) {
    data = { ...faceDefaults[kind] };
    invalidate();
  }

  function patch(k: string, v: string | number | boolean) {
    data = { ...data, [k]: v } as FaceFields;
    invalidate();
  }

  function changeVector(which: 'point' | 'normal', i: number, v: number) {
    const a = [...(which === 'point' ? point : normal)] as Vec3;
    a[i] = v;
    if (which === 'point') point = a;
    else normal = a;
    invalidate();
  }

  type FieldSpec = [string, string, number, number, number];
  const specs: Record<FaceKind, FieldSpec[]> = {
    face_grid: [
      ['pitch', 'Passo celle (densità)', 2, 100, 0.1],
      ['web', 'Spessore nervature', 0.5, 40, 0.1],
      ['border', 'Cornice minima', 0.5, 100, 0.1],
      ['depth', 'Spessore parete effettivo', 0.5, 50, 0.1],
      ['angle', 'Rotazione pattern (°)', -180, 180, 1],
      ['pitch_right', 'Passo zona destra (0=uniforme)', 0, 100, 0.1],
      ['protect_radius', 'Raggio zona piena (0=off)', 0, 500, 0.1],
      ['protect_x', 'Centro zona piena U', -1000, 1000, 0.1],
      ['protect_y', 'Centro zona piena V', -1000, 1000, 0.1],
      ['seed', 'Seed Voronoi', 0, 2147483647, 1]
    ],
    face_cartridge: [
      ['opening_width', 'Larghezza passaggio', 4, 80, 0.5],
      ['opening_length', 'Altezza passaggio', 4, 80, 0.5],
      ['overlap', 'Sovrapposizione', 2, 15, 0.5],
      ['frame_thickness', 'Spessore telaio', 2, 12, 0.1],
      ['panel_thickness', 'Spessore inserto', 1.5, 8, 0.1],
      ['rail_wall', 'Spessore guida', 1.5, 6, 0.1],
      ['clearance', 'Gioco guida', 0.1, 0.8, 0.05],
      ['pin_diameter', 'Diametro perno', 2, 6, 0.1],
      ['pin_embed', 'Profondità perno', 1, 8, 0.1],
      ['grip_height', 'Presa', 1, 8, 0.1],
      ['mount_diameter', 'Fori montaggio (0 = nessuno)', 0, 6, 0.1],
      ['wall_depth', 'Spessore parete ospite', 1, 80, 0.1],
      ['recess_depth', 'Profondità scasso', 0, 12, 0.1],
      ['recess_clearance', 'Gioco scasso', 0.1, 1, 0.05],
      ['pilot_diameter', 'Diametro pilota', 0.5, 5, 0.1],
      ['pilot_depth', 'Profondità pilota', 0.5, 30, 0.5]
    ],
    face_fastener: [
      ['x', 'Offset U', -1000, 1000, 0.5],
      ['y', 'Offset V', -1000, 1000, 0.5],
      ['diameter', 'Diametro / tra facce', 1, 40, 0.1],
      ['length', 'Lunghezza', 1, 40, 0.1],
      ['depth', 'Profondità', 0.3, 40, 0.1],
      ['clearance', 'Gioco', 0, 1, 0.05],
      ['bore', 'Foro passante', 0.5, 20, 0.1],
      ['backing', 'Materiale minimo', 0.5, 8, 0.1],
      ['boss_diameter', 'Diametro colonnina', 2, 60, 0.1],
      ['boss_height', 'Altezza colonnina', 0, 30, 0.1]
    ],
    face_opening: [
      ['width', 'Larghezza U', 2, 200, 1],
      ['length', 'Lunghezza V', 2, 200, 1],
      ['depth', 'Spessore parete / profondità', 0.5, 100, 0.1],
      ['border', 'Bordo minimo', 0.5, 10, 0.1]
    ],
    face_hatch: [
      ['opening_width', 'Larghezza apertura', 12, 150, 1],
      ['opening_length', 'Lunghezza apertura', 12, 150, 1],
      ['overlap', 'Sovrapposizione', 3, 15, 0.5],
      ['frame_thickness', 'Spessore parete', 2, 12, 0.1],
      ['panel_thickness', 'Spessore pannello', 1.5, 10, 0.1],
      ['rail_wall', 'Parete guida', 1.5, 6, 0.1],
      ['clearance', 'Gioco', 0.1, 1, 0.05],
      ['magnet_diameter', 'Diametro magnete', 2, 12, 0.1],
      ['magnet_thickness', 'Spessore magnete', 0.5, 5, 0.1],
      ['glue_clearance', 'Gioco colla', 0, 0.5, 0.05]
    ]
  };

  async function generate(remove = false, isAuto = false) {
    busy = true;
    result = null;
    error = '';
    try {
      const snapshot = project;
      const oldHost = snapshot.cad_objects.find((o) => o.id === host);
      const oldIds = new Set((oldHost?.timeline?.features ?? []).map((f) => f.id));
      const { kind, ...changes } = data;
      const x_dir =
        direction === 'auto'
          ? null
          : direction === 'x'
            ? [1, 0, 0]
            : direction === 'y'
              ? [0, 1, 0]
              : [0, 0, 1];
      let targetProject = snapshot;
      if (!remove && isAuto && liveCreatedId && !featureId) {
        // Replace previous auto-created feature on face/position change.
        const filteredObjects = snapshot.cad_objects.map((o) =>
          o.id === host && o.timeline
            ? { ...o, timeline: { ...o.timeline, features: o.timeline.features.filter((f) => f.id !== liveCreatedId) } }
            : o
        );
        targetProject = { ...snapshot, cad_objects: filteredObjects };
      }
      const cmd: FaceCommand = remove
        ? { kind: 'face_remove', object_id: host, feature_id: featureId || liveCreatedId }
        : featureId
          ? { kind: 'face_update', object_id: host, feature_id: featureId, changes }
          : { ...data, object_id: host, face: { point, normal, x_dir: x_dir as Vec3 | null } };
      const r = await api.mechanical(targetProject, cmd);
      if (project !== snapshot) throw Error('Progetto modificato: riprova');
      if (remove) {
        onApply(r.objects, r.printable_ids);
        featureId = '';
        liveCreatedId = '';
        liveApplied = false;
        return;
      }
      const newHost = r.objects.find((o) => o.id === host);
      const created = (newHost?.timeline?.features ?? []).find((f) => !oldIds.has(f.id));
      if (created && !featureId) {
        liveCreatedId = created.id;
      }
      onApply(r.objects, r.printable_ids);
      liveApplied = true;
      result = null;
      return;
    } catch (e) {
      error = formatMechanicalError(e);
      liveApplied = false;
    } finally {
      busy = false;
    }
  }

  function apply() {
    if (result && base === project) {
      const r = result;
      result = null;
      onApply(r.objects, r.printable_ids);
      featureId = '';
    }
  }
</script>

<div class="mech-stale-banner" role="status" style={faceMode ? 'background:#18332c;border-color:#41947f;color:#c2f5e7' : ''}>
  <span>
    {#if faceMode}
      Selezione faccia <strong>ATTIVA</strong> · clicca nel 3D
    {:else}
      Selezione faccia disattivata
    {/if}
  </span>
  {#if onEnableFaceMode}
    <button
      type="button"
      class="mini {faceMode ? '' : 'primary'}"
      disabled={busy}
      onclick={repickFace}
    >
      {faceMode ? 'Riseleziona faccia' : 'Attiva clic faccia'}
    </button>
  {/if}
</div>

<p class="muted">
  {#if data.kind === 'face_grid'}
    Clicca una parete piana di spessore uniforme: le celle si aggiornano subito in anteprima 3D.
  {:else if data.kind === 'face_opening'}
    Clicca o trascina la finestra nel 2D per posizionarla con precisione (riquadro arancio = taglio, bordo verde = margine richiesto).
  {:else if data.kind === 'face_hatch' || data.kind === 'face_cartridge'}
    Posiziona il centro del telaio nella vista 2D o clicca una faccia piana nel 3D.
  {:else}
    Posiziona la sede nel 2D (anche simmetrica ×2 / ×4) oppure clicca una faccia piana nel 3D.
  {/if}
</p>

<label>
  Supporto
  <select value={host} disabled={busy} onchange={(e) => setHost(e.currentTarget.value)}>
    <option value="">Seleziona…</option>
    {#each eligibleHosts as o (o.id)}
      <option value={o.id}>{o.name}</option>
    {/each}
  </select>
</label>

{#if existing.length}
  <label>
    Lavorazione esistente
    <select value={featureId} disabled={busy} onchange={(e) => selectFeature(e.currentTarget.value)}>
      <option value="">Nuova lavorazione</option>
      {#each existing as f (f.id)}
        <option value={f.id}>{f.label ?? f.kind} · {f.id.slice(0, 8)}</option>
      {/each}
    </select>
  </label>
{/if}

{#if !featureId}
  {#if !lockedMode}
    <label>
      Tipo
      <select value={data.kind} onchange={(e) => selectKind(e.currentTarget.value as FaceKind)}>
        <option value="face_fastener">Sede magnete / vite / inserto</option>
        <option value="face_grid">Griglia strutturale parametrica</option>
        <option value="face_opening">Apertura rettangolare</option>
        <option value="face_cartridge">Cartuccia intercambiabile su faccia</option>
        <option value="face_hatch">Sportello con guide e fermo</option>
      </select>
    </label>
  {:else if lockedMode === 'hatch'}
    <label>
      Tipo sportello
      <select value={data.kind} onchange={(e) => selectKind(e.currentTarget.value as FaceKind)}>
        <option value="face_hatch">Sportello con guide e fermo</option>
        <option value="face_cartridge">Cartuccia intercambiabile</option>
      </select>
    </label>
  {/if}
  {#if current?.timeline && virtualPlaceFeature}
    <FeatureFacePlacer
      timeline={current.timeline}
      feature={virtualPlaceFeature}
      onPatch={handleVirtualPatch}
    />
  {:else if current?.timeline}
    <div class="row" style="flex-wrap:wrap;gap:4px">
      {#each FEATURE_FACES as opt (opt.id)}
        <button
          type="button"
          class="mini {quickFace === opt.id ? 'primary' : ''}"
          onclick={() => applyQuickFace(opt.id)}
        >
          {opt.label}
        </button>
      {/each}
    </div>
  {/if}
  {#if isDiagonalNormal}
    <div class="mech-stale-banner" role="alert">
      <span>Normale inclinata ({normal.map((v) => Number(v.toFixed(2))).join(', ')}): clicca una faccia per riallinearla.</span>
      <button type="button" class="mini" onclick={() => applyQuickFace(closestAxisFace(normal))}>
        Allinea a {closestAxisFace(normal)}
      </button>
    </div>
  {/if}
  <details style="margin:2px 0">
    <summary class="muted" style="font-size:10.5px;cursor:pointer">Coordinate manuali avanzate</summary>
    <div class="fields" style="margin-top:6px">
      {#each ['X', 'Y', 'Z'] as axis, i}
        <DimensionInput label={'Punto ' + axis} value={point[i]} onChange={(v) => changeVector('point', i, v)} />
      {/each}
      {#each ['X', 'Y', 'Z'] as axis, i}
        <DimensionInput label={'Normale ' + axis} value={normal[i]} step={0.01} onChange={(v) => changeVector('normal', i, v)} />
      {/each}
    </div>
    <label style="margin-top:6px">
      Direzione U nel piano
      <select bind:value={direction} onchange={invalidate}>
        <option value="auto">Automatica</option>
        <option value="x">X globale</option>
        <option value="y">Y globale</option>
        <option value="z">Z globale</option>
      </select>
    </label>
  </details>
{:else if selectedFeature}
  <p class="muted">Riferimento conservato dalla ricetta. Aggiornamento coordinato dei pezzi.</p>
{/if}

{#if data.kind === 'face_fastener'}
  <label>
    Ferramenta
    <select value={data.style} onchange={(e) => patch('style', e.currentTarget.value)}>
      {#each [['magnet_round', 'Magnete cilindrico'], ['magnet_rect', 'Magnete rettangolare'], ['pilot', 'Foro pilota'], ['heat_insert', 'Inserto termico'], ['counterbore', 'Lamatura'], ['nut_trap', 'Tasca dado'], ['countersink', 'Svasatura conica']] as [v, l]}
        <option value={v}>{l}</option>
      {/each}
    </select>
  </label>
{:else if data.kind === 'face_grid'}
  <label>
    Pattern
    <select value={data.pattern} onchange={(e) => patch('pattern', e.currentTarget.value)}>
      <option value="hex">Esagonale</option>
      <option value="square">Quadrato</option>
      <option value="round">Circolare</option>
      <option value="diamond">Romboidale</option>
      <option value="triangle">Triangolare</option>
      <option value="voronoi">Voronoi</option>
    </select>
  </label>
  <p class="muted">
    Densità nominale zona sinistra/uniforme: {((data.pattern === 'triangle' ? 200 : 100) / (data.pitch * data.pitch * (['hex', 'triangle', 'voronoi'].includes(data.pattern) ? Math.sqrt(3) / 2 : 1))).toFixed(2)} celle/cm². Passo destro indipendente e zona piena rispetto al centro del bounding box della faccia. Solo celle intere, facce piane e parete passante. Non verifica resistenza.
  </p>
{:else if data.kind === 'face_opening'}
  <label class="check">
    <input type="checkbox" checked={data.through} onchange={(e) => patch('through', e.currentTarget.checked)} />
    Verifica passaggio oltre lo spessore indicato
  </label>
{:else if data.kind === 'face_cartridge'}
  <label>
    Fermo perno
    <select value={data.pin_lock ?? 'free'} onchange={(e) => patch('pin_lock', e.currentTarget.value)}>
      <option value="free">Perno libero</option>
      <option value="bayonet">Baionetta 90°</option>
      <option value="bayonet_guarded">Baionetta protetta (premi e ruota)</option>
    </select>
  </label>
  {#if data.pin_lock === 'bayonet' || data.pin_lock === 'bayonet_guarded'}
    <DimensionInput label="Sporgenza traversino" min={0.6} max={2} step={0.1} value={data.pin_lug ?? 1} onChange={(v) => patch('pin_lug', v)} />
  {/if}
  {#if data.pin_lock === 'bayonet_guarded'}
    <DimensionInput label="Corsa di sblocco" min={1.2} max={3} step={0.1} value={data.pin_unlock_stroke ?? 1.4} onChange={(v) => patch('pin_unlock_stroke', v)} />
    <p class="muted">Richiede sede più profonda (es. telaio 5,5 mm e sede 4 mm). Non autobloccante.</p>
  {/if}
  <label>
    <input type="checkbox" checked={data.pin_captive ?? false} onchange={(e) => patch('pin_captive', e.currentTarget.checked)} />
    Perno imperdibile con ponte (due viti lunghe)
  </label>
  <label>
    Inserto
    <select value={data.variant} onchange={(e) => patch('variant', e.currentTarget.value)}>
      <option value="blind">Cieco</option>
      <option value="open">Passante</option>
    </select>
  </label>
  <p class="muted">
    Punto = centro passaggio. Ponte imperdibile opzionale: richiede ferramenta reale. Verificare ritenzione fisica, soprattutto su pareti verticali.
  </p>
{:else}
  <label>
    Posa
    <select value={data.layout} onchange={(e) => patch('layout', e.currentTarget.value)}>
      <option value="assembly">Chiusa</option>
      <option value="open">Aperta</option>
    </select>
  </label>
  <label>
    Fermo
    <select value={data.stop} onchange={(e) => patch('stop', e.currentTarget.value)}>
      <option value="screw">Removibile avvitato</option>
      <option value="open">Estraibile</option>
    </select>
  </label>
  <label>
    Magneti
    <select value={data.magnet} onchange={(e) => patch('magnet', e.currentTarget.value)}>
      <option value="round">Sedi cilindriche</option>
      <option value="none">Nessuno</option>
    </select>
  </label>
{/if}

<div class="fields">
  {#each specs[data.kind] as [key, label, min, max, step]}
    <DimensionInput
      {label}
      {min}
      {max}
      {step}
      value={Number((data as unknown as Record<string, unknown>)[key] ?? 0)}
      onChange={(v) => patch(key, v)}
    />
  {/each}
</div>

{#if liveFitWarning && liveFitWarning !== error}
  <div class="mech-inline-error" role="alert">
    <strong>Errore:</strong> {liveFitWarning}
  </div>
{/if}

<div class="row" style="align-items:center">
  <span
    style="font-size:11px;flex:1;padding:4px 8px;border-radius:5px;border:1px solid {error ? '#c95860' : liveApplied ? '#3f9d85' : '#3d5064'};background:{error ? '#3c1b20' : liveApplied ? '#17342c' : '#1b2633'};color:{error ? '#ffc8cd' : liveApplied ? '#c2f7e8' : '#b4c6d8'}"
    role="status"
  >
    {#if busy}
      Aggiornamento in corso…
    {:else if error}
      ✕ Geometria non valida (vedi dettaglio)
    {:else if liveApplied}
      ✓ Applicato live sul pezzo
    {:else}
      Pronto — modifica i parametri per aggiornare live
    {/if}
  </span>
  {#if featureId || liveCreatedId}
    <button disabled={busy} onclick={() => generate(true)}>Rimuovi</button>
  {/if}
</div>

{#if error}
  <div class="mech-inline-error" role="alert">
    <div><strong>Errore:</strong> {error}</div>
    {#if isFaceRefError}
      <div style="margin-top:6px;display:flex;gap:6px;flex-wrap:wrap">
        {#if current?.timeline}
          <button type="button" class="mini" onclick={() => applyQuickFace(quickFace)}>
            Riallinea a faccia {quickFace}
          </button>
        {/if}
        {#if onEnableFaceMode}
          <button type="button" class="mini" onclick={repickFace}>Riseleziona faccia nel 3D</button>
        {/if}
      </div>
    {/if}
  </div>
{/if}

{#if result}
  <PreviewInspector
    {meshes}
    {partLabels}
    title="Anteprima lavorazione su faccia"
    height={260}
    showExplodeSlider={false}
  />
  {#each result.warnings as w}
    <p class="warning">{w}</p>
  {/each}
  <button class="primary" disabled={project !== base} onclick={apply}>Applica modifica</button>
{/if}
