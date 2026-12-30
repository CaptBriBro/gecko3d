<script lang="ts">
  import { terrariumRecipe, workshop } from '$lib/editor/workshop.svelte';
  import type { Project, CadObject, OrganicPlacement } from '$lib/models/project';
  import type { OrganicAsset } from '$lib/models/organic';
  import { builderToolForRecipe, type StudioToolId } from '$lib/editor/studioMenu';
  import { castlePartLabel, groupCadObjects } from '$lib/editor/groupHelpers';

  let {
    project,
    organicAssets = [],
    selectedCadId = '',
    selectedInstanceId = '',
    previewAssetId = '',
    printIds = [],
    hitIds = new Set<string>(),
    opacities = {},
    hiddenInstanceIds = new Set<string>(),
    onSelectCad,
    onSelectInstance,
    onToggleVisible,
    onToggleTransparent,
    onToggleInstanceVisible,
    onShowAllHidden,
    onTogglePrint,
    onRemoveCad,
    onRemoveInstance,
    onPreviewOrganic,
    onOpenTool,
    onContextMenu,
    onToggleExplodeGroup,
    onToggleGroupVisible,
    onRemoveGroup,
    moveWholeGroup = true,
    onToggleMoveWholeGroup,
    onEditGroup,
    organicPlacements = [],
    selectedGlbId = '',
    onAddGlbToScene,
    onSelectGlb,
    onToggleGlbVisible,
    onRemoveGlb,
    onUseDugVersion
  }: {
    project: Project;
    organicAssets?: OrganicAsset[];
    organicPlacements?: OrganicPlacement[];
    selectedGlbId?: string;
    onAddGlbToScene?: (asset: OrganicAsset) => void;
    onSelectGlb?: (id: string) => void;
    onToggleGlbVisible?: (id: string) => void;
    onRemoveGlb?: (id: string) => void;
    onUseDugVersion?: (id: string) => void;
    selectedCadId?: string;
    selectedInstanceId?: string;
    previewAssetId?: string;
    printIds?: string[];
    hitIds?: Set<string>;
    opacities?: Record<string, number>;
    hiddenInstanceIds?: Set<string>;
    onSelectCad: (id: string) => void;
    onSelectInstance: (id: string) => void;
    onToggleVisible: (id: string) => void;
    onToggleTransparent: (id: string) => void;
    onToggleInstanceVisible: (id: string) => void;
    onShowAllHidden: () => void;
    onTogglePrint: (id: string) => void;
    onRemoveCad: (id: string) => void;
    onRemoveInstance: (id: string) => void;
    onPreviewOrganic: (asset: OrganicAsset) => void;
    onOpenTool: (tool: StudioToolId) => void;
    onContextMenu?: (hit: { id: string; clientX: number; clientY: number }) => void;
    onToggleExplodeGroup?: (groupId: string) => void;
    onToggleGroupVisible?: (groupId: string) => void;
    onRemoveGroup?: (groupId: string) => void;
    moveWholeGroup?: boolean;
    onToggleMoveWholeGroup?: () => void;
    onEditGroup?: (groupId: string) => void;
  } = $props();

  let expandedGroups = $state<Set<string>>(new Set());
  let entries = $derived(groupCadObjects(project.cad_objects, printIds));

  function toggleGroupExpand(groupId: string) {
    const next = new Set(expandedGroups);
    if (next.has(groupId)) next.delete(groupId);
    else next.add(groupId);
    expandedGroups = next;
  }

  let hasHidden = $derived.by(() => {
    const cutIds = new Set(project.cad_objects.flatMap((o) => o.cuts ?? []));
    return (
      project.cad_objects.some((o) => !o.visible && !cutIds.has(o.id)) ||
      hiddenInstanceIds.size > 0
    );
  });
</script>

<aside class="outliner" aria-label="Albero scena">
  <div class="outliner-head">
    <span>SCENA</span>
    <button type="button" class="mini" onclick={() => onOpenTool('quickstart')}>Guidati</button>
  </div>

  <div class="outliner-scroll">
    <details open>
      <summary>
        <span>Oggetti CAD ({project.cad_objects.length})</span>
        {#if hasHidden}
          <button
            type="button"
            class="mini"
            onclick={(e) => {
              e.preventDefault();
              onShowAllHidden();
            }}
          >
            Mostra tutti
          </button>
        {/if}
      </summary>
      {#if project.cad_objects.length}
        {#snippet cadRow(o: CadObject, nested: boolean)}
          {@const isHit = hitIds.has(o.id)}
          {@const isTrans = (opacities[o.id] ?? 1) < 0.99}
          {@const cantPrint =
            o.type === 'line' || o.reference_kind === 'electronics' || !!o.manufacturing_reference}
          <div
            class="outliner-row"
            class:nested-row={nested}
            role="group"
            class:selected={selectedCadId === o.id}
            class:collision={isHit}
            class:hidden-item={!o.visible}
            oncontextmenu={(e) => {
              if (!onContextMenu) return;
              e.preventDefault();
              onSelectCad(o.id);
              onContextMenu({ id: o.id, clientX: e.clientX, clientY: e.clientY });
            }}
          >
            <button
              type="button"
              class="outliner-select"
              onclick={() => onSelectCad(o.id)}
              title={castlePartLabel(o) ?? o.name}
            >
              <span class="swatch" style:background={isHit ? '#df6e65' : o.color}></span>
              <span class="name">{o.name}</span>
              {#if o.timeline}<em class="badge">T</em>{/if}
              {#if isHit}<em class="badge warn">!</em>{/if}
            </button>
            <button
              type="button"
              class="icon-btn"
              class:active-trans={isTrans}
              title={isTrans ? 'Rendi opaco (100%)' : 'Rendi trasparente (25%)'}
              aria-label={`Trasparenza ${o.name}`}
              aria-pressed={isTrans}
              onclick={() => onToggleTransparent(o.id)}
            >
              <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
                <circle cx="8" cy="8" r="5.5" fill="none" stroke="currentColor" stroke-width="1.3" />
                <path d="M8 2.5A5.5 5.5 0 0 1 8 13.5Z" fill="currentColor" />
              </svg>
            </button>
            <button
              type="button"
              class="icon-btn"
              class:active-vis={!o.visible}
              title={o.visible ? 'Nascondi (invisibile)' : 'Mostra'}
              aria-label={`${o.visible ? 'Nascondi' : 'Mostra'} ${o.name}`}
              aria-pressed={!o.visible}
              onclick={() => onToggleVisible(o.id)}
            >
              {#if o.visible}
                <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
                  <path d="M1.5 8s2.4-4 6.5-4 6.5 4 6.5 4-2.4 4-6.5 4S1.5 8 1.5 8Z" fill="none" stroke="currentColor" stroke-width="1.3" />
                  <circle cx="8" cy="8" r="1.9" fill="currentColor" />
                </svg>
              {:else}
                <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
                  <path d="M2 2l12 12M6.2 4.3A6.9 6.9 0 0 1 8 4c4.1 0 6.5 4 6.5 4a11 11 0 0 1-2.2 2.6M4.2 5.9A11.3 11.3 0 0 0 1.5 8s2.4 4 6.5 4a6.6 6.6 0 0 0 2.5-.5" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" />
                </svg>
              {/if}
            </button>
            <input
              type="checkbox"
              class="print-check"
              title="Includi in esportazione STL/STEP"
              aria-label={`Stampa ${o.name}`}
              checked={printIds.includes(o.id)}
              disabled={cantPrint}
              onchange={() => onTogglePrint(o.id)}
            />
            <button
              type="button"
              class="icon-btn danger"
              title="Elimina oggetto"
              aria-label={`Elimina ${o.name}`}
              onclick={() => onRemoveCad(o.id)}
            >
              ×
            </button>
          </div>
        {/snippet}

        <div class="outliner-list">
          {#each entries as entry (entry.kind === 'group' ? entry.groupId : entry.obj.id)}
            {#if entry.kind === 'single'}
              {@render cadRow(entry.obj, false)}
            {:else}
              {@const isOpen = expandedGroups.has(entry.groupId)}
              {@const groupSelected = entry.parts.some((p) => p.id === selectedCadId)}
              {@const isEditableNest = !!builderToolForRecipe(entry.parts[0]?.mechanical_recipe as { kind?: string } | undefined)}
              <div class="outliner-group" class:group-open={isOpen}>
                <div class="outliner-row group-row" class:selected={groupSelected && !isOpen} class:hidden-item={!entry.allVisible && entry.anyHidden && entry.parts.every((p) => !p.visible)}>
                  <button
                    type="button"
                    class="outliner-select"
                    onclick={() => toggleGroupExpand(entry.groupId)}
                    title={`Espandi o comprimi ${entry.label} (${entry.parts.length} pezzi)`}
                  >
                    <span class="group-caret">{isOpen ? '▾' : '▸'}</span>
                    <span class="name"><b>{entry.label}</b></span>
                    <em class="badge group-count">{entry.parts.length}</em>
                  </button>
                  {#if onToggleMoveWholeGroup}
                    <button
                      type="button"
                      class="mini group-explode-btn"
                      class:active-explode={moveWholeGroup}
                      title={moveWholeGroup ? 'Modalità Gruppo: trascinando un pezzo sposti tutto il gruppo (clicca per passare a Singolo)' : 'Modalità Singolo: sposti solo il pezzo selezionato (clicca per passare a Gruppo)'}
                      onclick={() => onToggleMoveWholeGroup!()}
                    >
                      {moveWholeGroup ? 'Gruppo' : 'Singolo'}
                    </button>
                  {/if}
                  {#if terrariumRecipe(entry.parts[0])}
                    <button type="button" class="mini group-explode-btn" title="Distinta di taglio: forma e misure di ogni pezzo, giunti compresi" onclick={() => workshop.showScene(entry.parts)}>Distinta</button>
                  {/if}
                  {#if isEditableNest && onEditGroup}
                    <button
                      type="button"
                      class="mini group-explode-btn"
                      title="Riapri nel configuratore per modificare pareti, porte, scassi, magneti e dimensioni"
                      onclick={() => onEditGroup!(entry.groupId)}
                    >
                      Modifica
                    </button>
                  {/if}
                  {#if onToggleExplodeGroup}
                    <button
                      type="button"
                      class="mini group-explode-btn"
                      class:active-explode={entry.isExploded}
                      title={entry.isExploded ? 'Ricomponi i pezzi nella posa assemblata' : 'Esplodi i pezzi per ispezionarli'}
                      onclick={() => onToggleExplodeGroup!(entry.groupId)}
                    >
                      {entry.isExploded ? 'Ricomponi' : 'Esplodi'}
                    </button>
                  {/if}
                  {#if onToggleGroupVisible}
                    <button
                      type="button"
                      class="icon-btn"
                      class:active-vis={!entry.allVisible}
                      title={entry.allVisible ? 'Nascondi gruppo' : 'Mostra gruppo'}
                      onclick={() => onToggleGroupVisible!(entry.groupId)}
                    >
                      <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
                        <path d="M1.5 8s2.4-4 6.5-4 6.5 4 6.5 4-2.4 4-6.5 4S1.5 8 1.5 8Z" fill="none" stroke="currentColor" stroke-width="1.3" />
                        <circle cx="8" cy="8" r="1.9" fill="currentColor" />
                      </svg>
                    </button>
                  {/if}
                  {#if onRemoveGroup}
                    <button
                      type="button"
                      class="icon-btn danger"
                      title="Elimina tutto il gruppo"
                      onclick={() => onRemoveGroup!(entry.groupId)}
                    >
                      ×
                    </button>
                  {/if}
                </div>
                {#if isOpen}
                  <div class="group-children">
                    {#each entry.parts as part (part.id)}
                      {@render cadRow(part, true)}
                    {/each}
                  </div>
                {/if}
              </div>
            {/if}
          {/each}
        </div>
      {:else}
        <p class="outliner-empty">Ancora nessun pezzo. Scegli dai menù in alto che cosa costruire.</p>
      {/if}
    </details>

    <details open>
      <summary>
        <span>Componenti ({project.instances.length})</span>
        <button
          type="button"
          class="mini"
          onclick={(e) => {
            e.preventDefault();
            onOpenTool('quick-elec');
          }}
        >
          +
        </button>
      </summary>
      {#if project.instances.length}
        <div class="outliner-list">
          {#each project.instances as inst (inst.id)}
            {@const instHidden = hiddenInstanceIds.has(inst.id)}
            {@const instTrans = (opacities[inst.id] ?? 1) < 0.99}
            <div
              class="outliner-row"
              role="group"
              class:selected={selectedInstanceId === inst.id}
              class:hidden-item={instHidden}
              oncontextmenu={(e) => {
                if (!onContextMenu) return;
                e.preventDefault();
                onSelectInstance(inst.id);
                onContextMenu({ id: inst.id, clientX: e.clientX, clientY: e.clientY });
              }}
            >
              <button
                type="button"
                class="outliner-select"
                onclick={() => onSelectInstance(inst.id)}
                title={inst.label}
              >
                <span class="swatch" style:background="#4da189"></span>
                <span class="name">{inst.label}</span>
              </button>
              <button
                type="button"
                class="icon-btn"
                class:active-trans={instTrans}
                title={instTrans ? 'Rendi opaco (100%)' : 'Rendi trasparente (25%)'}
                aria-label={`Trasparenza ${inst.label}`}
                onclick={() => onToggleTransparent(inst.id)}
              >
                <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
                  <circle cx="8" cy="8" r="5.5" fill="none" stroke="currentColor" stroke-width="1.3" />
                  <path d="M8 2.5A5.5 5.5 0 0 1 8 13.5Z" fill="currentColor" />
                </svg>
              </button>
              <button
                type="button"
                class="icon-btn"
                class:active-vis={instHidden}
                title={instHidden ? 'Mostra' : 'Nascondi (invisibile)'}
                aria-label={`${instHidden ? 'Mostra' : 'Nascondi'} ${inst.label}`}
                onclick={() => onToggleInstanceVisible(inst.id)}
              >
                {#if !instHidden}
                  <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
                    <path d="M1.5 8s2.4-4 6.5-4 6.5 4 6.5 4-2.4 4-6.5 4S1.5 8 1.5 8Z" fill="none" stroke="currentColor" stroke-width="1.3" />
                    <circle cx="8" cy="8" r="1.9" fill="currentColor" />
                  </svg>
                {:else}
                  <svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true">
                    <path d="M2 2l12 12M6.2 4.3A6.9 6.9 0 0 1 8 4c4.1 0 6.5 4 6.5 4a11 11 0 0 1-2.2 2.6M4.2 5.9A11.3 11.3 0 0 0 1.5 8s2.4 4 6.5 4a6.6 6.6 0 0 0 2.5-.5" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" />
                  </svg>
                {/if}
              </button>
              <button
                type="button"
                class="icon-btn danger"
                title="Elimina componente"
                aria-label={`Elimina ${inst.label}`}
                onclick={() => onRemoveInstance(inst.id)}
              >
                ×
              </button>
            </div>
          {/each}
        </div>
      {:else}
        <p class="outliner-empty">Nessun componente elettronico.</p>
      {/if}
    </details>

    <details open={project.nets.length > 0}>
      <summary>
        <span>Reti ({project.nets.length})</span>
        <button
          type="button"
          class="mini"
          onclick={(e) => {
            e.preventDefault();
            onOpenTool('schematic');
          }}
        >
          Schema
        </button>
      </summary>
      {#if project.nets.length}
        <div class="outliner-list">
          {#each project.nets as net (net.id)}
            <div class="outliner-row">
              <button
                type="button"
                class="outliner-select"
                onclick={() => onOpenTool('electronics')}
                title={net.name}
              >
                <span class="swatch round" style:background={net.color}></span>
                <span class="name">{net.name}</span>
                <small class="count">{net.endpoints.length}</small>
              </button>
            </div>
          {/each}
        </div>
      {:else}
        <p class="outliner-empty">Nessun collegamento elettrico.</p>
      {/if}
    </details>

    <details open={organicAssets.length > 0}>
      <summary>
        <span>Modelli 3D · GLB ({organicAssets.length})</span>
        <button
          type="button"
          class="mini"
          onclick={(e) => {
            e.preventDefault();
            onOpenTool('organic');
          }}
        >
          Gestisci
        </button>
        <button type="button" class="mini" title="Genera un modello 3D da foto con Tripo" onclick={(e) => { e.preventDefault(); onOpenTool('tripo-generate'); }}>Da foto…</button>
      </summary>
      {#if organicPlacements.length}
        <p class="outliner-sub">In scena</p>
        <div class="outliner-list">
          {#each organicPlacements as pl (pl.id)}
            <div class="outliner-row" class:selected={selectedGlbId === pl.id}>
              <button type="button" class="outliner-select" onclick={() => onSelectGlb?.(pl.id)} title={`Seleziona ${pl.name} per spostarlo o ruotarlo`}>
                <span class="swatch" style:background="#e0a85a"></span>
                <span class="name">{pl.name}</span>
              </button>
              <button type="button" class="mini" title={pl.visible ? 'Nascondi' : 'Mostra'} onclick={() => onToggleGlbVisible?.(pl.id)}>{pl.visible ? '👁' : '◌'}</button>
              <button type="button" class="mini" title="Usa l'ultima versione scavata (guscio, vani, canali)" onclick={() => onUseDugVersion?.(pl.id)}>⤓</button>
              <button type="button" class="mini" title="Togli dalla scena" onclick={() => onRemoveGlb?.(pl.id)}>✕</button>
            </div>
          {/each}
        </div>
        <p class="outliner-sub">Archivio</p>
      {/if}
      {#if organicAssets.length}
        <div class="outliner-list">
          {#each organicAssets as asset (asset.id)}
            <div class="outliner-row" class:selected={previewAssetId === asset.id}>
              <button
                type="button"
                class="outliner-select"
                onclick={() => onPreviewOrganic(asset)}
                title={`Anteprima ${asset.name} (${asset.stage})`}
              >
                <span class="swatch" style:background="#78a9db"></span>
                <span class="name">{asset.name}</span>
                <em class="badge">{asset.stage.slice(0, 3)}</em>
              </button>
              {#if onAddGlbToScene}<button type="button" class="mini" title="Aggiungi alla scena 3D" onclick={() => onAddGlbToScene(asset)}>＋</button>{/if}
            </div>
          {/each}
        </div>
      {:else}
        <p class="outliner-empty">Nessun modello GLB importato.</p>
      {/if}
    </details>
  </div>
</aside>
