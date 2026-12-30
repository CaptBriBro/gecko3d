<script lang="ts">
  import type { Component, CadObject, Instance, Project } from '$lib/models/project';
  import type { BodyTimeline } from '$lib/models/parametric';
  import { builderToolForRecipe, type ModifierKind, type StudioActionId, type StudioToolId } from '$lib/editor/studioMenu';
  import { cadTypeLabel } from '$lib/editor/inspectorHelpers';
  import { getGroupKey } from '$lib/editor/groupHelpers';
  import { terrariumRecipe, workshop } from '$lib/editor/workshop.svelte';
  import FeatureTimeline from './FeatureTimeline.svelte';
  import ObjectGeometrySection from './ObjectGeometrySection.svelte';
  import ObjectModifiersPanel from './ObjectModifiersPanel.svelte';
  import CastleRestyleCard from './castle/CastleRestyleCard.svelte';

  let {
    project,
    selectedCadId = '',
    selectedInstanceId = '',
    printIds = [],
    busy = false,
    opacity = 1,
    instanceVisible = true,
    lastAddedFeatureId = '',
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
    onUpdateTimeline,
    onDuplicateCad,
    onRemoveCad,
    onRemoveInstance,
    onExportSingle,
    onOpenTool,
    onAction,
    onActiveFeatureChange,
    moveWholeGroup = true,
    onToggleMoveWholeGroup,
    onEditGroup,
    onAddPartsToScene
  }: {
    project: Project;
    selectedCadId?: string;
    selectedInstanceId?: string;
    printIds?: string[];
    busy?: boolean;
    opacity?: number;
    instanceVisible?: boolean;
    lastAddedFeatureId?: string;
    onPatchCad: (id: string, patch: Partial<CadObject>) => void;
    onPatchInstance: (id: string, patch: Partial<Instance>) => void;
    onPatchComponent: (id: string, patch: Partial<Component>) => void;
    onSetOpacity: (id: string, opacity: number) => void;
    onToggleInstanceVisible: (id: string) => void;
    onTogglePrint: (id: string) => void;
    onCut: (targetId: string, cutterId: string) => void;
    onAddModifier: (id: string, kind: ModifierKind) => void;
    onAddPresetHole?: (id: string, diameter: number) => void;
    onAddBooleanHole: (id: string) => void;
    onUpdateTimeline: (id: string, timeline: BodyTimeline) => void;
    onDuplicateCad: (id: string) => void;
    onRemoveCad: (id: string) => void;
    onRemoveInstance: (id: string) => void;
    onExportSingle: (format: 'stl' | 'step', id: string, name: string) => void;
    onOpenTool: (tool: StudioToolId) => void;
    onAction: (action: StudioActionId) => void;
    onActiveFeatureChange?: (featureId: string) => void;
    moveWholeGroup?: boolean;
    onToggleMoveWholeGroup?: () => void;
    onEditGroup?: (groupId: string) => void;
    /** replace a generated group in place (castle «Cambia stile») */
    onAddPartsToScene?: (parts: CadObject[], replaceGroupId?: string | null) => void;
  } = $props();

  type InspectorTab = 'geometry' | 'modifiers' | 'history';

  let activeTab = $state<InspectorTab>('geometry');
  let openSketchNonce = $state(0);
  let lastSeenFeatureId = '';
  let lastSeenCadId = '';

  let current = $derived(project.cad_objects.find((o) => o.id === selectedCadId));
  let instance = $derived(project.instances.find((i) => i.id === selectedInstanceId));
  let component = $derived(
    instance ? project.components.find((c) => c.id === instance.component_id) : undefined
  );
  let groupKey = $derived(current ? getGroupKey(current) : null);
  let groupMembers = $derived(groupKey ? project.cad_objects.filter((o) => getGroupKey(o) === groupKey) : []);
  let currentRecipeKind = $derived((current?.mechanical_recipe as { kind?: string } | undefined)?.kind);
  let isEditableNest = $derived(
    !!currentRecipeKind && !!builderToolForRecipe(current?.mechanical_recipe as { kind?: string } | undefined)
  );
  let isCastleGroup = $derived(!!groupKey && !!currentRecipeKind?.startsWith('castle_'));
  let hasSpatialPoses = $derived(Object.keys(project.package_poses ?? {}).length > 0);
  let cantPrint = $derived(
    !!current &&
      (current.type === 'line' ||
        current.reference_kind === 'electronics' ||
        !!current.manufacturing_reference)
  );
  let supportsModifiers = $derived(
    !!current && current.type !== 'line' && !current.coupling_pin && !current.face_part_recipe && !current.track_recipe
  );
  let canParametricModify = $derived(
    !!current &&
      ['parametric', 'box', 'cylinder', 'extrusion'].includes(current.type) &&
      !current.coupling_pin &&
      !current.face_part_recipe
  );
  let historyCount = $derived(
    (current?.timeline?.features.length ?? 0) + (current?.cuts.length ?? 0)
  );

  $effect(() => {
    const id = selectedCadId;
    if (id !== lastSeenCadId) {
      lastSeenCadId = id;
      if (activeTab === 'modifiers' && !supportsModifiers) {
        activeTab = 'geometry';
      }
    }
  });

  $effect(() => {
    if (
      lastAddedFeatureId &&
      lastAddedFeatureId !== lastSeenFeatureId &&
      current?.timeline?.features.some((f) => f.id === lastAddedFeatureId)
    ) {
      lastSeenFeatureId = lastAddedFeatureId;
      activeTab = 'history';
    }
  });

  $effect(() => {
    if (activeTab !== 'history') {
      onActiveFeatureChange?.('');
    }
  });

  function openSketchInHistory() {
    activeTab = 'history';
    openSketchNonce += 1;
  }
</script>

{#if current}
  <div class="inspector-section">
    <div class="compact-head">
      <div class="head-name-row">
        <input
          type="color"
          class="color-chip"
          value={current.color}
          aria-label="Colore oggetto"
          title="Cambia colore"
          onchange={(e) => onPatchCad(current!.id, { color: e.currentTarget.value })}
        />
        <input
          class="name-input"
          value={current.name}
          aria-label="Nome oggetto"
          onchange={(e) => onPatchCad(current!.id, { name: e.currentTarget.value })}
        />
        <span class="type-pill">{cadTypeLabel(current.type, (current.mechanical_recipe as { kind?: string } | undefined)?.kind)}</span>
      </div>

      <div class="head-actions-row">
        <button
          type="button"
          class="check-pill"
          class:hidden-pill={!current.visible}
          onclick={() => onPatchCad(current!.id, { visible: !current!.visible })}
          title="Nascondi o mostra (H)"
        >
          {current.visible ? 'Visibile' : 'Invisibile'}
        </button>
        <button
          type="button"
          class="check-pill"
          class:trans-pill={opacity < 0.99}
          onclick={() => onSetOpacity(current!.id, opacity < 0.99 ? 1 : 0.25)}
          title="Alterna trasparenza (T)"
        >
          {opacity < 0.99 ? 'Opaco' : 'Trasparente'}
        </button>
        <label class="check print-pill">
          <input
            type="checkbox"
            checked={printIds.includes(current.id)}
            disabled={cantPrint}
            onchange={() => onTogglePrint(current!.id)}
          />
          Stampa
        </label>
        <button type="button" class="mini" onclick={() => onDuplicateCad(current!.id)}>Duplica</button>
        <button
          type="button"
          class="mini"
          disabled={busy || cantPrint}
          onclick={() => onExportSingle('stl', current!.id, current!.name)}
        >
          STL
        </button>
        <button
          type="button"
          class="mini"
          disabled={busy || cantPrint}
          onclick={() => onExportSingle('step', current!.id, current!.name)}
        >
          STEP
        </button>
        <button
          type="button"
          class="mini danger-btn"
          onclick={() => onRemoveCad(current!.id)}
          title="Elimina oggetto (Canc)"
        >
          Elimina
        </button>
      </div>

      <label class="opacity-row compact-opacity">
        <span>Opacità <b>{Math.round(opacity * 100)}%</b></span>
        <input
          type="range"
          min="0.1"
          max="1"
          step="0.05"
          value={opacity}
          oninput={(e) => onSetOpacity(current!.id, Number(e.currentTarget.value))}
        />
      </label>
    </div>

    {#if groupKey && groupMembers.length >= 2}
      <div class="group-action-bar">
        <div class="group-move-seg" role="group" aria-label="Modalità spostamento gruppo">
          <button type="button" class:active={moveWholeGroup} onclick={() => { if (!moveWholeGroup) onToggleMoveWholeGroup?.(); }}>Gruppo ({groupMembers.length})</button>
          <button type="button" class:active={!moveWholeGroup} onclick={() => { if (moveWholeGroup) onToggleMoveWholeGroup?.(); }}>Solo pezzo</button>
        </div>
        {#if terrariumRecipe(current)}
          <button type="button" class="mini" title="Pezzi da tagliare, con la forma e le misure dei giunti" onclick={() => workshop.showObject(current!)}>Distinta</button>
        {/if}
        {#if isEditableNest && onEditGroup}
          <button type="button" class="mini primary" onclick={() => onEditGroup!(groupKey!)}>Modifica…</button>
        {/if}
      </div>
    {/if}

    {#if isCastleGroup && onAddPartsToScene}
      <CastleRestyleCard {project} groupKey={groupKey!} {onAddPartsToScene} />
    {/if}

    <div class="tab-strip inspector-tabs" role="tablist" aria-label="Sezioni proprietà oggetto">
      <button
        type="button"
        role="tab"
        aria-selected={activeTab === 'geometry'}
        class:active={activeTab === 'geometry'}
        onclick={() => (activeTab = 'geometry')}
      >
        Posizioni
      </button>
      {#if supportsModifiers}
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === 'modifiers'}
          class:active={activeTab === 'modifiers'}
          onclick={() => (activeTab = 'modifiers')}
        >
          Modificatori
        </button>
      {/if}
      <button
        type="button"
        role="tab"
        aria-selected={activeTab === 'history'}
        class:active={activeTab === 'history'}
        onclick={() => (activeTab = 'history')}
      >
        Storico ({historyCount})
      </button>
    </div>

    {#if activeTab === 'geometry'}
      <ObjectGeometrySection
        {current}
        {onPatchCad}
        {onUpdateTimeline}
        {onOpenTool}
        onOpenSketch={current.timeline ? openSketchInHistory : undefined}
      />
    {:else if activeTab === 'modifiers' && supportsModifiers}
      <ObjectModifiersPanel
        {project}
        {current}
        {canParametricModify}
        {onAddModifier}
        {onAddPresetHole}
        {onAddBooleanHole}
        {onCut}
        {onPatchCad}
        {onOpenTool}
      />
    {:else}
      {#if current.timeline}
        <FeatureTimeline
          timeline={current.timeline}
          autoExpandId={lastAddedFeatureId}
          collapseBase={true}
          {openSketchNonce}
          hideAddBar={true}
          onRequestAdd={() => (activeTab = 'modifiers')}
          onActiveFeatureChange={(fid) => onActiveFeatureChange?.(activeTab === 'history' ? fid : '')}
          {onOpenTool}
          onChange={(timeline) => onUpdateTimeline(current!.id, timeline)}
        />
      {:else}
        <div class="empty-history">
          <p class="muted">
            Nessuna lavorazione parametrica applicata a questo oggetto.
          </p>
          {#if supportsModifiers}
            <button
              type="button"
              class="primary mini"
              onclick={() => (activeTab = 'modifiers')}
            >
              + Scegli un modificatore
            </button>
          {/if}
        </div>
      {/if}

      {#if current.cuts.length > 0}
        <div class="cuts-section">
          <h3>Tagli booleani ({current.cuts.length})</h3>
          {#each current.cuts as cutId (cutId)}
            <div class="row cut-row">
              <span style="flex:1">
                {project.cad_objects.find((o) => o.id === cutId)?.name ?? cutId}
              </span>
              <button
                type="button"
                class="mini"
                title="Rimuovi taglio booleano"
                onclick={() =>
                  onPatchCad(current!.id, { cuts: current!.cuts.filter((c) => c !== cutId) })}
              >
                ×
              </button>
            </div>
          {/each}
        </div>
      {/if}
    {/if}
  </div>
{:else if instance}
  <div class="inspector-section">
    <div class="compact-head">
      <div class="head-name-row">
        <input
          class="name-input"
          value={instance.label}
          aria-label="Etichetta componente"
          onchange={(e) => onPatchInstance(instance!.id, { label: e.currentTarget.value })}
        />
        <span class="type-pill">Elettronica</span>
      </div>

      <div class="head-actions-row">
        <button
          type="button"
          class="check-pill"
          class:hidden-pill={!instanceVisible}
          onclick={() => onToggleInstanceVisible(instance!.id)}
        >
          {instanceVisible ? 'Visibile' : 'Invisibile'}
        </button>
        <button
          type="button"
          class="check-pill"
          class:trans-pill={opacity < 0.99}
          onclick={() => onSetOpacity(instance!.id, opacity < 0.99 ? 1 : 0.25)}
        >
          {opacity < 0.99 ? 'Opaco' : 'Trasparente'}
        </button>
        <button
          type="button"
          class="mini danger-btn"
          onclick={() => onRemoveInstance(instance!.id)}
          title="Elimina componente (Canc)"
        >
          Elimina
        </button>
      </div>

      <label class="opacity-row compact-opacity">
        <span>Opacità <b>{Math.round(opacity * 100)}%</b></span>
        <input
          type="range"
          min="0.1"
          max="1"
          step="0.05"
          value={opacity}
          oninput={(e) => onSetOpacity(instance!.id, Number(e.currentTarget.value))}
        />
      </label>
    </div>

    {#if !hasSpatialPoses}
      <div class="section-head">
        <h3>Posizione (mm)</h3>
      </div>
      <div class="vec3-row">
        <label class="vec3-cell">
          <span class="axis-tag axis-x">X</span>
          <input
            type="number"
            step="0.5"
            value={instance.x}
            onchange={(e) => onPatchInstance(instance!.id, { x: Number(e.currentTarget.value) })}
          />
        </label>
        <label class="vec3-cell">
          <span class="axis-tag axis-y">Y</span>
          <input
            type="number"
            step="0.5"
            value={instance.y}
            onchange={(e) => onPatchInstance(instance!.id, { y: Number(e.currentTarget.value) })}
          />
        </label>
        <label class="vec3-cell">
          <span class="axis-tag axis-z">Z</span>
          <input
            type="number"
            step="0.5"
            value={instance.elevation ?? 0}
            onchange={(e) =>
              onPatchInstance(instance!.id, { elevation: Number(e.currentTarget.value) })}
          />
        </label>
      </div>

      <div class="inst-rot-row">
        <label class="inst-rot-label">
          Rotazione
          <select
            value={instance.rotation}
            onchange={(e) =>
              onPatchInstance(instance!.id, {
                rotation: Number(e.currentTarget.value) as Instance['rotation']
              })}
          >
            {#each [0, 90, 180, 270] as deg}
              <option value={deg}>{deg}°</option>
            {/each}
          </select>
        </label>
        <label class="check">
          <input
            type="checkbox"
            checked={!!instance.placement_locked}
            onchange={(e) =>
              onPatchInstance(instance!.id, { placement_locked: e.currentTarget.checked })}
          />
          Blocca
        </label>
      </div>
    {:else}
      <p class="warning">
        Posa spaziale 3D attiva: modifica la posizione dal pannello Assemblaggio 3D.
      </p>
    {/if}

    {#if component}
      <div class="section-head">
        <h3>Dimensioni (mm) · {component.name}</h3>
      </div>
      <div class="dim-grid cols-2">
        <label>
          Largh.
          <input
            type="number"
            step="0.5"
            min="0.1"
            value={component.width}
            onchange={(e) =>
              onPatchComponent(component!.id, { width: Number(e.currentTarget.value) })}
          />
        </label>
        <label>
          Lungh.
          <input
            type="number"
            step="0.5"
            min="0.1"
            value={component.length}
            onchange={(e) =>
              onPatchComponent(component!.id, { length: Number(e.currentTarget.value) })}
          />
        </label>
        <label>
          Alt.
          <input
            type="number"
            step="0.5"
            min="0.1"
            value={component.height}
            onchange={(e) =>
              onPatchComponent(component!.id, { height: Number(e.currentTarget.value) })}
          />
        </label>
        <label>
          PCB
          <input
            type="number"
            step="0.1"
            min="0.1"
            value={component.pcb_thickness}
            onchange={(e) =>
              onPatchComponent(component!.id, { pcb_thickness: Number(e.currentTarget.value) })}
          />
        </label>
      </div>
      <p class="muted compact-hint">{component.pins.length} pin · {component.ports.length} porte dichiarate.</p>
    {/if}

    <h3>Altre azioni</h3>
    <div class="action-grid">
      <button type="button" onclick={() => onOpenTool('quick-elec')}>Collega pin</button>
      <button type="button" onclick={() => onOpenTool('electronics')}>Layout 2D</button>
      <button type="button" onclick={() => onOpenTool('schematic')}>Schema</button>
      <button type="button" onclick={() => onOpenTool('smart')}>Smart Assembly</button>
      <button type="button" onclick={() => onOpenTool('assembly')}>Assemblaggio 3D</button>
      <button type="button" onclick={() => onOpenTool('quick-case')}>Contenitore circuito</button>
    </div>
  </div>
{:else}
  <div class="inspector-section">
    <p class="muted">
      Clicca un oggetto CAD o un componente nel viewport 3D (o nell’albero <b>Scena</b>) per
      selezionarlo, spostarlo con il gizmo, modificarne i parametri, aggiungere fori/guide o
      eliminarlo.
    </p>
    <h3>Azioni principali</h3>
    <div class="action-grid">
      <button type="button" onclick={() => onAction('add-box')}>+ Blocco</button>
      <button type="button" onclick={() => onAction('add-cylinder')}>+ Cilindro</button>
      <button type="button" onclick={() => onAction('add-parametric')}>+ Corpo parametrico</button>
      <button type="button" onclick={() => onOpenTool('sketch')}>Schizzo 2D</button>
      <button
        type="button"
        class="primary"
        disabled={busy}
        onclick={() => onAction('generate-enclosure')}
      >
        Genera Case
      </button>
      <button type="button" onclick={() => onOpenTool('quick-box')}>Scatola guidata</button>
      <button type="button" onclick={() => onOpenTool('quick-elec')}>Componenti e reti</button>
      <button type="button" onclick={() => onOpenTool('organic')}>Importa GLB 3D</button>
      <button type="button" onclick={() => onOpenTool('unified')}>Workflow AI</button>
      <button type="button" onclick={() => onOpenTool('quickstart')}>Percorsi guidati</button>
    </div>
  </div>
{/if}

<style>
  .group-action-bar { display: flex; align-items: center; justify-content: space-between; gap: 6px; flex-wrap: wrap; padding: 6px 8px; margin: 6px 0; background: #142230; border: 1px solid #355069; border-radius: 6px; }
  .group-move-seg { display: inline-flex; border: 1px solid #354a61; border-radius: 5px; overflow: hidden; }
  .group-move-seg button { border: 0; border-right: 1px solid #354a61; border-radius: 0; background: #1b2734; color: #bfd1e3; padding: 3px 8px; font-size: 10.5px; cursor: pointer; }
  .group-move-seg button:last-child { border-right: 0; }
  .group-move-seg button.active { background: #2d6156; color: #f1fcf9; font-weight: 600; }
</style>
