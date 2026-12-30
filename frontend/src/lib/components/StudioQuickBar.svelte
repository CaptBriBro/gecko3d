<script lang="ts">
  import type {
    StudioActionId,
    StudioToggleId,
    StudioToolId,
    TransformMode
  } from '$lib/editor/studioMenu';

  let {
    busy = false,
    printCount = 0,
    hasSelection = false,
    canUndo = false,
    canRedo = false,
    showCode = false,
    activeTool,
    transformMode,
    toggles,
    onAction,
    onTool,
    onToggle,
    onTransformMode,
    onDeleteSelected,
    onUndo,
    onRedo,
    onToggleCode
  }: {
    busy?: boolean;
    printCount?: number;
    hasSelection?: boolean;
    canUndo?: boolean;
    canRedo?: boolean;
    showCode?: boolean;
    activeTool: StudioToolId;
    transformMode: TransformMode;
    toggles: Record<StudioToggleId, boolean>;
    onAction: (id: StudioActionId) => void;
    onTool: (id: StudioToolId) => void;
    onToggle: (id: StudioToggleId) => void;
    onTransformMode: (mode: TransformMode) => void;
    onDeleteSelected: () => void;
    onUndo: () => void;
    onRedo: () => void;
    onToggleCode: () => void;
  } = $props();
</script>

<div class="quick-bar" role="toolbar" aria-label="Azioni rapide Editor 3D">
  <div class="qb-group">
    <button type="button" disabled={!canUndo || busy} onclick={onUndo} title="Annulla (Ctrl/Cmd+Z)">↶</button>
    <button type="button" disabled={!canRedo || busy} onclick={onRedo} title="Ripeti (Ctrl/Cmd+Shift+Z)">↷</button>
  </div>

  <div class="qb-sep" aria-hidden="true"></div>

  <div class="qb-group">
    <span class="qb-label">Trasforma</span>
    <button type="button" class:toggled={transformMode === 'select'} onclick={() => onTransformMode('select')} title="Solo selezione (Q)">Sel</button>
    <button type="button" class:toggled={transformMode === 'translate'} onclick={() => onTransformMode('translate')} title="Sposta con frecce o allunga dai lati (G/W)">Sposta</button>
    <button type="button" class:toggled={transformMode === 'resize'} onclick={() => onTransformMode('resize')} title="Allunga o accorcia dalle facce (D)">Allunga</button>
    <button type="button" class:toggled={transformMode === 'rotate'} onclick={() => onTransformMode('rotate')} title="Ruota nel 3D (R/E)">Ruota</button>
    <button type="button" class:toggled={transformMode === 'scale'} onclick={() => onTransformMode('scale')} title="Scala nel 3D (S)">Scala</button>
    <button type="button" class="danger-btn" disabled={!hasSelection || busy} onclick={onDeleteSelected} title="Elimina selezione (Canc)">Elimina</button>
  </div>

  <div class="qb-sep" aria-hidden="true"></div>

  <div class="qb-group">
    <span class="qb-label">Crea</span>
    <button type="button" onclick={() => onAction('add-box')}>+ Blocco</button>
    <button type="button" onclick={() => onAction('add-cylinder')}>+ Cilindro</button>
    <button type="button" onclick={() => onAction('add-sphere')}>+ Sfera</button>
    <button type="button" onclick={() => onAction('add-cone')}>+ Cono</button>
    <button type="button" onclick={() => onAction('add-parametric')}>+ Parametrico</button>
    <button
      type="button"
      class:toggled={activeTool === 'sketch'}
      onclick={() => onTool('sketch')}
    >
      Schizzo 2D
    </button>
  </div>

  <div class="qb-sep" aria-hidden="true"></div>

  <div class="qb-group">
    <span class="qb-label">Case</span>
    <button
      type="button"
      class="primary"
      disabled={busy}
      onclick={() => onAction('generate-enclosure')}
    >
      {busy ? 'Calcolo…' : 'Genera Case'}
    </button>
    <button
      type="button"
      disabled={busy || printCount === 0}
      onclick={() => onAction('export-stl')}
    >
      STL ({printCount})
    </button>
    <button
      type="button"
      disabled={busy || printCount === 0}
      onclick={() => onAction('export-step')}
    >
      STEP
    </button>
  </div>

  <div class="qb-sep" aria-hidden="true"></div>

  <div class="qb-group">
    <span class="qb-label">Vista</span>
    <button
      type="button"
      class:toggled={toggles['face-mode']}
      aria-pressed={toggles['face-mode']}
      onclick={() => onToggle('face-mode')}
      title="Attiva selezione faccia planare nel 3D"
    >
      Faccia
    </button>
    <button
      type="button"
      class:toggled={toggles['show-assembly']}
      aria-pressed={toggles['show-assembly']}
      onclick={() => onToggle('show-assembly')}
      title="Mostra overlay STEP e cablaggi"
    >
      Elettronica 3D
    </button>
    <button
      type="button"
      class:toggled={toggles['highlight-interferences']}
      aria-pressed={toggles['highlight-interferences']}
      onclick={() => onToggle('highlight-interferences')}
      title="Evidenzia solidi in collisione in rosso"
    >
      Collisioni
    </button>
    <button type="button" onclick={() => onAction('view-fit')}>Inquadra</button>
  </div>

  <div class="qb-sep qb-spacer" aria-hidden="true"></div>

  <div class="qb-group">
    <button
      type="button"
      class:toggled={showCode}
      aria-pressed={showCode}
      onclick={onToggleCode}
      title="Mostra/nascondi codice Python e JSON live della vista 3D"
    >
      &lt;/&gt; Codice
    </button>
    <button
      type="button"
      class:toggled={toggles['show-outliner']}
      aria-pressed={toggles['show-outliner']}
      onclick={() => onToggle('show-outliner')}
    >
      Scena
    </button>
    <button
      type="button"
      class:toggled={toggles['show-inspector']}
      aria-pressed={toggles['show-inspector']}
      onclick={() => onToggle('show-inspector')}
    >
      Strumenti
    </button>
  </div>
</div>
