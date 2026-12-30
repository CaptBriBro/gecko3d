<script lang="ts">
  import type { ModifierKind, StudioToolId, TransformMode } from '$lib/editor/studioMenu';

  let {
    id,
    x,
    y,
    isCad,
    isTransparent = false,
    canParametricModify = false,
    canRestyle = false,
    onRestyle,
    onCutList,
    onClose,
    onTransformMode,
    onToggleTransparent,
    onToggleVisible,
    onAddModifier,
    onAddPresetHole,
    onAddBooleanHole,
    onOpenTool,
    onDuplicate,
    onRemove
  }: {
    id: string;
    x: number;
    y: number;
    isCad: boolean;
    isTransparent?: boolean;
    canParametricModify?: boolean;
    /** castle group (castle / structure / bricks): «Cambia stile…» */
    canRestyle?: boolean;
    onRestyle?: (id: string) => void;
    /** part of a terrarium: its drawing with the joints */
    onCutList?: () => void;
    onClose: () => void;
    onTransformMode: (mode: TransformMode) => void;
    onToggleTransparent: (id: string) => void;
    onToggleVisible: (id: string) => void;
    onAddModifier: (id: string, kind: ModifierKind) => void;
    onAddPresetHole: (id: string, diameter: number) => void;
    onAddBooleanHole: (id: string) => void;
    onOpenTool: (tool: StudioToolId) => void;
    onDuplicate: (id: string) => void;
    onRemove: (id: string) => void;
  } = $props();

  const quickMods: { kind: ModifierKind; label: string }[] = [
    { kind: 'hole', label: '+ Foro' },
    { kind: 'pocket', label: '+ Tasca / Guida' },
    { kind: 'box_add', label: '+ Aggiungi XYZ' },
    { kind: 'box_cut', label: '+ Taglio XYZ' },
    { kind: 'boss', label: '+ Supporto' },
    { kind: 'fillet', label: '+ Raccordo' },
    { kind: 'chamfer', label: '+ Smusso' },
    { kind: 'shell', label: '+ Svuotamento' },
    { kind: 'shaft_bore', label: '+ Foro albero' },
    { kind: 'thread_cut', label: '+ Filetto int.' }
  ];

  const holePresets = [
    { label: 'M2', d: 2.2 },
    { label: 'M3', d: 3.2 },
    { label: 'M4', d: 4.2 },
    { label: 'M5', d: 5.2 }
  ];

  let left = $derived(
    typeof window !== 'undefined' ? Math.max(8, Math.min(x, window.innerWidth - 278)) : x
  );
  let top = $derived(
    typeof window !== 'undefined' ? Math.max(8, Math.min(y, window.innerHeight - 430)) : y
  );
</script>

<div
  class="context-menu"
  role="menu"
  tabindex="-1"
  style={`left:${left}px;top:${top}px`}
  onpointerdown={(e) => e.stopPropagation()}
  oncontextmenu={(e) => e.preventDefault()}
>
  <div class="ctx-transform-row">
    <button type="button" onclick={() => { onTransformMode('translate'); onClose(); }}>Sposta</button>
    {#if isCad}
      <button type="button" onclick={() => { onTransformMode('resize'); onClose(); }}>Allunga</button>
    {/if}
    <button type="button" onclick={() => { onTransformMode('rotate'); onClose(); }}>Ruota</button>
    {#if isCad}
      <button type="button" onclick={() => { onTransformMode('scale'); onClose(); }}>Scala</button>
    {/if}
  </div>

  <hr />
  <button type="button" onclick={() => { onToggleTransparent(id); onClose(); }}>
    {isTransparent ? 'Rendi opaco (100%)' : 'Rendi trasparente (25%)'}
  </button>
  <button type="button" onclick={() => { onToggleVisible(id); onClose(); }}>
    Nascondi (invisibile)
  </button>

  {#if isCad && canRestyle && onRestyle}
    <button type="button" onclick={() => { onRestyle(id); onClose(); }}>Cambia stile…</button>
  {/if}

  {#if onCutList}
    <button type="button" onclick={() => { onCutList(); onClose(); }}>Misure e giunti di questo pezzo…</button>
  {/if}

  {#if isCad}
    <hr />
    <div class="ctx-section-title">Modificatori</div>
    {#if canParametricModify}
      <div class="ctx-holes-row">
        <span class="muted">Fori vite:</span>
        {#each holePresets as preset (preset.label)}
          <button
            type="button"
            class="mini"
            onclick={() => { onAddPresetHole(id, preset.d); onClose(); }}
          >
            {preset.label}
          </button>
        {/each}
      </div>
      <div class="ctx-mod-grid">
        {#each quickMods as mod (mod.kind)}
          <button
            type="button"
            onclick={() => { onAddModifier(id, mod.kind); onClose(); }}
          >
            {mod.label}
          </button>
        {/each}
      </div>
    {/if}
    <div class="ctx-mod-grid">
      <button type="button" onclick={() => { onAddBooleanHole(id); onClose(); }}>+ Foro booleano</button>
      <button type="button" onclick={() => { onOpenTool('face-attach'); onClose(); }}>Su faccia…</button>
      <button type="button" onclick={() => { onOpenTool('face-couple'); onClose(); }}>Accoppia…</button>
      <button type="button" onclick={() => { onOpenTool('joints'); onClose(); }}>Giunzione…</button>
    </div>

    <hr />
    <div class="ctx-transform-row">
      <button type="button" onclick={() => { onDuplicate(id); onClose(); }}>Duplica</button>
      <button type="button" class="danger" onclick={() => { onRemove(id); onClose(); }}>Elimina</button>
    </div>
  {:else}
    <hr />
    <button type="button" class="danger" onclick={() => { onRemove(id); onClose(); }}>Elimina componente</button>
  {/if}
</div>
