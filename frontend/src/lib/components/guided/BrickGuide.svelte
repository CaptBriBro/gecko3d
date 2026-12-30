<script lang="ts">
  import type { CadObject, Project } from '$lib/models/project';
  import {
    DEFAULT_MASONRY,
    defaultBrickCommand,
    type CastleBrickCommand,
    type CastleCatalog,
    type CastleCatalogEntry,
    type Masonry
  } from '$lib/models/castle';
  import { emptyCastleCatalog, brickFromEntry, entryOutline, loadCastleCatalog } from '$lib/editor/castlePlan';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import { brickForEmbedding, designedBrick } from '$lib/stores/castleBrick';
  import { GUIDED_PATHS, brickStepIssue } from '$lib/workflow/guidedBuild';
  import CastleBrickPanel from '../castle/CastleBrickPanel.svelte';
  import CastleMasonryPanel from '../castle/CastleMasonryPanel.svelte';
  import CastleVariantStrip from '../castle/CastleVariantStrip.svelte';
  import CastleBrickLivePreview from '../castle/CastleBrickLivePreview.svelte';
  import GuidedResult from './GuidedResult.svelte';
  import FitsPanel from '../fits/FitsPanel.svelte';
  import { effectiveFits } from '$lib/models/fits';
  import GuidedSteps from './GuidedSteps.svelte';

  // Guided path "Disegna un mattone": shape → modifiers → variants → print.
  // The finished design is shared with castles through the castleBrick store.
  let {
    project,
    onAddToScene,
    onExit,
    onUseInCastle
  }: {
    project: Project;
    onAddToScene?: (parts: CadObject[], replaceGroupId?: string | null) => void;
    onExit?: () => void;
    /** open the castle guide after saving the brick */
    onUseInCastle?: () => void;
  } = $props();

  let catalog = $state<CastleCatalog>(emptyCastleCatalog());
  let loading = $state(true);
  let loadError = $state('');
  let index = $state(0);
  let brick = $state<CastleBrickCommand>({ ...defaultBrickCommand('', DEFAULT_MASONRY), variants: 4 });
  let saved = $state(false);

  async function load(force = false) {
    loading = true;
    loadError = '';
    try {
      catalog = await loadCastleCatalog(force);
      if (!brick.shape) {
        const first = catalog.bricks.find((b) => b.id !== 'custom');
        if (first) pick(first);
        else brick = { ...brick, shape: 'custom', outline: [[0, 0], [16, 0], [16, 8], [0, 8]] };
      }
    } catch (e) {
      loadError = formatMechanicalError(e);
    } finally {
      loading = false;
    }
  }
  void load();

  function patch(p: Partial<CastleBrickCommand>) {
    brick = { ...brick, ...p };
    saved = false;
  }

  function pick(e: CastleCatalogEntry) {
    const next = brickFromEntry(brick, e);
    if (e.id === 'custom') {
      const m = brick.masonry.module;
      next.outline = entryOutline(e) ?? [[0, 0], [next.length * m, 0], [next.length * m, next.depth * m], [0, next.depth * m]];
    }
    brick = { ...next, variants: brick.variants };
    saved = false;
  }

  function patchMasonry(p: Partial<Masonry>) {
    patch({ masonry: { ...brick.masonry, ...p } });
  }

  function newSeed() {
    let seed = brick.masonry.seed;
    while (seed === brick.masonry.seed) seed = Math.floor(Math.random() * 99_999) + 1;
    patchMasonry({ seed });
  }

  function save() {
    designedBrick.set(brickForEmbedding($state.snapshot(brick) as CastleBrickCommand));
    saved = true;
  }

  let ids = $derived(catalog.bricks.map((b) => b.id));
  let issues = $derived(GUIDED_PATHS.brick.steps.map((s) => brickStepIssue(s.id, brick, ids)));
  let stepId = $derived(GUIDED_PATHS.brick.steps[index]?.id ?? 'shape');
</script>

<div class="bg">
  <GuidedSteps path="brick" theme="castle" {index} {issues} {onExit} onIndex={(i) => (index = i)}>
    {#snippet pinned()}
      {#if !loading && !loadError}
        <CastleBrickLivePreview {project} {brick} blocked={issues[0] ?? issues[1] ?? ''} height={stepId === 'variants' ? 180 : 230} />
      {/if}
    {/snippet}
    {#if loadError}
      <div class="mech-inline-error" role="alert">Catalogo mattoni non disponibile: {loadError} <button type="button" class="mini" onclick={() => load(true)}>Riprova</button></div>
    {:else if loading}
      <div class="mech-empty">Caricamento del catalogo mattoni…</div>
    {:else if stepId === 'shape'}
      <CastleBrickPanel {brick} bricks={catalog.bricks} modifierDefs={catalog.modifiers} modifierPresets={catalog.modifier_presets} brickSets={catalog.brick_sets} sections={['shape']} onChange={patch} onPickShape={pick} />
    {:else if stepId === 'modifiers'}
      <CastleBrickPanel {brick} bricks={catalog.bricks} modifierDefs={catalog.modifiers} modifierPresets={catalog.modifier_presets} brickSets={catalog.brick_sets} sections={['modifiers']} onChange={patch} onPickShape={pick} />
      <details class="bg-adv">
        <summary>Aspetto della pietra</summary>
        <CastleMasonryPanel masonry={brick.masonry} finishes={false} onChange={patchMasonry} />
      </details>
    {:else if stepId === 'variants'}
      <CastleVariantStrip {project} {brick} height={220} onCount={(n) => patch({ variants: n })} onNewSeed={newSeed} />
    {:else if stepId === 'advanced'}
      <p class="bg-note">Facoltativo: gioco di perni, bottoncini e lingue fra i mattoni.</p>
      <FitsPanel
        value={brick.fits ?? null}
        projectDefault={project.fits ?? null}
        {project}
        couponKit="castle"
        open
        onChange={(f) => patch({ fits: f })}
        onAddToScene={onAddToScene ? (parts) => onAddToScene?.(parts, null) : undefined}
      />
    {:else if stepId === 'print'}
      <CastleBrickPanel {brick} bricks={catalog.bricks} modifierDefs={catalog.modifiers} modifierPresets={catalog.modifier_presets} brickSets={catalog.brick_sets} sections={['print']} onChange={patch} onPickShape={pick} />
      <GuidedResult
        {project}
        commands={[{ ...brick, fits: effectiveFits(brick.fits, project.fits) }]}
        layout={brick.layout === 'print' ? 'print' : 'assembly'}
        title={`Mattone · ${brick.variants} ${brick.variants === 1 ? 'variante' : 'varianti'}`}
        addLabel="Aggiungi i mattoni alla scena"
        onLayout={(l) => patch({ layout: l })}
        {onAddToScene}
      />
      <div class="bg-save">
        <button type="button" onclick={save}>{saved ? '✓ Salvato come «il mio mattone»' : 'Salva come «il mio mattone»'}</button>
        {#if onUseInCastle}<button type="button" class="primary" onclick={() => { save(); onUseInCastle?.(); }}>Usalo in un castello →</button>{/if}
      </div>
      <p class="bg-note">«Il mio mattone» compare nei castelli con il pulsante «Usa il mio mattone».</p>
    {/if}
  </GuidedSteps>
</div>

<style>
  .bg {
    --pl-accent: #e6b04f;
    --pl-from: #a8322d;
    --pl-bg: #211910;
    --pl-line: #4a3b2a;
    --pl-track: #3a2d1f;
    color: #f3e6cf;
  }
  .bg-adv {
    padding: 5px 8px;
    border: 1px solid #4a3b2a;
    border-radius: 6px;
    background: #211910;
    font-size: 11px;
  }
  .bg-adv summary {
    cursor: pointer;
    color: #e6b04f;
    font-weight: 600;
  }
  .bg-save {
    display: flex;
    gap: 6px;
  }
  .bg-save button {
    flex: 1;
  }
  .bg-note {
    margin: 0;
    font-size: 10.5px;
    color: #c9b48f;
  }
</style>
