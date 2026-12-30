<script lang="ts">
  import { builderToolForRecipe, CASTLE_TOOLS, ROBOT_TOOLS, isRobotTool, SCENERY_TOOLS, isSceneryTool, GUIDE_TOOLS, TERRARIUM_TOOLS, isTerrariumTool, TOOL_META, TRACK_TOOL_BY_FAMILY, TRIPO_TOOLS, type ModifierKind, type StudioActionId, type StudioToolId } from '$lib/editor/studioMenu';
  import type { FaceHit } from '$lib/models/face';
  import type { InterferenceReport } from '$lib/models/interference';
  import type { BodyTimeline } from '$lib/models/parametric';
  import type { CadObject, Component, Instance, Project } from '$lib/models/project';
  import CadObjectInspector from './CadObjectInspector.svelte';
  import FeatureTimeline from './FeatureTimeline.svelte';
  import Sketch from '$lib/workbenches/Sketch.svelte';
  import FaceAttachmentWizard from './FaceAttachmentWizard.svelte';
  import AssociativeSketchWizard from './AssociativeSketchWizard.svelte';
  import FaceCouplingWizard from './FaceCouplingWizard.svelte';
  import FaceMeasurePanel from './FaceMeasurePanel.svelte';
  import FaceRebindPanel from './FaceRebindPanel.svelte';
  import JointBuilder from './JointBuilder.svelte';
  import FormicariumBuilder from './FormicariumBuilder.svelte';
  import TrackBuilder from './track/TrackBuilder.svelte';
  import CastleBuilder from './castle/CastleBuilder.svelte';
  import TrackGuide from './guided/TrackGuide.svelte';
  import CastleGuide from './guided/CastleGuide.svelte';
  import BrickGuide from './guided/BrickGuide.svelte';
  import TerrariumGuide from './guided/TerrariumGuide.svelte';
  import TerrariumBuilder from './terrarium/TerrariumBuilder.svelte';
  import RobotBuilder from './robot/RobotBuilder.svelte';
  import SceneryBuilder from './scenery/SceneryBuilder.svelte';
  import MousePalette from './scenery/MousePalette.svelte';
  import ScenarioBuilder from './scenery/ScenarioBuilder.svelte';
  import SurfacePlacer from './terrarium/SurfacePlacer.svelte';
  import MechanicalWizard from './MechanicalWizard.svelte';
  import TemplateLibrary from './TemplateLibrary.svelte';
  import AssemblyClassLibrary from './AssemblyClassLibrary.svelte';
  import EnclosureSettings from './EnclosureSettings.svelte';
  import InterferencePanel from './InterferencePanel.svelte';
  import PythonConsole from '$lib/workbenches/PythonConsole.svelte';
  import QuickBox from './QuickBox.svelte';
  import QuickElectronicsCase from './QuickElectronicsCase.svelte';
  import QuickComponent from './QuickComponent.svelte';
  import QuickWire from './QuickWire.svelte';
  import ProjectManager from './ProjectManager.svelte';
  import QuickStart from './QuickStart.svelte';
  import Electronics from '$lib/workbenches/Electronics.svelte';
  import FirmwarePanel from './firmware/FirmwarePanel.svelte';
  import FirmwareLibrary from './firmware/FirmwareLibrary.svelte';
  import Schematic from '$lib/workbenches/Schematic.svelte';
  import PhysicalLayout from '$lib/workbenches/PhysicalLayout.svelte';
  import SmartAssembly from '$lib/workbenches/SmartAssembly.svelte';
  import Assembly from '$lib/workbenches/Assembly.svelte';
  import Library from '$lib/workbenches/Library.svelte';
  import Datasheet from '$lib/workbenches/Datasheet.svelte';
  import Organic from '$lib/workbenches/Organic.svelte';
  import TripoWorkbench from './tripo/TripoWorkbench.svelte';
  import Manufacturing from '$lib/workbenches/Manufacturing.svelte';
  import UnifiedDesigner from '$lib/workbenches/UnifiedDesigner.svelte';
  import ProjectDesigner from '$lib/workbenches/ProjectDesigner.svelte';
  import DesignAssistant from '$lib/workbenches/DesignAssistant.svelte';

  let {
    activeTool,
    project,
    selectedCadId = '',
    selectedInstanceId = '',
    printIds = [],
    faceHit = null,
    faceMode = false,
    interference = null,
    busy = false,
    projectBusy = false,
    guard = 'none',
    expanded = false,
    isWide = false,
    homeEpoch = 0,
    opacity = 1,
    instanceVisible = true,
    lastAddedFeatureId = '',
    onToggleExpand,
    onClose,
    onOpenTool,
    onAction,
    onUpdate,
    onReplaceIfCurrent,
    onCommitObjects,
    onApplyWithIds,
    onSetPrintIds,
    onSelectCad,
    onPatchCad,
    onPatchInstance,
    onPatchComponent,
    onSetOpacity,
    onToggleInstanceVisible,
    onTogglePrint,
    onCut,
    onAddModifier,
    onAddPresetHole,
    onAddBooleanHole,
    onDuplicateCad,
    onRemoveCad,
    onRemoveInstance,
    onExportSingle,
    onUpdateTimeline,
    onCreateParametric,
    onAddCadObject,
    onAddPartsToScene,
    onClearFaceHit,
    onEnableFaceMode,
    onGuard,
    onDirty,
    onSwitchProject,
    onNewBlank,
    onRestoreCopy,
    onRestoreBundle,
    onRestoreMeasure,
    onMeasureRestored,
    onActiveFeatureChange,
    onPreviewOverlay,
    moveWholeGroup = true,
    editingGroup = null,
    sceneMeshes = [],
    glbViews = [],
    onToggleMoveWholeGroup,
    onEditGroup,
    onFitView
  }: {
    activeTool: StudioToolId;
    project: Project;
    selectedCadId?: string;
    selectedInstanceId?: string;
    printIds?: string[];
    faceHit?: FaceHit | null;
    faceMode?: boolean;
    interference?: InterferenceReport | null;
    busy?: boolean;
    projectBusy?: boolean;
    guard?: 'none' | 'busy' | 'workflow';
    expanded?: boolean;
    isWide?: boolean;
    homeEpoch?: number;
    opacity?: number;
    instanceVisible?: boolean;
    lastAddedFeatureId?: string;
    onToggleExpand: () => void;
    onClose: () => void;
    onOpenTool: (tool: StudioToolId) => void;
    onAction: (action: StudioActionId) => void;
    onUpdate: (p: Project) => void;
    onReplaceIfCurrent: (expected: Project, next: Project) => void;
    onCommitObjects: (objects: CadObject[]) => void;
    onApplyWithIds: (objects: CadObject[], ids: string[]) => void;
    onSetPrintIds: (ids: string[]) => void;
    onSelectCad: (id: string) => void;
    onPatchCad: (id: string, patch: Partial<CadObject>) => void;
    onPatchInstance: (id: string, patch: Partial<Instance>) => void;
    onPatchComponent: (id: string, patch: Partial<Component>) => void;
    onSetOpacity: (id: string, opacity: number) => void;
    onToggleInstanceVisible: (id: string) => void;
    onTogglePrint: (id: string) => void;
    onCut: (targetId: string, cutterId: string) => void;
    onAddModifier: (id: string, kind: ModifierKind) => void;
    onAddPresetHole: (id: string, diameter: number) => void;
    onAddBooleanHole: (id: string) => void;
    onDuplicateCad: (id: string) => void;
    onRemoveCad: (id: string) => void;
    onRemoveInstance: (id: string) => void;
    onExportSingle: (format: 'stl' | 'step', id: string, name: string) => void;
    onUpdateTimeline: (id: string, timeline: BodyTimeline) => void;
    onCreateParametric: () => void;
    onAddCadObject: (o: CadObject) => void;
    onAddPartsToScene: (parts: CadObject[], replaceGroupId?: string | null) => void;
    onClearFaceHit: () => void;
    onEnableFaceMode?: () => void;
    onGuard: (v: 'none' | 'busy' | 'workflow') => void;
    onDirty: (v: boolean) => void;
    onSwitchProject: (id: string) => Promise<boolean>;
    onNewBlank: (name: string) => Promise<boolean>;
    onRestoreCopy: (p: Project, name: string) => Promise<boolean>;
    onRestoreBundle: (file: File, name: string, sha: string) => Promise<boolean>;
    onRestoreMeasure: () => boolean;
    onMeasureRestored: () => void;
    onActiveFeatureChange?: (featureId: string) => void;
    onPreviewOverlay?: (data: import('./featureOverlay3d').FeatureOverlayData | null) => void;
    moveWholeGroup?: boolean;
    editingGroup?: { groupId: string; recipe: import('$lib/models/mechanical').MechanicalCommand } | null;
    /** what the main viewport shows: bounding boxes for «Appoggia i tuoi pezzi» */
    sceneMeshes?: import('$lib/models/project').Mesh[];
    glbViews?: import('./glbScene3d').GlbPlacementView[];
    onToggleMoveWholeGroup?: () => void;
    onEditGroup?: (groupId: string) => void;
    /** frame the whole scene once the parts just added have been drawn */
    onFitView?: () => void;
  } = $props();

  let meta = $derived(TOOL_META[activeTool]);
  let current = $derived(project.cad_objects.find((o) => o.id === selectedCadId));

  import { getMechanicalItem, getMechanicalCategoryMeta, type MechanicalKind } from '$lib/editor/mechanicalCatalog';
  let activeMechKind = $state<MechanicalKind | null>(null);
  let mechMeta = $derived.by(() => {
    if (!mechanismPreset || !activeMechKind) return null;
    const item = getMechanicalItem(activeMechKind);
    const cat = getMechanicalCategoryMeta(item.category);
    return { title: item.label, subtitle: `${cat.label} · ${item.hint}` };
  });
  let displayMeta = $derived(mechMeta ?? meta);
  const mechanismPresetMap: Partial<Record<StudioToolId, MechanicalKind>> = {
    mechanisms: 'gear',
    'mech-single': 'gear',
    'mech-combined': 'iris',
    'mech-modifiers': 'split',
    'mech-gear': 'gear',
    'mech-motor-mount': 'motor_mount',
    'mech-iris': 'iris',
    'mech-drive': 'drive',
    'mech-box-closure': 'box_closure',
    'mech-split': 'split',
    'mech-fastener': 'fastener',
    'mech-mount-hatch': 'mount_hatch',
    'mech-couple-boxes': 'couple_boxes',
    'nest-modular': 'modular_nest',
    'nest-advanced': 'modular_nest',
    'nest-tower': 'tower_nest',
    'nest-outworld': 'modular_outworld',
    'nest-tube': 'test_tube_holder',
    'nest-adapter': 'tube_adapter',
    'nest-door': 'door_cartridge',
    'nest-key': 'joint_key',
    'nest-vent': 'vent_grille',
    'nest-plug': 'port_plug'
  };
  let mechanismPreset = $derived(mechanismPresetMap[activeTool]);
  let trackFamily = $derived(
    (Object.keys(TRACK_TOOL_BY_FAMILY) as (keyof typeof TRACK_TOOL_BY_FAMILY)[]).find((f) => TRACK_TOOL_BY_FAMILY[f] === activeTool) ?? null
  );
  $effect(() => {
    activeMechKind = mechanismPreset ?? null;
  });

  function mapTabToTool(tabId: string): StudioToolId {
    const valid: Record<string, StudioToolId> = {
      home: 'quickstart',
      'guide-track': 'guide-track',
      'guide-castle': 'guide-castle',
      'guide-brick': 'guide-brick',
      'guide-terrarium': 'guide-terrarium',
      smart: 'smart',
      unified: 'unified',
      assistant: 'assistant',
      design: 'design',
      datasheet: 'datasheet',
      library: 'library',
      electronics: 'electronics',
      schematic: 'schematic',
      layout: 'layout',
      assembly: 'assembly',
      cad: 'inspector',
      manufacturing: 'manufacturing',
      organic: 'organic',
      'tripo-generate': 'tripo-generate'
    };
    return valid[tabId] ?? 'inspector';
  }
</script>

<aside class="tool-drawer" class:wide={isWide} class:expanded aria-label={displayMeta.title}>
  <div class="drawer-head">
    <div class="drawer-title">
      <strong>{displayMeta.title}</strong>
      <small>{displayMeta.subtitle}</small>
    </div>
    <div class="drawer-actions">
      <button
        type="button"
        class="mini"
        onclick={onToggleExpand}
        title={expanded ? 'Affianca al viewport 3D' : 'Espandi pannello'}
      >
        {expanded ? 'Affianca' : 'Espandi'}
      </button>
      <button
        type="button"
        class="mini"
        onclick={onClose}
        title={activeTool === 'inspector' ? 'Nascondi pannello strumenti' : 'Torna a Proprietà'}
      >
        {activeTool === 'inspector' ? '×' : 'Proprietà'}
      </button>
    </div>
  </div>

  <div class="drawer-body">
    {#if activeTool === 'inspector'}
      <CadObjectInspector
        {project}
        {selectedCadId}
        {selectedInstanceId}
        {printIds}
        {busy}
        {opacity}
        {instanceVisible}
        {lastAddedFeatureId}
        {onPatchCad}
        {onPatchInstance}
        {onPatchComponent}
        {onSetOpacity}
        {onToggleInstanceVisible}
        {onTogglePrint}
        {onCut}
        {onAddModifier}
        {onAddPresetHole}
        {onAddBooleanHole}
        {onUpdateTimeline}
        {onDuplicateCad}
        {onRemoveCad}
        {onRemoveInstance}
        {onExportSingle}
        {onOpenTool}
        {onAction}
        {onActiveFeatureChange}
        {moveWholeGroup}
        {onToggleMoveWholeGroup}
        {onEditGroup}
        {onAddPartsToScene}
      />
    {:else if activeTool === 'timeline'}
      <div class="row">
        <button type="button" class="primary" onclick={onCreateParametric}>
          + Corpo parametrico
        </button>
        <select
          aria-label="Corpo parametrico"
          value={current?.timeline ? selectedCadId : ''}
          onchange={(e) => onSelectCad(e.currentTarget.value)}
        >
          <option value="">Scegli corpo…</option>
          {#each project.cad_objects.filter((o) => o.timeline) as o (o.id)}
            <option value={o.id}>{o.name}</option>
          {/each}
        </select>
      </div>
      {#if current?.timeline}
        <FeatureTimeline
          timeline={current.timeline}
          onChange={(timeline) => onUpdateTimeline(current!.id, timeline)}
        />
      {:else}
        <p class="muted">Crea un corpo o scegli un corpo parametrico già presente.</p>
      {/if}
    {:else if activeTool === 'sketch'}
      <Sketch
        onCreate={(o) => {
          onAddCadObject(o);
          onOpenTool('inspector');
        }}
      />
    {:else if activeTool === 'face-attach' || activeTool === 'face-fastener' || activeTool === 'face-grid' || activeTool === 'face-opening' || activeTool === 'face-hatch'}
      <FaceAttachmentWizard
        {project}
        hit={faceHit}
        selectedId={selectedCadId}
        lockedMode={activeTool === 'face-fastener' ? 'fastener' : activeTool === 'face-grid' ? 'grid' : activeTool === 'face-opening' ? 'opening' : activeTool === 'face-hatch' ? 'hatch' : null}
        {faceMode}
        {onEnableFaceMode}
        {onClearFaceHit}
        {onPreviewOverlay}
        onApply={(objects, ids) => {
          onApplyWithIds(objects, ids);
        }}
      />
    {:else if activeTool === 'face-sketch'}
      <AssociativeSketchWizard
        {project}
        hit={faceHit}
        onApply={(objects, ids) => {
          onApplyWithIds(objects, ids);
        }}
      />
    {:else if activeTool === 'face-couple'}
      <FaceCouplingWizard
        {project}
        hit={faceHit}
        {faceMode}
        {onEnableFaceMode}
        {onPreviewOverlay}
        onApply={(objects, ids) => {
          onApplyWithIds(objects, ids);
        }}
      />
    {:else if activeTool === 'face-measure'}
      <FaceMeasurePanel {project} selected={selectedCadId} />
    {:else if activeTool === 'face-rebind'}
      <FaceRebindPanel
        {project}
        onApply={(objects, ids) => {
          onApplyWithIds(objects, ids);
          onClearFaceHit();
        }}
      />
    {:else if activeTool === 'joints'}
      <JointBuilder {project} onApply={onCommitObjects} {onOpenTool} />
    {:else if activeTool === 'nest-modular' || activeTool === 'nest-tower' || activeTool === 'nest-outworld'}
      <FormicariumBuilder
        {project}
        initialPreset={activeTool === 'nest-tower' ? 'tower_nest' : activeTool === 'nest-outworld' ? 'modular_outworld' : 'modular_nest'}
        initialRecipe={editingGroup?.recipe ?? null}
        editingGroupId={editingGroup?.groupId ?? null}
        onAddToScene={onAddPartsToScene}
        onOpenAdvanced={() => onOpenTool('nest-advanced')}
      />
    {:else if trackFamily}
      <TrackBuilder
        {project}
        initialFamily={trackFamily}
        initialRecipe={editingGroup?.recipe ?? null}
        editingGroupId={editingGroup?.groupId ?? null}
        onAddToScene={onAddPartsToScene}
        onUpdateProject={onUpdate}
      />
    {:else if GUIDE_TOOLS.has(activeTool)}
      {#key activeTool + ':' + project.id}
        {#if activeTool === 'guide-track'}
          <TrackGuide {project} onAddToScene={onAddPartsToScene} onExit={() => onOpenTool('quickstart')} onOpenBuilder={(f) => onOpenTool(TRACK_TOOL_BY_FAMILY[f])} />
        {:else if activeTool === 'guide-terrarium'}
          <TerrariumGuide {project} {sceneMeshes} onAddToScene={onAddPartsToScene} onExit={() => onOpenTool('quickstart')} />
        {:else if activeTool === 'guide-castle'}
          <CastleGuide {project} onAddToScene={onAddPartsToScene} onExit={() => onOpenTool('quickstart')} onOpenBrickGuide={() => onOpenTool('guide-brick')} onOpenBuilder={() => onOpenTool('castle-quick')} />
        {:else}
          <BrickGuide {project} onAddToScene={onAddPartsToScene} onExit={() => onOpenTool('quickstart')} onUseInCastle={() => onOpenTool('guide-castle')} />
        {/if}
      {/key}
    {:else if isTerrariumTool(activeTool)}
      {#key `${activeTool}:${project.id}:${editingGroup?.groupId ?? ''}`}
        <TerrariumBuilder
          {project} {sceneMeshes}
          startWith={TERRARIUM_TOOLS[activeTool]}
          tubFirst={activeTool === 'terrarium-tub'}
          initialRecipe={editingGroup?.recipe ?? null}
          editingGroupId={editingGroup?.groupId ?? null}
          onAddToScene={onAddPartsToScene}
        />
      {/key}
    {:else if isRobotTool(activeTool)}
      {#key `${activeTool}:${project.id}:${editingGroup?.groupId ?? ''}`}
        <RobotBuilder {project} {sceneMeshes} startWith={ROBOT_TOOLS[activeTool]} initialRecipe={editingGroup?.recipe ?? null} editingGroupId={editingGroup?.groupId ?? null} onAddToScene={onAddPartsToScene} onProgram={() => onOpenTool('firmware')} />
      {/key}
    {:else if isSceneryTool(activeTool)}
      {#key `${activeTool}:${project.id}:${editingGroup?.groupId ?? ''}`}
        <SceneryBuilder {project} {sceneMeshes} startWith={SCENERY_TOOLS[activeTool]} initialRecipe={editingGroup?.recipe ?? null} editingGroupId={editingGroup?.groupId ?? null} onAddToScene={onAddPartsToScene} onPlace={() => onOpenTool('terrarium-place')} />
      {/key}
    {:else if activeTool === 'scenery-mouse'}
      <MousePalette {project} selectedId={selectedCadId} onDetails={(c) => { const t = builderToolForRecipe(c); if (t) onOpenTool(t); }} />
    {:else if activeTool === 'scenery-scenario'}
      <ScenarioBuilder {project} onMouse={() => onOpenTool('scenery-mouse')} />
    {:else if activeTool === 'terrarium-place'}
      <SurfacePlacer {project} meshes={sceneMeshes} {glbViews} selectedId={selectedCadId} {onUpdate} onSelect={onSelectCad} />
    {:else if CASTLE_TOOLS.has(activeTool)}
      <CastleBuilder
        {project}
        initialTool={activeTool}
        initialRecipe={editingGroup?.recipe ?? null}
        editingGroupId={editingGroup?.groupId ?? null}
        onAddToScene={onAddPartsToScene}
        onUpdateProject={onUpdate}
      />
    {:else if mechanismPreset}
      <MechanicalWizard
        {project}
        initialKind={mechanismPreset}
        onKindChange={(k) => (activeMechKind = k)}
        onOpenTool={onOpenTool}
        onApply={(objects, ids) => {
          onApplyWithIds(objects, ids);
          onOpenTool('inspector');
        }}
      />
    {:else if activeTool === 'templates'}
      <TemplateLibrary
        {project}
        selected={selectedCadId}
        onApply={(p, id) => {
          onUpdate(p);
          onSelectCad(id);
          if (id) onSetPrintIds([...new Set([...printIds, id])]);
        }}
      />
    {:else if activeTool === 'assembly-classes'}
      <AssemblyClassLibrary
        {project}
        selected={selectedCadId}
        onApply={(p, id) => {
          onUpdate(p);
          onSelectCad(id);
          const group = p.cad_assembly_instances?.find((i) => i.members.includes(id));
          if (group) {
            onSetPrintIds([
              ...new Set([
                ...printIds.filter((k) => p.cad_objects.some((o) => o.id === k)),
                ...group.members.filter((k) =>
                  p.cad_objects.some(
                    (o) => o.id === k && o.visible && !o.manufacturing_reference
                  )
                )
              ])
            ]);
          }
        }}
      />
    {:else if activeTool === 'enclosure'}
      <EnclosureSettings
        settings={project.enclosure}
        onChange={(enclosure) => onUpdate({ ...project, enclosure })}
      />
      <div class="row" style="margin-top:12px">
        <button
          type="button"
          class="primary"
          disabled={busy}
          onclick={() => onAction('generate-enclosure')}
        >
          {busy ? 'Generazione…' : 'Genera / rigenera case'}
        </button>
      </div>
    {:else if activeTool === 'interferences'}
      <InterferencePanel
        report={interference}
        onSelect={(id) => {
          onSelectCad(id);
          onOpenTool('inspector');
        }}
      />
    {:else if activeTool === 'python'}
      <PythonConsole
        objects={project.cad_objects}
        {project}
        selected={selectedCadId}
        onResult={(objects, id, p) => {
          if (p) onUpdate(p);
          else onCommitObjects(objects);
          onSelectCad(id);
          onSetPrintIds([]);
        }}
      />
    {:else if activeTool === 'quick-box'}
      <QuickBox
        {project}
        onBusy={(v) => onGuard(v ? 'busy' : 'none')}
        {onDirty}
        onAddToScene={onAddPartsToScene}
      />
    {:else if activeTool === 'quick-case'}
      <QuickElectronicsCase
        {project}
        onBusy={(v) => onGuard(v ? 'busy' : 'none')}
        {onDirty}
        onAddToScene={onAddPartsToScene}
      />
    {:else if activeTool === 'quick-elec'}
      <details open>
        <summary>Aggiungi componenti</summary>
        <QuickComponent
          {project}
          onApply={onReplaceIfCurrent}
          externalBusy={busy || projectBusy}
          onBusy={(v) => onGuard(v ? 'busy' : 'none')}
        />
      </details>
      <details open style="margin-top:12px">
        <summary>Aggiungi o estendi un collegamento</summary>
        <QuickWire
          {project}
          onApply={onReplaceIfCurrent}
          externalBusy={busy || projectBusy}
          onBusy={(v) => onGuard(v ? 'busy' : 'none')}
        />
      </details>
      <div class="row" style="margin-top:12px">
        <button type="button" onclick={() => onOpenTool('electronics')}>Layout 2D</button>
        <button type="button" onclick={() => onOpenTool('schematic')}>Schema</button>
        <button type="button" onclick={() => onOpenTool('quick-case')}>Contenitore</button>
      </div>
    {:else if activeTool === 'projects'}
      <ProjectManager
        {project}
        disabled={projectBusy || guard === 'busy'}
        onOpen={onSwitchProject}
        onNew={onNewBlank}
        onCopy={onRestoreCopy}
        onBundleCopy={onRestoreBundle}
        {onRestoreMeasure}
        {onMeasureRestored}
        mayHaveUnsaved={guard === 'workflow'}
      />
    {:else if activeTool === 'quickstart'}
      {#key project.id + ':' + homeEpoch}
        <QuickStart
          {project}
          onNavigate={(tab) => onOpenTool(mapTabToTool(tab))}
          {onGuard}
          onApply={onReplaceIfCurrent}
          onAddToScene={onAddPartsToScene}
        />
      {/key}
    {:else if activeTool === 'electronics'}
      <Electronics {project} {onUpdate} onProgram={() => onOpenTool('firmware')} />
    {:else if activeTool === 'firmware'}
      {#key project.id}<FirmwarePanel {project} {onUpdate} onFit={onFitView} onAddParts={() => onOpenTool('firmware-parts')} />{/key}
    {:else if activeTool === 'firmware-parts'}
      <FirmwareLibrary {project} {onUpdate} onFit={onFitView} onOpenProgram={() => onOpenTool('firmware')} />
    {:else if activeTool === 'schematic'}
      <Schematic {project} {onUpdate} />
    {:else if activeTool === 'layout'}
      <PhysicalLayout {project} {onUpdate} />
    {:else if activeTool === 'smart'}
      {#key project.id}<SmartAssembly {project} {onUpdate} />{/key}
    {:else if activeTool === 'assembly'}
      <Assembly {project} {onUpdate} />
    {:else if activeTool === 'library'}
      <Library {project} {onUpdate} />
    {:else if activeTool === 'datasheet'}
      <Datasheet {project} {onUpdate} />
    {:else if activeTool === 'organic'}
      {#key project.id}<Organic {project} {onUpdate} />{/key}
    {:else if TRIPO_TOOLS.has(activeTool)}
      <TripoWorkbench {project} tool={activeTool} {onOpenTool} />
    {:else if activeTool === 'manufacturing'}
      <Manufacturing {project} />
    {:else if activeTool === 'unified'}
      {#key project.id}<UnifiedDesigner {project} />{/key}
    {:else if activeTool === 'assistant'}
      {#key project.id}<ProjectDesigner {project} />{/key}
    {:else if activeTool === 'design'}
      {#key project.id}<DesignAssistant {project} />{/key}
    {/if}
  </div>
</aside>
