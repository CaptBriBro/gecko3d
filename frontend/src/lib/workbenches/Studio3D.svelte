<script lang="ts">
  import { onMount } from 'svelte';
  import {
    FACE_PICK_TOOLS,
    WIDE_TOOLS,
    appendHolePresetToCadObject,
    appendModifierToCadObject,
    builderToolForRecipe,
    createBooleanHoleForObject,
    createPrimitiveObject,
    duplicateCadObject,
    nextTransparencyOpacity,
    objectHasCoupling,
    preparePartsForScene,
    radToDeg,
    removeCadObjectWithCouplings,
    removeElectronicInstance,
    repairDuplicateCouplings,
    resolveEntityId,
    validateCadCut,
    validateCadPatch,
    validateCadRemove,
    type CameraPreset,
    type ModifierKind,
    type StudioActionId,
    type StudioToggleId,
    type StudioToolId,
    type TransformMode
  } from '$lib/editor/studioMenu';
  import { newBody, newTimeline, type BodyTimeline } from '$lib/models/parametric';
  import type { FaceHit } from '$lib/models/face';
  import type { InterferenceReport } from '$lib/models/interference';
  import type { OrganicAsset } from '$lib/models/organic';
  import { uid, type CadObject, type Component, type Instance, type Mesh, type Project, type Vec3 } from '$lib/models/project';
  import { api, download } from '$lib/services/api';
  import { projectStore } from '$lib/stores/project';
  import { createHistory, pushHistory, redoHistory, undoHistory } from '$lib/editor/studioHistory';
  import {
    explodeGroupObjects,
    getGroupKey,
    isGroupExploded,
    reassembleGroupObjects,
    toggleGroupVisibility
  } from '$lib/editor/groupHelpers';
  import { kitIds, meshBoxes, sceneSurfaces } from '$lib/editor/surfaceSnap';
  import { applyResizeToCadObject, type ResizeFeatureMode, type ResizePayload } from '$lib/editor/inspectorHelpers';
  import LiveCodePanel from '$lib/components/LiveCodePanel.svelte';
  import SceneContextMenu from '$lib/components/SceneContextMenu.svelte';
  import StudioMenuBar from '$lib/components/StudioMenuBar.svelte';
  import StudioQuickBar from '$lib/components/StudioQuickBar.svelte';
  import SceneOutliner from '$lib/components/SceneOutliner.svelte';
  import StudioToolDrawer from '$lib/components/StudioToolDrawer.svelte';
  import Viewport from '$lib/components/Viewport.svelte';
  import { withoutRobotMotors } from '$lib/editor/robotMotion';
  import WorkshopWindow from '../components/terrarium/WorkshopWindow.svelte';
  import { terrariumRecipe, workshop } from '$lib/editor/workshop.svelte';
  import MousePlacer from '../components/scenery/MousePlacer.svelte';
  import RailsBar from '../components/scenery/RailsBar.svelte';
  import { swapGroups } from '$lib/editor/sceneRails';
  import { mousePlacing } from '$lib/editor/mousePlacing.svelte';
  import { followGroup } from '$lib/editor/scenePlacing';
  import FirmwareScene from '$lib/components/firmware/FirmwareScene.svelte';
  import { firmwareRun } from '$lib/editor/firmwareRun.svelte';
  import OrganicViewport from '$lib/components/OrganicViewport.svelte';
  import { MAX_SCENE_OBJECTS, SCENE_FULL } from '$lib/models/limits';
  import { composeGlbTransform, type GlbPlacementView } from '$lib/components/glbScene3d';
  import { placements, placementIdFromViewport, glbViewportId, movePlacement, removePlacement, toggleVisible as toggleGlbVisible } from '$lib/editor/organicPlacements';
  import { placeAsset, dugVersions, switchToVersion } from '$lib/services/organicScene';

  let {
    project,
    status = '',
    projectBusy = false,
    onUpdate,
    onReplaceIfCurrent,
    onSave,
    onNewDemo,
    onSwitchProject,
    onNewBlank,
    onRestoreCopy,
    onRestoreBundle,
    onGuardChange
  }: {
    project: Project;
    status?: string;
    projectBusy?: boolean;
    onUpdate: (p: Project) => void;
    onReplaceIfCurrent: (expected: Project, next: Project) => void;
    onSave: () => Promise<void>;
    onNewDemo: () => Promise<void>;
    onSwitchProject: (id: string) => Promise<boolean>;
    onNewBlank: (name: string) => Promise<boolean>;
    onRestoreCopy: (p: Project, name: string) => Promise<boolean>;
    onRestoreBundle: (file: File, name: string, sha: string) => Promise<boolean>;
    onGuardChange?: (guard: 'none' | 'busy' | 'workflow') => void;
  } = $props();

  let activeTool = $state<StudioToolId>('inspector');
  let transformMode = $state<TransformMode>('translate');
  let moveWholeGroup = $state(true);
  let editingNestGroup = $state<{ groupId: string; recipe: import('$lib/models/mechanical').MechanicalCommand } | null>(null);
  let drawerExpanded = $state(false);
  let showOutliner = $state(true);
  let showInspector = $state(true);
  let showCode = $state(false);
  let expertMode = $state(false);
  let showGrid = $state(true);
  let showAssembly = $state(true);
  let highlightInterferences = $state(true);
  let faceMode = $state(false);
  let faceHit = $state<FaceHit | null>(null);
  import {
    faceLocalToReference,
    getFaceFrame,
    getTimelineBounds,
    isPlacedFeature,
    referenceToFaceLocal
  } from '$lib/editor/facePlacement';
  import type { FeatureOverlayData } from '$lib/components/featureOverlay3d';
  let lastAddedFeatureId = $state('');
  let activeFeatureId = $state('');
  let wizardOverlay = $state<FeatureOverlayData | null>(null);
  let resizeFeatureMode = $state<ResizeFeatureMode>('edge');
  let featureOverlay = $derived.by<FeatureOverlayData | null>(() => {
    if (
      showInspector &&
      (activeTool === 'face-attach' ||
        activeTool === 'face-fastener' ||
        activeTool === 'face-grid' ||
        activeTool === 'face-opening' ||
        activeTool === 'face-hatch' ||
        activeTool === 'face-couple') &&
      wizardOverlay
    ) {
      return wizardOverlay;
    }
    if (!showInspector || activeTool !== 'inspector' || !selectedCadId || !activeFeatureId) return null;
    const obj = project.cad_objects.find((o) => o.id === selectedCadId);
    if (!obj?.timeline) return null;
    const feat = obj.timeline.features.find((f) => f.id === activeFeatureId);
    if (!feat || !feat.enabled) return null;
    if (isPlacedFeature(feat)) return { object: obj, feature: feat };
    if (feat.kind === 'face_joint') {
      const bounds = getTimelineBounds(obj.timeline, feat.id);
      const loc = referenceToFaceLocal(bounds, feat.reference);
      const isRound = ['peg', 'magnet', 'screw'].includes(feat.style);
      const virtualFeat = isRound
        ? feat.role === 'a' && feat.style === 'peg'
          ? { id: feat.id, enabled: true, kind: 'boss' as const, face: loc.face, x: loc.x, y: loc.y, diameter: Math.max(1, feat.diameter), height: Math.max(0.5, feat.depth), mirror_x: Boolean(feat.mirror_x), mirror_y: Boolean(feat.mirror_y) }
          : { id: feat.id, enabled: true, kind: 'hole' as const, face: loc.face, x: loc.x, y: loc.y, diameter: Math.max(1, feat.diameter), depth: Math.max(0.5, feat.depth), through: false, mirror_x: Boolean(feat.mirror_x), mirror_y: Boolean(feat.mirror_y) }
        : { id: feat.id, enabled: true, kind: 'pocket' as const, face: loc.face, x: loc.x, y: loc.y, width: Math.max(1, feat.width), length: Math.max(1, feat.length), depth: Math.max(0.5, feat.depth), through: false, mirror_x: Boolean(feat.mirror_x), mirror_y: Boolean(feat.mirror_y) };
      return {
        object: obj,
        feature: virtualFeat,
        jointPreview: { style: feat.style, role: feat.role, taper: feat.taper, collar: feat.collar, angle: feat.angle }
      };
    }
    if (
      feat.kind === 'face_fastener' ||
      feat.kind === 'face_grid' ||
      feat.kind === 'face_opening' ||
      feat.kind === 'face_hatch' ||
      feat.kind === 'face_cartridge'
    ) {
      const bounds = getTimelineBounds(obj.timeline, feat.id);
      const loc = referenceToFaceLocal(bounds, feat.reference);
      const frame = getFaceFrame(bounds, loc.face);
      if (feat.kind === 'face_fastener') {
        const isRect = feat.style === 'magnet_rect';
        return {
          object: obj,
          feature: isRect
            ? { id: feat.id, enabled: true, kind: 'pocket', face: loc.face, x: feat.x, y: feat.y, width: Math.max(0.5, feat.diameter), length: Math.max(0.5, feat.length), depth: Math.max(0.3, feat.depth), through: false, mirror_x: Boolean(feat.mirror_x), mirror_y: Boolean(feat.mirror_y) }
            : { id: feat.id, enabled: true, kind: 'hole', face: loc.face, x: feat.x, y: feat.y, diameter: Math.max(0.5, feat.diameter), depth: Math.max(0.3, feat.depth), through: false, mirror_x: Boolean(feat.mirror_x), mirror_y: Boolean(feat.mirror_y) }
        };
      }
      const w =
        feat.kind === 'face_opening'
          ? feat.width
          : feat.kind === 'face_grid'
            ? Math.max(2, frame.width - 2 * feat.border)
            : feat.opening_width + 2 * feat.overlap;
      const h =
        feat.kind === 'face_opening'
          ? feat.length
          : feat.kind === 'face_grid'
            ? Math.max(2, frame.height - 2 * feat.border)
            : feat.opening_length + 2 * feat.overlap;
      const d =
        feat.kind === 'face_opening' || feat.kind === 'face_grid'
          ? feat.depth
          : feat.frame_thickness;
      return {
        object: obj,
        feature: {
          id: feat.id,
          enabled: true,
          kind: 'pocket',
          face: loc.face,
          x: loc.x,
          y: loc.y,
          width: Math.max(1, w),
          length: Math.max(1, h),
          depth: Math.max(0.3, d),
          through: false
        },
        ...(feat.kind === 'face_grid'
          ? {
              gridPreview: {
                pattern: feat.pattern,
                pitch: feat.pitch,
                web: feat.web,
                border: feat.border,
                angle: feat.angle,
                protectX: feat.protect_x,
                protectY: feat.protect_y,
                protectRadius: feat.protect_radius
              }
            }
          : feat.kind === 'face_opening'
            ? {
                openingPreview: {
                  width: feat.width,
                  length: feat.length,
                  border: feat.border,
                  through: feat.through
                }
              }
            : feat.kind === 'face_hatch'
              ? {
                  hatchPreview: {
                    openingWidth: feat.opening_width,
                    openingLength: feat.opening_length,
                    overlap: feat.overlap,
                    railWall: feat.rail_wall,
                    magnet: feat.magnet === 'round',
                    magnetDiameter: feat.magnet_diameter,
                    isOpen: feat.layout === 'open'
                  }
                }
              : feat.kind === 'face_cartridge'
                ? {
                    hatchPreview: {
                      openingWidth: feat.opening_width,
                      openingLength: feat.opening_length,
                      overlap: feat.overlap,
                      railWall: feat.rail_wall,
                      isOpen: false
                    }
                  }
                : {})
      };
    }
    return null;
  });
  function handleFeatureMove(objectId: string, featureId: string, x: number, y: number) {
    const obj = project.cad_objects.find((o) => o.id === objectId);
    if (!obj?.timeline) return;
    const tl = obj.timeline;
    const nextTl = {
      ...tl,
      features: tl.features.map((f) => {
        if (f.id !== featureId) return f;
        if (isPlacedFeature(f)) return { ...f, x, y };
        if (f.kind === 'face_joint') {
          const bounds = getTimelineBounds(tl, f.id);
          const loc = referenceToFaceLocal(bounds, f.reference);
          return { ...f, reference: faceLocalToReference(bounds, loc.face, x, y) };
        }
        return f;
      })
    };
    updateTimeline(objectId, nextTl);
  }
  let contextMenu = $state<{ id: string; x: number; y: number } | null>(null);
  let opacities = $state<Record<string, number>>({});
  let hiddenInstanceIds = $state<Set<string>>(new Set());
  let history = $state.raw(createHistory<Project>(40));

  let selectedCadId = $state('');
  let selectedInstanceId = $state('');
  let printIds = $state<string[]>([]);
  /** construction lines, electronics and bought parts (glass, mesh, devices) stay out of the print list */
  const isPrintable = (o: CadObject) => o.type !== 'line' && o.reference_kind !== 'electronics' && !o.manufacturing_reference;
  let cameraPreset = $state<{ view: CameraPreset; nonce: number } | null>(null);

  let meshes = $state.raw<Mesh[]>([]);
  let assemblyMeshes = $state.raw<Mesh[]>([]);
  let assemblyInfo = $state('');
  let interference = $state<InterferenceReport | null>(null);
  let organicAssets = $state<OrganicAsset[]>([]);
  let selectedGlbId = $state('');
  let glbViews = $derived<GlbPlacementView[]>(
    placements(project).flatMap((pl) => {
      const asset = organicAssets.find((a) => a.id === pl.asset_id);
      if (!asset) return [];
      const pid = project.id;
      return [{ id: glbViewportId(pl.id), sha256: asset.sha256, mmPerUnit: asset.mm_per_unit, location: pl.location, rotation: pl.rotation, visible: pl.visible, load: () => api.organicDownload(pid, asset.id) }];
    })
  );
  let lastGlbRefresh = '';
  $effect(() => {
    const missing = placements(project).filter((pl) => !organicAssets.some((a) => a.id === pl.asset_id)).map((pl) => pl.asset_id).join(',');
    if (missing && missing !== lastGlbRefresh) { lastGlbRefresh = missing; refreshOrganicList(); }
  });
  let previewOrganic = $state<{ asset: OrganicAsset; blob: Blob } | null>(null);

  let busy = $state(false);
  let error = $state('');
  let info = $state('');
  let guard = $state<'none' | 'busy' | 'workflow'>('none');
  let dirtyDraft = $state(false);
  let homeEpoch = $state(0);

  let meshTicket = 0;
  let meshLoading = $state(false);
  let pendingFitAfterMesh = false;
  let lastGeoSig = '';
  let assemblyTicket = 0;
  let organicTicket = 0;
  let prevProjectId = '';

  let hitIds = $derived(new Set((interference?.issues ?? []).filter((i) => i.status === 'intersection').flatMap((i) => [i.first, i.second])));
  let visibleMeshes = $derived(
    showAssembly && assemblyMeshes.length
      ? [...meshes.filter((m) => !assemblyMeshes.some((a) => a.id === m.id) && !project.cad_objects.some((o) => o.id === m.id && o.reference_kind === 'electronics')), ...assemblyMeshes]
      : meshes
  );
  let snapKitIds = $derived(kitIds(project.cad_objects));
  let snapSurfaces = $derived(snapKitIds.size ? sceneSurfaces(project.cad_objects, meshBoxes(visibleMeshes)) : []);
  let seeThrough = $derived(new Map(project.cad_objects.flatMap((o) => (o.see_through ? [[o.id, o.see_through] as const] : []))));
  let hiddenCadIds = $derived(new Set(project.cad_objects.filter((o) => !o.visible).map((o) => o.id)));
  let viewMeshes = $derived(
    visibleMeshes
      .filter((m) => {
        const baseId = resolveEntityId(m.id);
        return !hiddenCadIds.has(baseId) && !hiddenInstanceIds.has(baseId);
      })
      .map((m) => {
        const baseId = resolveEntityId(m.id);
        const op = opacities[baseId] ?? seeThrough.get(baseId) ?? 1;
        const colored = highlightInterferences && hitIds.has(m.id) ? { ...m, color: '#df6e65' } : m;
        return op < 0.99 ? { ...colored, opacity: op } : colored;
      })
  );
  let selectedViewportId = $derived(selectedCadId || selectedInstanceId || (selectedGlbId ? glbViewportId(selectedGlbId) : ''));
  let isWide = $derived(WIDE_TOOLS.has(activeTool));
  let toggles = $derived<Record<StudioToggleId, boolean>>({
    'face-mode': faceMode,
    'show-assembly': showAssembly,
    'highlight-interferences': highlightInterferences,
    'show-grid': showGrid,
    'show-outliner': showOutliner,
    'show-inspector': showInspector,
    'show-code': showCode
  });
  let selectedCad = $derived(project.cad_objects.find((o) => o.id === selectedCadId));
  let selectedInst = $derived(project.instances.find((i) => i.id === selectedInstanceId));
  let hasSpatialPoses = $derived(Object.keys(project.package_poses ?? {}).length > 0);
  let canTransformSelected = $derived(selectedGlbId ? true :
    selectedCad
      ? !selectedCad.coupling_pin && !selectedCad.face_part_recipe
      : selectedInst
        ? !hasSpatialPoses && !selectedInst.placement_locked
        : false
  );
  let transformLimits = $derived(
    selectedGlbId
      ? { translateZ: true, rotateXY: true, scale: false }
      : selectedInst && !selectedCad
      ? { translateZ: false, rotateXY: false, scale: false }
      : { translateZ: true, rotateXY: true, scale: true }
  );
  let selectedLabel = $derived(selectedCad?.name ?? selectedInst?.label ?? '');

  $effect(() => {
    const eff: 'none' | 'busy' | 'workflow' = busy || guard === 'busy' ? 'busy' : dirtyDraft || guard === 'workflow' ? 'workflow' : 'none';
    onGuardChange?.(eff);
  });

  $effect(() => {
    const pid = project.id;
    if (pid === prevProjectId) return;
    prevProjectId = pid;
    selectedCadId = '';
    selectedInstanceId = '';
    faceHit = null;
    previewOrganic = null;
    dirtyDraft = false;
    guard = 'none';
    error = '';
    info = '';
    lastAddedFeatureId = '';
    contextMenu = null;
    opacities = {};
    hiddenInstanceIds = new Set();
    history = createHistory<Project>(40);
    const repaired = repairDuplicateCouplings(project.cad_objects);
    const baseObjects = repaired.repairedCount ? repaired.objects : project.cad_objects;
    printIds = baseObjects.filter((o) => o.visible && isPrintable(o)).map((o) => o.id);
    if (repaired.repairedCount) {
      info = `Riparate ${repaired.repairedCount} giunzioni faccia-faccia duplicate/orfane.`;
      onUpdate({ ...project, cad_objects: baseObjects });
    }
    refreshOrganicList();
  });

  $effect(() => {
    const objects = project.cad_objects;
    if (!objects.length) {
      meshTicket++;
      meshes = [];
      meshLoading = false;
      interference = null;
      lastGeoSig = '';
      return;
    }
    const geoSig = JSON.stringify(
      objects.map((o) => ({
        id: o.id,
        type: o.type,
        params: o.params,
        position: o.position,
        rotation: o.rotation,
        scale: o.scale,
        cuts: o.cuts,
        timeline: o.timeline,
        visible: o.visible && !meshes.some((m) => m.id === o.id) ? 1 : 0
      }))
    );
    if (geoSig === lastGeoSig) return;
    lastGeoSig = geoSig;
    const t = ++meshTicket;
    meshLoading = true;
    interference = null;
    api.mesh(objects).then((r) => {
      if (t === meshTicket) {
        meshes = r.meshes;
        error = r.errors.join('\n');
        interference = r.interference ?? null;
        meshLoading = false;
        if (pendingFitAfterMesh && r.meshes.length) {
          pendingFitAfterMesh = false;
          triggerCamera('fit');
        }
      }
    }).catch((e) => {
      if (t === meshTicket) {
        error = String(e);
        meshLoading = false;
      }
    });
  });

  $effect(() => {
    const active = showAssembly;
    const snapshot = project;
    const t = ++assemblyTicket;
    if (!active) {
      assemblyMeshes = [];
      assemblyInfo = '';
      return;
    }
    const timer = setTimeout(() => {
      api.assembly(withoutRobotMotors(snapshot)).then((r) => {
        if (t === assemblyTicket) {
          assemblyMeshes = r.meshes;
          assemblyInfo = r.warnings.join(' · ');
        }
      }).catch((e) => {
        if (t === assemblyTicket) {
          assemblyMeshes = [];
          assemblyInfo = String(e);
        }
      });
    }, 300);
    return () => {
      clearTimeout(timer);
      assemblyTicket++;
    };
  });

  function canLeaveTool(): boolean {
    if (projectBusy || projectStore.busy || busy || guard === 'busy') {
      error = 'Completa l’operazione in corso prima di cambiare strumento.';
      return false;
    }
    if (dirtyDraft || guard === 'workflow') {
      return window.confirm(
        'Hai modifiche non salvate nello strumento aperto. Vuoi cambiare strumento?'
      );
    }
    return true;
  }

  function openTool(tool: StudioToolId, keepEditingGroup = false) {
    if (tool === activeTool && showInspector && !keepEditingGroup) return;
    if (!canLeaveTool()) return;
    error = '';
    dirtyDraft = false;
    guard = 'none';
    if (!keepEditingGroup) editingNestGroup = null;
    activeTool = tool;
    showInspector = true;
    drawerExpanded = false;
    if (FACE_PICK_TOOLS.has(tool)) {
      faceMode = true;
      previewOrganic = null;
    }
  }

  function handleEditGroup(groupKey: string) {
    const members = project.cad_objects.filter((o) => getGroupKey(o) === groupKey);
    const first = members.find((o) => o.mechanical_recipe);
    const recipe = first?.mechanical_recipe as import('$lib/models/mechanical').MechanicalCommand | undefined;
    const toolId = builderToolForRecipe(recipe);
    if (!recipe || !toolId) return;
    editingNestGroup = { groupId: groupKey, recipe: structuredClone($state.snapshot(recipe)) };
    openTool(toolId, true);
  }

  function handleCloseDrawer() {
    if (activeTool === 'inspector') {
      showInspector = false;
      return;
    }
    openTool('inspector');
  }

  function mutateProject(next: Project) {
    const repaired = repairDuplicateCouplings(next.cad_objects);
    const safeNext = repaired.repairedCount ? { ...next, cad_objects: repaired.objects } : next;
    history = pushHistory(history, $state.snapshot(project) as Project);
    onUpdate(safeNext);
    if (repaired.repairedCount) {
      info = `Riparate ${repaired.repairedCount} giunzioni faccia-faccia duplicate/orfane.`;
    }
  }

  function handleUndo() {
    const res = undoHistory(history, $state.snapshot(project) as Project);
    if (!res.value) return;
    history = res.history;
    const restored: Project = { ...res.value, revision: project.revision };
    if (selectedCadId && !restored.cad_objects.some((o) => o.id === selectedCadId)) selectedCadId = '';
    if (selectedInstanceId && !restored.instances.some((i) => i.id === selectedInstanceId)) selectedInstanceId = '';
    onUpdate(restored);
    info = 'Modifica annullata.';
    error = '';
  }

  function handleRedo() {
    const res = redoHistory(history, $state.snapshot(project) as Project);
    if (!res.value) return;
    history = res.history;
    const restored: Project = { ...res.value, revision: project.revision };
    if (selectedCadId && !restored.cad_objects.some((o) => o.id === selectedCadId)) selectedCadId = '';
    if (selectedInstanceId && !restored.instances.some((i) => i.id === selectedInstanceId)) selectedInstanceId = '';
    onUpdate(restored);
    info = 'Modifica ripetuta.';
    error = '';
  }

  function commitObjects(objects: CadObject[]) {
    mutateProject({ ...project, cad_objects: objects });
  }

  function addCadObject(o: CadObject) {
    previewOrganic = null;
    commitObjects([...project.cad_objects, o]);
    selectedCadId = o.id;
    selectedInstanceId = '';
    printIds = [...new Set([...printIds, o.id])];
  }

  function applyWithIds(objects: CadObject[], ids: string[]) {
    commitObjects(objects);
    printIds = ids;
    selectedCadId = ids[0] ?? '';
    selectedInstanceId = '';
  }

  function patchCad(id: string, patch: Partial<CadObject>) {
    const obj = project.cad_objects.find((o) => o.id === id);
    const blocked = validateCadPatch(obj, patch);
    if (blocked) {
      error = blocked;
      return;
    }
    error = '';
    commitObjects(project.cad_objects.map((o) => (o.id === id ? { ...o, ...patch } : o)));
  }

  function patchInstance(id: string, patch: Partial<Instance>) {
    mutateProject({
      ...project,
      instances: project.instances.map((i) => (i.id === id ? { ...i, ...patch } : i))
    });
  }

  function toggleVisible(id: string) {
    const obj = project.cad_objects.find((o) => o.id === id);
    if (!obj) return;
    patchCad(id, { visible: !obj.visible });
  }

  function setOpacity(id: string, value: number) {
    const clamped = Math.min(1, Math.max(0.1, value));
    if (clamped >= 0.99) {
      const next = { ...opacities };
      delete next[id];
      opacities = next;
    } else {
      opacities = { ...opacities, [id]: clamped };
    }
  }

  function toggleTransparent(id: string) {
    setOpacity(id, nextTransparencyOpacity(opacities[id]));
  }

  function toggleInstanceVisible(id: string) {
    const next = new Set(hiddenInstanceIds);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    hiddenInstanceIds = next;
  }

  function showAllHidden() {
    const cutIds = new Set(project.cad_objects.flatMap((o) => o.cuts ?? []));
    const hasCadHidden = project.cad_objects.some((o) => !o.visible && !cutIds.has(o.id));
    if (hasCadHidden) {
      commitObjects(
        project.cad_objects.map((o) => (!o.visible && !cutIds.has(o.id) ? { ...o, visible: true } : o))
      );
    }
    if (hiddenInstanceIds.size) hiddenInstanceIds = new Set();
    info = 'Tutti gli oggetti nascosti sono ora visibili.';
  }

  function togglePrint(id: string) {
    printIds = printIds.includes(id) ? printIds.filter((x) => x !== id) : [...printIds, id];
  }

  function removeCad(id: string) {
    const target = project.cad_objects.find((o) => o.id === id);
    if (!target) return;
    if (objectHasCoupling(target)) {
      const ok = window.confirm(
        `«${target.name}» fa parte di una giunzione faccia-faccia. Vuoi eliminarlo e scollegare automaticamente la giunzione sul pezzo collegato?`
      );
      if (!ok) return;
      error = '';
      const res = removeCadObjectWithCouplings(project.cad_objects, id);
      commitObjects(res.objects);
      const validIds = new Set(res.objects.map((o) => o.id));
      printIds = printIds.filter((x) => validIds.has(x));
      if (selectedCadId && !validIds.has(selectedCadId)) selectedCadId = '';
      info = res.unlinkedCount
        ? `Eliminato «${target.name}» e scollegata la giunzione collegata.`
        : `Eliminato «${target.name}».`;
      return;
    }
    const blocked = validateCadRemove(project.cad_objects, id);
    if (blocked) {
      error = blocked;
      return;
    }
    error = '';
    commitObjects(
      project.cad_objects
        .filter((o) => o.id !== id)
        .map((o) => ({ ...o, cuts: o.cuts.filter((c) => c !== id) }))
    );
    printIds = printIds.filter((x) => x !== id);
    if (selectedCadId === id) selectedCadId = '';
  }

  function cutCad(targetId: string, cutterId: string) {
    const blocked = validateCadCut(project.cad_objects, targetId, cutterId);
    if (blocked) {
      error = blocked;
      return;
    }
    error = '';
    commitObjects(
      project.cad_objects.map((o) =>
        o.id === targetId
          ? { ...o, cuts: [...new Set([...o.cuts, cutterId])] }
          : o.id === cutterId
            ? { ...o, visible: false }
            : o
      )
    );
  }

  async function updateTimeline(id: string, timeline: BodyTimeline) {
    const before = project.cad_objects.find((o) => o.id === id)?.timeline?.profile;
    const after = timeline.profile;
    if (after.kind === 'mixed' && JSON.stringify(before) !== JSON.stringify(after)) {
      if (busy) return;
      busy = true;
      const snapshot = project;
      try {
        const r = await api.mechanical(snapshot, {
          kind: 'mixed_sketch_update',
          object_id: id,
          profile: after
        });
        if (project !== snapshot) throw Error('Progetto cambiato: ripetere la modifica.');
        commitObjects(r.objects);
        info = r.warnings.join(' ');
        error = '';
      } catch (e) {
        error = String(e);
      } finally {
        busy = false;
      }
    } else if (before?.kind === 'mixed' && after.kind !== 'mixed') {
      error = 'Conversione da profilo misto non supportata: crea un nuovo corpo.';
    } else if (
      before?.kind === 'polygon' &&
      after.kind === 'polygon' &&
      JSON.stringify(before.constraints ?? []) !== JSON.stringify(after.constraints ?? [])
    ) {
      if (busy) return;
      busy = true;
      const snapshot = project;
      try {
        const r = await api.mechanical(snapshot, {
          kind: 'sketch_update',
          object_id: id,
          constraints: after.constraints ?? []
        });
        if (project !== snapshot) throw Error('Progetto cambiato: ripetere la modifica.');
        commitObjects(r.objects);
        info = r.warnings.join(' ');
        error = '';
      } catch (e) {
        error = String(e);
      } finally {
        busy = false;
      }
    } else {
      patchCad(id, { timeline });
    }
  }

  function createParametric() {
    addCadObject(newBody(newTimeline()));
    openTool('timeline');
  }

  async function generateEnclosure() {
    if (busy) return;
    busy = true;
    error = '';
    try {
      const snapshot = project;
      const r = await api.enclosure(snapshot);
      if (project !== snapshot) {
        throw Error('Il progetto è cambiato durante il calcolo: ripeti la generazione.');
      }
      const retained = project.cad_objects.filter((o) => o.generated_group !== 'enclosure');
      const removed = new Set(
        project.cad_objects.filter((o) => o.generated_group === 'enclosure').map((o) => o.id)
      );
      if (retained.length + r.objects.length > MAX_SCENE_OBJECTS) throw Error(SCENE_FULL);
      commitObjects([...retained, ...r.objects]);
      printIds = [
        ...new Set([...printIds.filter((id) => !removed.has(id)), ...r.printable_ids])
      ];
      selectedCadId = r.objects[0]?.id ?? '';
      selectedInstanceId = '';
      previewOrganic = null;
      info = 'Dimensioni assemblate: ' + r.dimensions_mm.join(' × ') + ' mm. ' + r.warnings.join(' ');
    } catch (e) {
      error = String(e);
    } finally {
      busy = false;
    }
  }

  async function exportFile(format: 'stl' | 'step', ids = printIds, name = 'forma') {
    if (!ids.length) return;
    try {
      download(await api.export(project.cad_objects, ids, format, project), `${name}.${format}`);
      info = `File ${name}.${format} esportato.`;
      error = '';
    } catch (e) {
      error = String(e);
    }
  }

  function triggerCamera(view: CameraPreset) {
    previewOrganic = null;
    cameraPreset = { view, nonce: (cameraPreset?.nonce ?? 0) + 1 };
  }

  function handleAction(id: StudioActionId) {
    if (id === 'save') void onSave();
    else if (id === 'new-demo') void onNewDemo();
    else if (id === 'export-stl') void exportFile('stl');
    else if (id === 'export-step') void exportFile('step');
    else if (id === 'add-box') addCadObject(createPrimitiveObject('box', uid()));
    else if (id === 'add-cylinder') addCadObject(createPrimitiveObject('cylinder', uid()));
    else if (id === 'add-sphere') addCadObject(createPrimitiveObject('sphere', uid()));
    else if (id === 'add-cone') addCadObject(createPrimitiveObject('cone', uid()));
    else if (id === 'add-tube') {
      const tube = newBody({
        profile: { kind: 'circle', x: 0, y: 0, radius: 6 },
        height: 30,
        features: [
          { id: uid(), enabled: true, kind: 'hole', face: '+Z', x: 0, y: 0, diameter: 8, through: true, depth: 30 }
        ]
      });
      tube.name = 'Tubo cavo';
      addCadObject(tube);
      activeTool = 'inspector';
      showInspector = true;
    }
    else if (id === 'add-parametric') createParametric();
    else if (id === 'generate-enclosure') void generateEnclosure();
    else if (id === 'cut-list') { if (!workshop.showScene(project.cad_objects, selectedCad)) error = 'Nella scena non c’è ancora un terrario: componilo e aggiungilo, poi la distinta si apre da qui.'; }
    else if (id === 'view-fit') triggerCamera('fit');
    else if (id === 'view-iso') triggerCamera('iso');
    else if (id === 'view-top') triggerCamera('top');
    else if (id === 'view-front') triggerCamera('front');
    else if (id === 'view-right') triggerCamera('right');
  }

  function handleToggle(id: StudioToggleId) {
    if (id === 'face-mode') faceMode = !faceMode;
    else if (id === 'show-assembly') showAssembly = !showAssembly;
    else if (id === 'highlight-interferences') highlightInterferences = !highlightInterferences;
    else if (id === 'show-grid') showGrid = !showGrid;
    else if (id === 'show-outliner') showOutliner = !showOutliner;
    else if (id === 'show-inspector') showInspector = !showInspector;
    else if (id === 'show-code') showCode = !showCode;
  }

  function handleViewportSelect(rawId: string) {
    if (!rawId) {
      selectedCadId = '';
      selectedInstanceId = '';
      selectedGlbId = '';
      return;
    }
    const glbId = placementIdFromViewport(rawId);
    if (glbId) {
      selectedGlbId = glbId;
      selectedCadId = '';
      selectedInstanceId = '';
      return;
    }
    selectedGlbId = '';
    const id = resolveEntityId(rawId);
    if (project.cad_objects.some((o) => o.id === id)) {
      selectedCadId = id;
      selectedInstanceId = '';
      if (activeTool === 'timeline') activeTool = 'inspector';
      showInspector = true;
    } else if (project.instances.some((i) => i.id === id)) {
      selectedInstanceId = id;
      selectedCadId = '';
      if (activeTool === 'timeline') activeTool = 'inspector';
      showInspector = true;
    }
  }

  function handleTransformEnd(payload: { id: string; mode: 'translate' | 'rotate' | 'scale'; translate: Vec3; rotateRad: Vec3; scale: Vec3; pivot?: Vec3 }) {
    const glbId = placementIdFromViewport(payload.id);
    if (glbId) {
      const pl = placements(project).find((p) => p.id === glbId);
      if (!pl || payload.mode === 'scale') return;
      const next = composeGlbTransform(pl.location, pl.rotation, payload.pivot ?? pl.location, payload.translate, payload.mode === 'rotate' ? payload.rotateRad : [0, 0, 0]);
      try { mutateProject(movePlacement(project, glbId, next.location, next.rotation)); error = ''; } catch (e) { error = String(e); }
      return;
    }
    const id = resolveEntityId(payload.id);
    const cad = project.cad_objects.find((o) => o.id === id);
    if (cad) {
      const gKey = moveWholeGroup ? getGroupKey(cad) : null;
      const groupMembers = gKey ? project.cad_objects.filter((o) => getGroupKey(o) === gKey) : [];
      if (payload.mode === 'translate' && gKey && groupMembers.length >= 2) {
        const [dx, dy, dz] = payload.translate;
        commitObjects(
          project.cad_objects.map((o) => {
            if (getGroupKey(o) !== gKey) return o;
            const nextPos: Vec3 = [o.position[0] + dx, o.position[1] + dy, o.position[2] + dz];
            const nextPose = o.assembly_pose
              ? {
                  ...o.assembly_pose,
                  position: [
                    o.assembly_pose.position[0] + dx,
                    o.assembly_pose.position[1] + dy,
                    o.assembly_pose.position[2] + dz
                  ] as Vec3
                }
              : undefined;
            return nextPose ? { ...o, position: nextPos, assembly_pose: nextPose } : { ...o, position: nextPos };
          })
        );
        return;
      }
      if (payload.mode === 'translate') {
        patchCad(id, { position: [cad.position[0] + payload.translate[0], cad.position[1] + payload.translate[1], cad.position[2] + payload.translate[2]] });
      } else if (payload.mode === 'rotate') {
        patchCad(id, { rotation: [cad.rotation[0] + payload.rotateRad[0], cad.rotation[1] + payload.rotateRad[1], cad.rotation[2] + payload.rotateRad[2]] });
      } else {
        patchCad(id, {
          scale: [
            Math.max(0.05, cad.scale[0] * payload.scale[0]),
            Math.max(0.05, cad.scale[1] * payload.scale[1]),
            Math.max(0.05, cad.scale[2] * payload.scale[2])
          ]
        });
      }
      return;
    }
    const inst = project.instances.find((i) => i.id === id);
    if (inst && !hasSpatialPoses && !inst.placement_locked) {
      if (payload.mode === 'translate') {
        patchInstance(id, {
          x: Math.round((inst.x + payload.translate[0]) * 2) / 2,
          y: Math.round((inst.y + payload.translate[1]) * 2) / 2
        });
      } else if (payload.mode === 'rotate') {
        const deltaDeg = Math.round(radToDeg(payload.rotateRad[2]) / 90) * 90;
        if (deltaDeg !== 0) {
          const next = (((inst.rotation + deltaDeg) % 360) + 360) % 360 as Instance['rotation'];
          patchInstance(id, { rotation: next });
        }
      }
    }
  }

  function handleResizeEnd(payload: ResizePayload) {
    const id = resolveEntityId(payload.id);
    const cad = project.cad_objects.find((o) => o.id === id);
    if (!cad) return;
    const msg = validateCadPatch(cad, { position: cad.position, scale: cad.scale, params: cad.params });
    if (msg) { error = msg; return; }
    const updated = applyResizeToCadObject(cad, payload, resizeFeatureMode);
    error = '';
    commitObjects(project.cad_objects.map((o) => (o.id === id ? updated : o)));
    const axisName = payload.axis === 0 ? 'X' : payload.axis === 1 ? 'Y' : 'Z';
    const nextSize = Math.max(0.5, payload.sizeBeforeMm + payload.deltaMm);
    const modeNote = resizeFeatureMode === 'edge' ? ' (fori/tasche seguono i bordi)' : resizeFeatureMode === 'proportional' ? ' (fori/tasche scalati %)' : '';
    info = `Ridimensionato lungo ${axisName}: ${nextSize.toFixed(1)} mm${modeNote}.`;
  }

  function handlePatchComponent(componentId: string, patch: Partial<Component>) {
    mutateProject({
      ...project,
      components: project.components.map((c) => (c.id === componentId ? { ...c, ...patch } : c))
    });
  }

  function handleRemoveInstance(instanceId: string) {
    mutateProject(removeElectronicInstance(project, instanceId));
    if (selectedInstanceId === instanceId) selectedInstanceId = '';
    info = 'Componente eliminato.';
    error = '';
  }

  function handleDeleteSelected() {
    if (selectedCadId) removeCad(selectedCadId);
    else if (selectedInstanceId) handleRemoveInstance(selectedInstanceId);
    else if (selectedGlbId) handleRemoveGlb(selectedGlbId);
  }

  function handleAddModifier(cadId: string, kind: ModifierKind) {
    const obj = project.cad_objects.find((o) => o.id === cadId);
    if (!obj) return;
    const res = appendModifierToCadObject(obj, kind);
    if ('error' in res) { error = res.error; return; }
    error = '';
    lastAddedFeatureId = res.featureId;
    commitObjects(project.cad_objects.map((o) => (o.id === cadId ? res.object : o)));
    selectedCadId = cadId;
    info = 'Modificatore aggiunto.';
  }

  function handleAddPresetHole(cadId: string, diameter: number) {
    const obj = project.cad_objects.find((o) => o.id === cadId);
    if (!obj) return;
    const res = appendHolePresetToCadObject(obj, diameter);
    if ('error' in res) { error = res.error; return; }
    error = '';
    lastAddedFeatureId = res.featureId;
    commitObjects(project.cad_objects.map((o) => (o.id === cadId ? res.object : o)));
    selectedCadId = cadId;
    info = `Foro Ø ${diameter} mm aggiunto.`;
  }

  function handleAddBooleanHole(cadId: string) {
    const obj = project.cad_objects.find((o) => o.id === cadId);
    if (!obj) return;
    const hole = createBooleanHoleForObject(obj, uid());
    const updated = project.cad_objects.map((o) => (o.id === cadId ? { ...o, cuts: [...o.cuts, hole.id] } : o));
    commitObjects([...updated, hole]);
    info = 'Foro booleano aggiunto (modifica raggio/posizione selezionando il foro nell’albero Scena).';
    error = '';
  }

  const CLIPBOARD_KEY = 'forma:clipboard:cad:v1';
  let copiedCad = $state.raw<CadObject | null>(null);
  let pasteCount = 0;

  function handleDuplicateCad(cadId: string) {
    const obj = project.cad_objects.find((o) => o.id === cadId);
    if (!obj) return;
    if (project.cad_objects.length >= MAX_SCENE_OBJECTS) {
      error = SCENE_FULL;
      return;
    }
    addCadObject(duplicateCadObject(obj, uid()));
    info = `Duplicato «${obj.name}».`;
    error = '';
  }

  function handleCopySelected() {
    if (!selectedCadId) return;
    const obj = project.cad_objects.find((o) => o.id === selectedCadId);
    if (!obj) return;
    const snapshot: CadObject = JSON.parse(JSON.stringify(obj));
    copiedCad = snapshot;
    pasteCount = 0;
    try {
      localStorage.setItem(CLIPBOARD_KEY, JSON.stringify(snapshot));
    } catch {
      // Clipboard mirror in localStorage is optional.
    }
    info = `Copiato «${obj.name}» (premi Ctrl/Cmd+V per incollare).`;
    error = '';
  }

  function handlePasteCad() {
    let source = copiedCad;
    if (!source) {
      try {
        const raw = localStorage.getItem(CLIPBOARD_KEY);
        if (raw) source = JSON.parse(raw) as CadObject;
      } catch {
        source = null;
      }
    }
    if (!source) {
      info = 'Nessun pezzo copiato. Seleziona un pezzo e premi Ctrl/Cmd+C.';
      return;
    }
    if (project.cad_objects.length >= MAX_SCENE_OBJECTS) {
      error = SCENE_FULL;
      return;
    }
    pasteCount += 1;
    const pasted = duplicateCadObject(source, uid(), pasteCount * 10);
    addCadObject(pasted);
    info = `Incollato «${pasted.name}».`;
    error = '';
  }

  function handleToggleExplodeGroup(groupId: string) {
    const members = project.cad_objects.filter((o) => getGroupKey(o) === groupId);
    if (members.length < 2) return;
    const exploded = isGroupExploded(members);
    commitObjects(exploded ? reassembleGroupObjects(project.cad_objects, groupId) : explodeGroupObjects(project.cad_objects, groupId));
    info = exploded ? 'Gruppo ricomposto nella posa assemblata.' : 'Gruppo esploso: seleziona le singole parti o premi Ricomponi.';
  }

  function handleToggleGroupVisible(groupId: string) {
    commitObjects(toggleGroupVisibility(project.cad_objects, groupId));
  }

  function handleRemoveGroup(groupId: string) {
    const members = project.cad_objects.filter((o) => getGroupKey(o) === groupId);
    if (!members.length) return;
    if (!confirm(`Eliminare tutto il gruppo (${members.length} pezzi)?`)) return;
    const ids = new Set(members.map((m) => m.id));
    commitObjects(project.cad_objects.filter((o) => !ids.has(o.id)).map((o) => ({ ...o, cuts: (o.cuts ?? []).filter((c) => !ids.has(c)) })));
    printIds = printIds.filter((x) => !ids.has(x));
    if (ids.has(selectedCadId)) selectedCadId = '';
  }

  function handleAddPartsToScene(parts: CadObject[], replaceGroupId?: string | null) {
    if (replaceGroupId) {
      const oldMembers = project.cad_objects.filter((o) => getGroupKey(o) === replaceGroupId);
      if (oldMembers.length) {
        const rawGroupUuid = oldMembers[0].mechanical_group ?? replaceGroupId.replace(/^mech:/, '');
        const oldBody = oldMembers.find((o) => o.mechanical_role === 'body') ?? oldMembers[0];
        // recipe_position never follows the group (assembly_pose does): it tells how far the group was moved
        const from = oldBody.recipe_position ?? oldBody.assembly_pose?.position ?? [0, 0, 0];
        const offsetX = oldBody.position[0] - from[0];
        const offsetY = oldBody.position[1] - from[1];
        const offsetZ = oldBody.position[2] - from[2];
        const oldIds = new Set(oldMembers.map((m) => m.id));
        const recipe = (o: CadObject) => o.mechanical_recipe as { kind?: string; layout?: string } | undefined;
        // scenery laid with the mouse is also turned: the new shape keeps the turn
        const turned = recipe(parts[0])?.kind === 'scenery' && recipe(parts[0])?.layout === 'assembly' && recipe(oldMembers[0])?.layout === 'assembly';
        const shiftedParts = turned ? followGroup(parts, oldMembers[0]).map((p) => ({ ...p, id: uid(), mechanical_group: rawGroupUuid })) : parts.map((p) => ({
          ...p,
          id: uid(),
          mechanical_group: rawGroupUuid,
          position: [p.position[0] + offsetX, p.position[1] + offsetY, p.position[2] + offsetZ] as Vec3,
          assembly_pose: p.assembly_pose
            ? {
                ...p.assembly_pose,
                position: [
                  p.assembly_pose.position[0] + offsetX,
                  p.assembly_pose.position[1] + offsetY,
                  p.assembly_pose.position[2] + offsetZ
                ] as Vec3
              }
            : p.assembly_pose
        }));
        const remaining = project.cad_objects.filter((o) => !oldIds.has(o.id));
        const newIds = shiftedParts.map((p) => p.id);
        error = '';
        commitObjects([...remaining, ...shiftedParts]);
        printIds = [...new Set([...printIds.filter((x) => !oldIds.has(x)), ...shiftedParts.filter(isPrintable).map((p) => p.id)])];
        selectedCadId = newIds[0] ?? '';
        selectedInstanceId = '';
        editingNestGroup = null;
        previewOrganic = null;
        dirtyDraft = false;
        guard = 'none';
        activeTool = 'inspector';
        drawerExpanded = false;
        showInspector = true;
        info = `${groupKindLabel((parts[0]?.mechanical_recipe as { kind?: string } | undefined)?.kind)} aggiornato (${newIds.length} pezzi).`;
        return;
      }
    }
    const res = preparePartsForScene(project.cad_objects, parts, uid);
    if ('error' in res) { error = res.error; return; }
    error = '';
    commitObjects(res.objects);
    const added = new Set(res.addedIds);
    printIds = [...new Set([...printIds, ...res.objects.filter((o) => added.has(o.id) && isPrintable(o)).map((o) => o.id)])];
    selectedCadId = res.addedIds[0] ?? '';
    selectedInstanceId = '';
    previewOrganic = null;
    dirtyDraft = false;
    guard = 'none';
    activeTool = 'inspector';
    drawerExpanded = false;
    showInspector = true;
    pendingFitAfterMesh = true;
    triggerCamera('fit');
    info = `Aggiunti ${res.addedIds.length} pezzi alla scena 3D.`;
  }

  /** New groups in the scene without leaving the tool in use; `drop` = groups they take the place of. Answers with a problem or ''. */
  /** Hills and tracks that adapted to each other: part of the change that caused it, so one undo takes back both.
   *  `step`: the user chose who adapts, which is a change of its own. */
  function putRegenerated(fresh: Map<string, CadObject[]>, step: boolean): string {
    const here = new Set(project.cad_objects.map((o) => getGroupKey(o)));
    if ([...fresh.keys()].some((k) => !here.has(k))) return '';
    const old = new Set(project.cad_objects.filter((o) => fresh.has(getGroupKey(o) ?? '')).map((o) => o.id));
    const objects = swapGroups(project.cad_objects, fresh, uid);
    if (objects.length > MAX_SCENE_OBJECTS) return SCENE_FULL;
    const made = objects.filter((o) => fresh.has(getGroupKey(o) ?? ''));
    if (old.has(selectedCadId)) {
      const key = getGroupKey(project.cad_objects.find((o) => o.id === selectedCadId) as CadObject);
      selectedCadId = made.find((o) => getGroupKey(o) === key)?.id ?? '';
    }
    printIds = [...new Set([...printIds.filter((x) => !old.has(x)), ...made.filter(isPrintable).map((o) => o.id)])];
    if (step) commitObjects(objects);
    else onUpdate({ ...project, cad_objects: objects });
    return '';
  }

  function layParts(parts: CadObject[], drop: string[] = []): string {
    const gone = new Set(drop);
    const kept = project.cad_objects.filter((o) => !gone.has(getGroupKey(o) ?? o.id));
    const res = preparePartsForScene(kept, parts, uid);
    if ('error' in res) return res.error;
    const added = new Set(res.addedIds), here = new Set(res.objects.map((o) => o.id));
    commitObjects(res.objects);
    printIds = [...new Set([...printIds.filter((x) => here.has(x)), ...res.objects.filter((o) => added.has(o.id) && isPrintable(o)).map((o) => o.id)])];
    if (selectedCadId && !here.has(selectedCadId)) selectedCadId = '';
    previewOrganic = null;
    error = '';
    return '';
  }

  /** Italian name of a regenerated group, from the kind of its recipe. */
  function groupKindLabel(kind: string | undefined): string {
    const k = String(kind ?? '');
    if (k.startsWith('castle_')) return 'Castello';
    if (k === 'robot') return 'Robot';
    if (k === 'terrarium') return 'Terrario';
    if (k === 'scenery') return 'Paesaggio';
    if (k === 'track_layout') return 'Circuito';
    if (k === 'modular_track') return 'Pezzo di pista';
    if (k === 'track_support') return 'Sostegno';
    if (k === 'track_vehicle') return 'Veicolo';
    return 'Formicaio';
  }

  onMount(() => {
    const closeCtx = () => { if (contextMenu) contextMenu = null; };
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      if (target && (target.tagName === 'INPUT' || target.tagName === 'TEXTAREA' || target.tagName === 'SELECT' || target.isContentEditable)) return;
      if (e.metaKey || e.ctrlKey) {
        const k = e.key.toLowerCase();
        if (k === 'z' && !e.shiftKey) { e.preventDefault(); handleUndo(); }
        else if ((k === 'z' && e.shiftKey) || k === 'y') { e.preventDefault(); handleRedo(); }
        else if (k === 'c' && !e.shiftKey && selectedCadId) {
          const selText = window.getSelection?.()?.toString();
          if (!selText) { e.preventDefault(); handleCopySelected(); }
        } else if (k === 'v' && !e.shiftKey) {
          e.preventDefault();
          handlePasteCad();
        } else if (k === 'd' && !e.shiftKey && selectedCadId) {
          e.preventDefault();
          handleDuplicateCad(selectedCadId);
        }
        return;
      }
      if (e.altKey) return;
      const key = e.key.toLowerCase();
      if (e.key === 'Escape' && contextMenu) { contextMenu = null; return; }
      if ((e.key === 'Delete' || e.key === 'Backspace') && (selectedCadId || selectedInstanceId)) {
        e.preventDefault();
        handleDeleteSelected();
      } else if (key === 'q') transformMode = 'select';
      else if (key === 'g' || key === 'w') transformMode = 'translate';
      else if (key === 'd') transformMode = 'resize';
      else if (key === 'r' || key === 'e') transformMode = 'rotate';
      else if (key === 's') transformMode = 'scale';
      else if (key === 'f') triggerCamera('fit');
      else if (key === 'h' && (selectedCadId || selectedInstanceId)) {
        if (selectedCadId) toggleVisible(selectedCadId);
        else toggleInstanceVisible(selectedInstanceId);
      } else if (key === 't' && (selectedCadId || selectedInstanceId)) {
        toggleTransparent(selectedCadId || selectedInstanceId);
      }
    };
    window.addEventListener('pointerdown', closeCtx);
    window.addEventListener('keydown', onKeyDown);
    return () => { window.removeEventListener('pointerdown', closeCtx); window.removeEventListener('keydown', onKeyDown); };
  });

  async function handlePreviewOrganic(asset: OrganicAsset) {
    const pid = project.id;
    const t = ++organicTicket;
    error = '';
    try {
      const blob = await api.organicDownload(pid, asset.id);
      if (t === organicTicket && project.id === pid) {
        previewOrganic = { asset, blob };
      }
    } catch (e) {
      if (t === organicTicket) error = String(e);
    }
  }

  async function afterSwitch(run: () => Promise<boolean>): Promise<boolean> {
    const ok = await run();
    if (ok) {
      homeEpoch++;
      activeTool = 'inspector';
    }
    return ok;
  }

  function handleRemoveGlb(id: string) {
    mutateProject(removePlacement(project, id));
    if (selectedGlbId === id) selectedGlbId = '';
    info = 'Modello 3D tolto dalla scena (resta nell\'archivio del progetto).';
  }

  async function handleAddGlbToScene(asset: OrganicAsset) {
    try { mutateProject(await placeAsset(project, asset.id)); info = `«${asset.name}» aggiunto alla scena: selezionalo per spostarlo o ruotarlo.`; error = ''; }
    catch (e) { error = e instanceof Error ? e.message : String(e); }
  }

  async function handleUseDugVersion(id: string) {
    try {
      const versions = await dugVersions(project, id);
      const latest = versions[versions.length - 1];
      if (!latest) { info = 'Nessuna versione scavata: crea guscio, vani o canali nel banco Modelli 3D organici.'; return; }
      mutateProject(await switchToVersion(project, id, latest.id));
      info = `Ora in scena: «${latest.name}».`; error = '';
    } catch (e) { error = e instanceof Error ? e.message : String(e); }
  }

  function refreshOrganicList() {
    const pid = project.id;
    const t = ++organicTicket;
    api.organicList(pid).then((list) => { if (t === organicTicket && project.id === pid) organicAssets = list; }).catch(() => {});
  }
</script>

<div class="studio-root">
  <StudioMenuBar {project} {status} busy={busy || projectBusy} {expertMode} {activeTool} {toggles} printCount={printIds.length} onRename={(name) => mutateProject({ ...project, name })} onTool={openTool} onAction={handleAction} onToggle={handleToggle} onToggleExpert={() => (expertMode = !expertMode)} />
  <StudioQuickBar busy={busy || projectBusy} printCount={printIds.length} hasSelection={!!(selectedCadId || selectedInstanceId)} canUndo={history.past.length > 0} canRedo={history.future.length > 0} {showCode} {activeTool} {transformMode} {toggles} onAction={handleAction} onTool={openTool} onToggle={handleToggle} onTransformMode={(m) => (transformMode = m)} onDeleteSelected={handleDeleteSelected} onUndo={handleUndo} onRedo={handleRedo} onToggleCode={() => (showCode = !showCode)} />

  <div class="studio-body" class:no-outliner={!showOutliner} class:no-drawer={!showInspector} class:drawer-expanded={showInspector && drawerExpanded}>
    {#if showOutliner}
      <SceneOutliner
        {project} {organicAssets} {selectedCadId} {selectedInstanceId}
        previewAssetId={previewOrganic?.asset.id ?? ''} {printIds} {hitIds}
        {opacities} {hiddenInstanceIds}
        onSelectCad={(id) => { previewOrganic = null; selectedGlbId = ''; selectedCadId = id; selectedInstanceId = ''; showInspector = true; }}
        onSelectInstance={(id) => { previewOrganic = null; selectedGlbId = ''; selectedInstanceId = id; selectedCadId = ''; showInspector = true; }}
        onToggleVisible={toggleVisible} onToggleTransparent={toggleTransparent}
        onToggleInstanceVisible={toggleInstanceVisible} onShowAllHidden={showAllHidden}
        onTogglePrint={togglePrint} onRemoveCad={removeCad}
        onRemoveInstance={handleRemoveInstance}
        onPreviewOrganic={handlePreviewOrganic}
        organicPlacements={placements(project)} {selectedGlbId}
        onAddGlbToScene={handleAddGlbToScene}
        onSelectGlb={(id) => { previewOrganic = null; selectedGlbId = id; selectedCadId = ''; selectedInstanceId = ''; }}
        onToggleGlbVisible={(id) => mutateProject(toggleGlbVisible(project, id))}
        onRemoveGlb={handleRemoveGlb}
        onUseDugVersion={handleUseDugVersion}
        onOpenTool={(t) => { openTool(t); if (t === 'organic') refreshOrganicList(); }}
        onContextMenu={(hit) => { contextMenu = { id: resolveEntityId(hit.id), x: hit.clientX, y: hit.clientY }; }}
        onToggleExplodeGroup={handleToggleExplodeGroup}
        onToggleGroupVisible={handleToggleGroupVisible}
        onRemoveGroup={handleRemoveGroup}
        {moveWholeGroup}
        onToggleMoveWholeGroup={() => (moveWholeGroup = !moveWholeGroup)}
        onEditGroup={handleEditGroup}
      />
    {/if}

    <section class="viewport-stage" aria-label="Viewport 3D centrale">
      <div class="viewport-frame">
        {#if previewOrganic}
          <div class="glb-banner">
            <span>Anteprima GLB: <b>{previewOrganic.asset.name}</b> ({previewOrganic.asset.stage} · {previewOrganic.asset.mm_per_unit} mm/u)</span>
            <div class="row" style="margin:0">
              <button type="button" class="mini" onclick={() => openTool('organic')}>Apri strumenti GLB</button>
              <button type="button" class="mini primary" onclick={() => (previewOrganic = null)}>Torna alla scena CAD</button>
            </div>
          </div>
          <div class="glb-holder">{#key previewOrganic.blob}<OrganicViewport blob={previewOrganic.blob} />{/key}</div>
        {:else}
          {#if meshLoading}
            <div class="glb-banner" style="background:#162936;border-bottom-color:#3a6a8a;color:#ccebff">
              <span><b>Costruzione solidi 3D…</b> attendi qualche secondo per il ricalcolo geometrico.</span>
            </div>
          {/if}
          {#if error && !viewMeshes.length && project.cad_objects.length > 0}
            <div class="glb-banner" style="background:#3a1d21;border-bottom-color:#b55259;color:#ffd0d3">
              <span><b>Errore geometria:</b> {error}</span>
              {#if history.past.length > 0}
                <button type="button" class="mini" onclick={handleUndo}>Annulla ultima modifica</button>
              {/if}
            </div>
          {/if}
          <Viewport
            overlayHost {snapSurfaces} {snapKitIds}
            meshes={viewMeshes} glbPlacements={glbViews} selected={selectedViewportId} {showGrid} {cameraPreset} facePickActive={faceMode || !!firmwareRun.placing || mousePlacing.active} faceBadge={!mousePlacing.active} {faceHit}
            {transformMode} canTransform={canTransformSelected} {transformLimits}
            {featureOverlay} onFeatureMove={handleFeatureMove}
            {resizeFeatureMode} onResizeFeatureModeChange={(m) => (resizeFeatureMode = m)}
            onTransformModeChange={(m) => (transformMode = m)}
            onTransformEnd={handleTransformEnd}
            onResizeEnd={handleResizeEnd}
            emptyMessage={project.cad_objects.length || placements(project).length ? (meshLoading ? 'Costruzione solidi 3D in corso…' : '') : 'Scena vuota. Scegli dai menù in alto che cosa costruire, oppure scrivilo in «Cerca».'}
            onSelect={(id) => { if (!firmwareRun.placing && !mousePlacing.active) handleViewportSelect(id); }}
            onContextMenu={(hit) => { contextMenu = { id: resolveEntityId(hit.id), x: hit.clientX, y: hit.clientY }; }}
            onFacePick={firmwareRun.placing ? (hit) => firmwareRun.picked({ ...hit, id: resolveEntityId(hit.id) }) : faceMode ? (hit) => { faceHit = { ...hit, id: resolveEntityId(hit.id) }; if (!FACE_PICK_TOOLS.has(activeTool)) openTool('face-attach'); } : undefined}
          />
        {/if}
        <MousePlacer {project} meshes={viewMeshes} add={layParts} swap={(parts) => { const by = new Map(parts.map((p) => [p.id, p])); commitObjects(project.cad_objects.map((o) => by.get(o.id) ?? o)); }} />
        <RailsBar {project} put={putRegenerated} />
        <FirmwareScene {project} onUpdate={mutateProject} onOpen={() => { showInspector = true; openTool('firmware'); }} />
      </div>

      {#if showCode}
        <LiveCodePanel
          {project}
          {selectedCadId}
          onApplyScript={(objects, selId, updatedProject) => {
            if (updatedProject) mutateProject(updatedProject);
            else commitObjects(objects);
            if (selId) { selectedCadId = selId; selectedInstanceId = ''; }
            printIds = [];
          }}
          onClose={() => (showCode = false)}
        />
      {/if}

      <div class="viewport-status" role="status">
        <div class="status-pills">
          <span>{selectedLabel ? `Selezione: ${selectedLabel}` : 'Nessuna selezione'}</span>
          {#if faceHit}<span class="pill-face">Faccia: {faceHit.point.map((v) => v.toFixed(1)).join(', ')} mm</span>{/if}
          {#if hitIds.size}<button type="button" class="pill-warn" onclick={() => openTool('interferences')}>{hitIds.size} solidi in collisione</button>{/if}
          <span>Stampa: {printIds.length} pezzi</span>
        </div>
        {#if error}<div class="status-msg err">{error}</div>
        {:else if info || assemblyInfo}<div class="status-msg ok">{[info, assemblyInfo].filter(Boolean).join(' · ')}</div>{/if}
      </div>
    </section>

    {#if showInspector}
      <StudioToolDrawer
        {activeTool} {project} {selectedCadId} {selectedInstanceId} {printIds} {faceHit} {faceMode} {interference}
        {busy} {projectBusy} {guard} expanded={drawerExpanded} {isWide} {homeEpoch}
        opacity={opacities[selectedViewportId] ?? 1}
        instanceVisible={!hiddenInstanceIds.has(selectedInstanceId)}
        {lastAddedFeatureId}
        onToggleExpand={() => (drawerExpanded = !drawerExpanded)} onClose={handleCloseDrawer}
        onOpenTool={openTool} onAction={handleAction} onUpdate={mutateProject} {onReplaceIfCurrent}
        onCommitObjects={commitObjects} onApplyWithIds={applyWithIds}
        onSetPrintIds={(ids) => (printIds = ids)}
        onSelectCad={(id) => { selectedCadId = id; selectedInstanceId = ''; }}
        onPatchCad={patchCad} onPatchInstance={patchInstance} onPatchComponent={handlePatchComponent}
        onSetOpacity={setOpacity} onToggleInstanceVisible={toggleInstanceVisible}
        onTogglePrint={togglePrint}
        onCut={cutCad} onAddModifier={handleAddModifier} onAddPresetHole={handleAddPresetHole} onAddBooleanHole={handleAddBooleanHole}
        onDuplicateCad={handleDuplicateCad} onRemoveCad={removeCad} onRemoveInstance={handleRemoveInstance}
        onExportSingle={(fmt, id, name) => void exportFile(fmt, [id], name)}
        onUpdateTimeline={updateTimeline} onCreateParametric={createParametric} onAddCadObject={addCadObject} onAddPartsToScene={handleAddPartsToScene}
        onClearFaceHit={() => (faceHit = null)} onEnableFaceMode={() => { faceMode = true; previewOrganic = null; }} onGuard={(v) => (guard = v)} onDirty={(v) => (dirtyDraft = v)}
        onSwitchProject={(id) => afterSwitch(() => onSwitchProject(id))}
        onNewBlank={(name) => afterSwitch(() => onNewBlank(name))}
        onRestoreCopy={(p, name) => afterSwitch(() => onRestoreCopy(p, name))}
        onRestoreBundle={(file, name, sha) => afterSwitch(() => onRestoreBundle(file, name, sha))}
        onRestoreMeasure={() => canLeaveTool()}
        onMeasureRestored={() => { homeEpoch++; activeTool = 'quickstart'; }}
        onActiveFeatureChange={(fid) => (activeFeatureId = fid)}
        onPreviewOverlay={(ov) => (wizardOverlay = ov)}
        {moveWholeGroup}
        editingGroup={editingNestGroup}
        sceneMeshes={visibleMeshes} {glbViews}
        onToggleMoveWholeGroup={() => (moveWholeGroup = !moveWholeGroup)}
        onEditGroup={handleEditGroup}
        onFitView={() => setTimeout(() => triggerCamera('fit'), 1300)}
      />
    {/if}
  </div>

  <WorkshopWindow />
  {#if contextMenu}
    {@const ctxId = contextMenu.id}
    {@const ctxCad = project.cad_objects.find((o) => o.id === ctxId)}
    {@const isCad = !!ctxCad}
    {@const ctxCanParametric = !!ctxCad && ['parametric', 'box', 'cylinder', 'extrusion'].includes(ctxCad.type) && !ctxCad.coupling_pin && !ctxCad.face_part_recipe}
    <SceneContextMenu
      id={ctxId}
      x={contextMenu.x}
      y={contextMenu.y}
      {isCad}
      isTransparent={(opacities[ctxId] ?? 1) < 0.99}
      canParametricModify={ctxCanParametric}
      canRestyle={!!ctxCad?.mechanical_group && String((ctxCad?.mechanical_recipe as { kind?: string } | undefined)?.kind ?? '').startsWith('castle_')}
      onRestyle={(targetId) => { selectedCadId = targetId; selectedInstanceId = ''; selectedGlbId = ''; openTool('inspector'); showInspector = true; }}
      onCutList={terrariumRecipe(ctxCad) ? () => workshop.showObject(ctxCad!) : undefined}
      onClose={() => (contextMenu = null)}
      onTransformMode={(m) => (transformMode = m)}
      onToggleTransparent={toggleTransparent}
      onToggleVisible={(targetId) => (isCad ? toggleVisible(targetId) : toggleInstanceVisible(targetId))}
      onAddModifier={(targetId, kind) => { activeTool = 'inspector'; showInspector = true; handleAddModifier(targetId, kind); }}
      onAddPresetHole={(targetId, diameter) => { activeTool = 'inspector'; showInspector = true; handleAddPresetHole(targetId, diameter); }}
      onAddBooleanHole={(targetId) => { activeTool = 'inspector'; showInspector = true; handleAddBooleanHole(targetId); }}
      onOpenTool={(tool) => {
        if (FACE_PICK_TOOLS.has(tool)) faceMode = true;
        openTool(tool);
      }}
      onDuplicate={handleDuplicateCad}
      onRemove={(targetId) => (isCad ? removeCad(targetId) : handleRemoveInstance(targetId))}
    />
  {/if}
</div>
