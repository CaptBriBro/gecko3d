<script lang="ts">
  import { onDestroy } from 'svelte';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import { emptyCommand, moduleDef, moduleName } from '$lib/editor/terrariumPlan';
  import { TerrariumDesign } from '$lib/editor/terrariumDesign.svelte';
  import { GUIDED_PATHS } from '$lib/workflow/guidedBuild';
  import TerrariumAddButton from '../terrarium/TerrariumAddButton.svelte';
  import TerrariumEquipmentPanel from '../terrarium/TerrariumEquipmentPanel.svelte';
  import TerrariumPrinter from '../terrarium/TerrariumPrinter.svelte';
  import TerrariumFramePanel from '../terrarium/TerrariumFramePanel.svelte';
  import TerrariumInteriorPanel from '../terrarium/TerrariumInteriorPanel.svelte';
  import TerrariumPresetPicker from '../terrarium/TerrariumPresetPicker.svelte';
  import TerrariumPreview from '../terrarium/TerrariumPreview.svelte';
  import TerrariumReport from '../terrarium/TerrariumReport.svelte';
  import TerrariumSidesPanel from '../terrarium/TerrariumSidesPanel.svelte';
  import TerrariumSizePanel from '../terrarium/TerrariumSizePanel.svelte';
  import TerrariumStackList from '../terrarium/TerrariumStackList.svelte';
  import TerrariumStackPins from '../terrarium/TerrariumStackPins.svelte';
  import GuidedSteps from './GuidedSteps.svelte';

  // Guided path "Costruisci un terrario": same panels as the builder, one topic per step,
  // with the live preview pinned from the first step.
  let {
    project,
    sceneMeshes = [],
    onAddToScene,
    onExit
  }: { project: Project; sceneMeshes?: Mesh[]; onAddToScene?: (parts: CadObject[], replaceGroupId?: string | null) => void; onExit?: () => void } = $props();

  const design = new TerrariumDesign(() => project, 'guide');
  onDestroy(() => design.dispose());
  let preset = $state('');
  let index = $state(0);
  const start = () =>
    design.load((c) => {
      preset = c.presets[0].id;
      return emptyCommand(c, c.presets[0].modules);
    });
  void start();

  let steps = GUIDED_PATHS.terrarium.steps;
  let stepId = $derived(steps[index]?.id ?? 'model');
  // an impossible design must be fixed where the user is; earlier steps stay reachable
  let issues = $derived(steps.map((_, i) => (i === index && design.problem ? design.problem : null)));
  let m = $derived(design.selected);
  /** modules the current step can edit */
  let choices = $derived(
    design.catalog && design.command
      ? design.command.modules.filter((x) => (stepId === 'sides' || stepId === 'equipment' ? moduleDef(design.catalog!, x.kind).features.includes(stepId) : true))
      : []
  );
  let current = $derived(choices.find((x) => x.id === m?.id) ?? choices[0] ?? null);
</script>

{#snippet preview()}<TerrariumPreview {design} height={260} />{/snippet}

{#if design.loadError}
  <div class="mech-inline-error" role="alert">Catalogo terrari non disponibile: {design.loadError} <button type="button" class="mini" onclick={() => void start()}>Riprova</button></div>
{:else if !design.catalog || !design.command}
  <div class="mech-empty">Caricamento del catalogo terrari…</div>
{:else}
  <div class="tg">
    <GuidedSteps path="terrarium" {index} {issues} {onExit} onIndex={(i) => (index = i)} pinned={preview}>
      {#if stepId === 'model'}
        <TerrariumPresetPicker presets={design.catalog.presets} value={preset} onPick={(id) => { if (id !== preset || !design.canUndo) { preset = id; design.usePreset(id); } }} />
      {:else if stepId === 'frame'}
        <TerrariumFramePanel catalog={design.catalog} frame={design.command.frame} onChange={(frame) => design.patch({ frame })} />
        <TerrariumPrinter {design} />
        {#if design.command.modules.length > 1}<TerrariumStackPins stack={design.command.stack} onChange={(stack) => design.patch({ stack })} />{/if}
      {:else if stepId === 'modules'}
        <TerrariumStackList {design} />
        {#if m}
          <h4>{moduleName(design.catalog, m)}</h4>
          {#key m.id}
            <TerrariumSizePanel {design} module={m} />
            <TerrariumInteriorPanel catalog={design.catalog} module={m} onChange={(p) => design.patchModule(p)} />
          {/key}
        {/if}
      {:else if stepId === 'sides' || stepId === 'equipment'}
        {#if current}
          <div class="tg-pick" role="radiogroup" aria-label="Quale pezzo">
            {#each choices as c (c.id)}<button type="button" role="radio" aria-checked={c.id === current.id} class:active={c.id === current.id} onclick={() => (design.selectedId = c.id)}>{moduleName(design.catalog, c)}</button>{/each}
          </div>
          {#key current.id}
            {#if stepId === 'sides'}
              <TerrariumSidesPanel catalog={design.catalog} module={current} onChange={(p) => design.patchModule(p, current.id)} />
            {:else}
              <TerrariumEquipmentPanel catalog={design.catalog} module={current} post={(current.frame ?? design.command.frame).post} onChange={(p) => design.patchModule(p, current.id)} />
            {/if}
          {/key}
        {:else}
          <p class="tg-none">Nessun pezzo può ospitare luci e sensori: aggiungi un vano terrario o un vano elettronica.</p>
        {/if}
      {:else}
        <TerrariumAddButton {design} {sceneMeshes} {onAddToScene} />
        {#if design.plan}<TerrariumReport {design} />{/if}
      {/if}
    </GuidedSteps>
  </div>
{/if}

<style>
  .tg {
    --c-gold: #7fd18c;
    --c-panel-2: #1b2820;
    --c-border: #35503b;
    --c-text-dim: #c3d6c6;
    --c-muted: #93a898;
    --c-stone: #dcecdf;
  }
  .tg-pick {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .tg-pick button {
    font-size: 11px;
  }
  .tg-pick .active {
    border-color: #7fd18c;
    background: #203526;
  }
  .tg-none {
    font-size: 11px;
    color: var(--muted);
  }
  h4 {
    margin: 6px 0 0;
    font-size: 12.5px;
  }
</style>
