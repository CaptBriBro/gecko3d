<script lang="ts">
  import { onDestroy, untrack } from 'svelte';
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import { isTerrariumCommand, type TerrariumModuleKind } from '$lib/models/terrarium';
  import { addModule, emptyCommand, moduleDef, moduleName, withTub } from '$lib/editor/terrariumPlan';
  import { TerrariumDesign } from '$lib/editor/terrariumDesign.svelte';
  import TerrariumAddButton from './TerrariumAddButton.svelte';
  import TerrariumEquipmentPanel from './TerrariumEquipmentPanel.svelte';
  import TerrariumPrinter from './TerrariumPrinter.svelte';
  import TerrariumFramePanel from './TerrariumFramePanel.svelte';
  import TerrariumInteriorPanel from './TerrariumInteriorPanel.svelte';
  import TerrariumPresetPicker from './TerrariumPresetPicker.svelte';
  import TerrariumPreview from './TerrariumPreview.svelte';
  import TerrariumReport from './TerrariumReport.svelte';
  import TerrariumSidesPanel from './TerrariumSidesPanel.svelte';
  import TerrariumSizePanel from './TerrariumSizePanel.svelte';
  import TerrariumStackList from './TerrariumStackList.svelte';
  import TerrariumStackPins from './TerrariumStackPins.svelte';

  // Full editor: one component (from its menu item) or a whole stack, and "Modifica…" of a group in the scene.
  let {
    project,
    sceneMeshes = [],
    startWith = null,
    tubFirst = false,
    initialRecipe = null,
    editingGroupId = null,
    onAddToScene
  }: {
    project: Project;
    sceneMeshes?: Mesh[];
    startWith?: TerrariumModuleKind | null;
    /** start from a module that already has its sliding tub */
    tubFirst?: boolean;
    initialRecipe?: MechanicalCommand | null;
    editingGroupId?: string | null;
    onAddToScene: (parts: CadObject[], replaceGroupId?: string | null) => void;
  } = $props();

  const design = new TerrariumDesign(() => project, untrack(() => (editingGroupId ? '' : `builder-${tubFirst ? 'tub' : (startWith ?? 'all')}`)));
  onDestroy(() => design.dispose());
  void start();
  function start() {
    return design.load((catalog) => {
      const recipe = untrack(() => initialRecipe);
      if (editingGroupId && isTerrariumCommand(recipe)) return $state.snapshot(recipe) as typeof recipe;
      const kind = untrack(() => startWith);
      const modules = kind ? addModule(catalog, [], kind, null) : catalog.presets[0].modules;
      return emptyCommand(catalog, untrack(() => tubFirst) ? modules.map((x) => ({ ...x, ...withTub(catalog, x).patch })) : modules);
    });
  }

  type Tab = 'size' | 'inside' | 'sides' | 'equipment';
  let tab = $state<Tab>(untrack(() => (tubFirst ? 'inside' : 'size')));
  let m = $derived(design.selected);
  let features = $derived(design.catalog && m ? moduleDef(design.catalog, m.kind).features : []);
  let tabs = $derived<{ id: Tab; label: string }[]>([
    { id: 'size', label: 'Misure e posto' },
    ...(features.some((f) => ['drawers', 'lip', 'shelves', 'electronics', 'low_shelf'].includes(f)) ? [{ id: 'inside' as const, label: m?.kind === 'drawers' ? 'Cassetti' : 'Interno' }] : []),
    ...(features.includes('sides') ? [{ id: 'sides' as const, label: 'Finestre e pareti' }] : []),
    ...(features.includes('equipment') ? [{ id: 'equipment' as const, label: 'Luci e sensori' }] : [])
  ]);
  let tubSaid = $state('');
  /** sliding tub in the selected component: the side it leaves by is adapted */
  function addTub() {
    if (!design.catalog || !m) return;
    const r = withTub(design.catalog, $state.snapshot(m) as typeof m);
    design.patchModule(r.patch);
    tubSaid = r.said;
    tab = 'inside';
  }
  let shown = $derived(tabs.some((t) => t.id === tab) ? tab : 'size');
</script>

{#if design.loadError}
  <div class="mech-inline-error" role="alert">Catalogo terrari non disponibile: {design.loadError} <button type="button" class="mini" onclick={() => void start()}>Riprova</button></div>
{:else if !design.catalog || !design.command || !m}
  <div class="mech-empty">Caricamento del catalogo terrari…</div>
{:else}
  <div class="tb">
    <TerrariumPreview {design} />
    <TerrariumAddButton {design} {editingGroupId} {sceneMeshes} {onAddToScene} />

    {#if !editingGroupId && !startWith}
      <details><summary>Parti da un modello pronto</summary><TerrariumPresetPicker presets={design.catalog.presets} onPick={(id) => design.usePreset(id)} /></details>
    {/if}
    <details open><summary>Pezzi ({design.command.modules.length})</summary><TerrariumStackList {design} />
      {#if features.includes('tub') && !m.tub}<button type="button" class="tb-tub" onclick={addTub}>+ Vaschetta estraibile in «{moduleName(design.catalog, m)}»</button>{/if}
    </details>

    <section class="tb-module">
      <h4>{moduleName(design.catalog, m)}</h4>
      <div class="mech-seg" role="tablist" aria-label="Cosa modificare">
        {#each tabs as t (t.id)}<button type="button" role="tab" aria-selected={t.id === shown} class:active={t.id === shown} onclick={() => (tab = t.id)}>{t.label}</button>{/each}
      </div>
      {#key m.id}
        {#if shown === 'size'}
          <TerrariumSizePanel {design} module={m} />
        {:else if shown === 'inside'}
          {#if tubSaid && m.tub}<p class="tb-said" role="status">{tubSaid}</p>{/if}
          <TerrariumInteriorPanel catalog={design.catalog} module={m} onChange={(p) => design.patchModule(p)} />
        {:else if shown === 'sides'}
          <TerrariumSidesPanel catalog={design.catalog} module={m} onChange={(p) => design.patchModule(p)} />
        {:else}
          <TerrariumEquipmentPanel catalog={design.catalog} module={m} post={(m.frame ?? design.command.frame).post} onChange={(p) => design.patchModule(p)} />
        {/if}
      {/key}
    </section>

    <details><summary>Telaio e giunti</summary><TerrariumFramePanel catalog={design.catalog} frame={design.command.frame} onChange={(frame) => design.patch({ frame })} /><TerrariumPrinter {design} />{#if design.command.modules.length > 1}<TerrariumStackPins stack={design.command.stack} onChange={(stack) => design.patch({ stack })} />{/if}</details>
    {#if design.plan}<details><summary>Distinta, ferramenta e note</summary><TerrariumReport {design} /></details>{/if}
  </div>
{/if}

<style>
  .tb {
    display: flex;
    flex-direction: column;
    gap: 8px;
    --c-gold: #7fd18c;
    --c-panel-2: #1b2820;
    --c-border: #35503b;
    --c-text-dim: #c3d6c6;
    --c-muted: #93a898;
    --c-stone: #dcecdf;
  }
  summary {
    cursor: pointer;
    font-size: 12px;
    font-weight: 600;
    margin-bottom: 4px;
  }
  .tb-tub {
    margin-top: 6px;
    font-size: 11px;
  }
  .tb-said {
    margin: 0;
    font-size: 11px;
    color: #f4d38d;
  }
  h4 {
    margin: 0 0 4px;
    font-size: 12.5px;
  }
  .tb-module {
    border: 1px solid #35503b;
    border-radius: 8px;
    padding: 8px;
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
</style>
