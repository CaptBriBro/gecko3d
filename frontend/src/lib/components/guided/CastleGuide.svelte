<script lang="ts">
  import { untrack } from 'svelte';
  import type { CadObject, Project } from '$lib/models/project';
  import {
    BUILD_META,
    defaultLayoutCommand,
    defaultStructureCommand,
    type CastleBuild,
    type CastleCatalog,
    type CastleCatalogEntry,
    type CastleLayoutCommand,
    type CastleServices
  } from '$lib/models/castle';
  import { emptyCastleCatalog, decorKind, isDecorEntry, isTowerEntry, loadCastleCatalog, structureFromEntry, structureGlyphKind } from '$lib/editor/castlePlan';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import {
    CASTLE_DECOR_CHOICES,
    CASTLE_SIZES,
    CASTLE_STYLES,
    GUIDED_PATHS,
    autoDecor,
    castleGuideCommand,
    castleGuideDefaults,
    castleStepIssue,
    type CastleGuideDraft,
    type CastleSizeId,
    type CastleStyleId
  } from '$lib/workflow/guidedBuild';
  import CastleBrickSelector from '../castle/CastleBrickSelector.svelte';
  import CastleChoice from '../castle/CastleChoice.svelte';
  import CastleIcon from '../castle/CastleIcon.svelte';
  import CastleQuickPanel from '../castle/CastleQuickPanel.svelte';
  import CastleServicesPanel from '../castle/CastleServicesPanel.svelte';
  import GuidedResult from './GuidedResult.svelte';
  import CastleStyleChooser from '../castle/CastleStyleChooser.svelte';
  import { restyleCommand, styleById } from '$lib/editor/castleStyles';
  import FitsPanel from '../fits/FitsPanel.svelte';
  import GuidedSteps from './GuidedSteps.svelte';
  import { get } from 'svelte/store';
  import PrintBedPanel from '../fits/PrintBedPanel.svelte';
  import type { Fits } from '$lib/models/fits';
  import { bedError, bedLabel, effectivePrintBed, type PrintBed } from '$lib/models/printBed';
  import { printBedDefault, savePrintBedDefault } from '$lib/stores/printBed';

  // Guided path "Costruisci un castello": style & size → perimeter → towers/gate/keep
  // → brick → services & moat → decor → preview & print. Steps reuse the quick
  // build panels (one section each) and send a regular castle_layout 'quick'.
  let {
    project,
    initialStyle = 'fiabesco',
    onAddToScene,
    onExit,
    onOpenBrickGuide,
    onOpenBuilder
  }: {
    project: Project;
    initialStyle?: CastleStyleId;
    onAddToScene?: (parts: CadObject[], replaceGroupId?: string | null) => void;
    onExit?: () => void;
    onOpenBrickGuide?: () => void;
    onOpenBuilder?: () => void;
  } = $props();

  let catalog = $state<CastleCatalog>(emptyCastleCatalog());
  let loading = $state(true);
  let loadError = $state('');
  let index = $state(0);
  let draft = $state<CastleGuideDraft>(castleGuideDefaults(untrack(() => initialStyle), 'small', defaultLayoutCommand(), 'round_tower'));
  /** perimeter edited by hand: changing style keeps it */
  let touchedPerimeter = $state(false);

  function towerFor(style: CastleStyleId): string {
    const towers = catalog.structures.filter(isTowerEntry);
    if (!towers.length) return 'round_tower';
    const want = style === 'classico' ? ['tower_square', 'tower_round'] : ['tower_round', 'tower_square'];
    for (const k of want) {
      const t = towers.find((x) => structureGlyphKind(x.id, x.group) === k);
      if (t) return t.id;
    }
    return towers[0].id;
  }

  async function load(force = false) {
    loading = true;
    loadError = '';
    try {
      catalog = await loadCastleCatalog(force);
      reset(draft.style, draft.size);
    } catch (e) {
      loadError = formatMechanicalError(e);
    } finally {
      loading = false;
    }
  }
  void load();

  let decorEntries = $derived(catalog.structures.filter(isDecorEntry));
  let decorAvailable = $derived(new Set(decorEntries.map((e) => decorKind(e.id, e.group)).filter((k): k is NonNullable<typeof k> => !!k)));

  function placeDecor() {
    const m = draft.layout.masonry;
    draft.layout.items = autoDecor(
      draft.layout.quick,
      draft.decor,
      decorEntries,
      (e) => decorKind(e.id, e.group),
      (e, x, y, rotation) => ({ structure: structureFromEntry(defaultStructureCommand(e.id, m), e), x, y, rotation }),
      m.module
    );
  }

  function reset(style: CastleStyleId, size: CastleSizeId) {
    const keep = touchedPerimeter ? draft.layout.quick : null;
    const next = castleGuideDefaults(style, size, defaultLayoutCommand(), towerFor(style));
    if (keep) next.layout.quick = { ...next.layout.quick, perimeter: keep.perimeter, closed: keep.closed, gate_edge: keep.gate_edge };
    next.layout.quick.brick = draft.layout.quick.brick ?? null;
    draft = next;
    placeDecor();
  }

  function patchLayout(p: Partial<CastleLayoutCommand>) {
    if (p.quick && p.quick.perimeter !== draft.layout.quick.perimeter) touchedPerimeter = true;
    const quickChanged = !!p.quick;
    Object.assign(draft.layout, p);
    // decor follows the walls unless the user moved decor by hand in this step
    if (quickChanged && !p.items) placeDecor();
  }

  function toggleDecor(id: string) {
    draft.decor = draft.decor.includes(id) ? draft.decor.filter((d) => d !== id) : [...draft.decor, id];
    placeDecor();
  }

  let issues = $derived(GUIDED_PATHS.castle.steps.map((s) => castleStepIssue(s.id, draft)));
  let stepId = $derived(GUIDED_PATHS.castle.steps[index]?.id ?? 'style');
  // look of the finished castle: the guide's style by default, any catalogue style at the end
  let lookStyle = $state<string | null>(null);
  let look = $derived(styleById(catalog.styles ?? [], lookStyle ?? draft.style));
  // print volume: the user's printer; the 120 cm habitat castle splits on its own until the box is touched
  let printBed = $state<PrintBed>({ ...get(printBedDefault) });
  let bedTouched = $state(false);
  let bigCastle = $derived(draft.size === 'habitat');
  let bed = $derived(effectivePrintBed(printBed, bedTouched, bigCastle));
  let bedProblem = $derived(bedError(bed.bed));
  function changePrintBed(pb: PrintBed) {
    bedTouched = bedTouched || pb.fit !== bed.fit;
    printBed = { ...pb };
  }
  // plain copies: restyleCommand structuredClones the command (Svelte proxies cannot be cloned)
  let baseCommand = $derived(castleGuideCommand($state.snapshot(draft) as CastleGuideDraft, ($state.snapshot(project.fits) as Fits | undefined) ?? null, bedProblem ? null : ($state.snapshot(bed) as PrintBed)));
  let command = $derived(look ? restyleCommand(baseCommand, look, null, { mode: 'fill' }) : baseCommand);
  let sizeDef = $derived(CASTLE_SIZES.find((s) => s.id === draft.size) ?? CASTLE_SIZES[0]);
  let partHint = $derived(
    draft.build === 'bricks'
      ? 'Mattone per mattone genera moltissimi pezzi: l’anteprima può richiedere anche un minuto.'
      : draft.build === 'sections'
        ? 'A sezioni: ogni torre e muro è diviso in tronchi impilabili che entrano nella stampante.'
        : 'Monolitico: un pezzo per torre e per muro, il modo più rapido.'
  );
</script>

<div class="cg">
  <GuidedSteps path="castle" theme="castle" {index} {issues} {onExit} onIndex={(i) => (index = i)}>
    {#if loadError}
      <div class="mech-inline-error" role="alert">Catalogo castelli non disponibile: {loadError} <button type="button" class="mini" onclick={() => load(true)}>Riprova</button></div>
    {:else if loading}
      <div class="mech-empty">Caricamento del catalogo castelli…</div>
    {:else if stepId === 'style'}
      <h4 class="cg-h">Stile</h4>
      <div class="cg-cards" role="radiogroup" aria-label="Stile del castello">
        {#each CASTLE_STYLES as s (s.id)}
          <button type="button" role="radio" aria-checked={draft.style === s.id} class:active={draft.style === s.id} onclick={() => reset(s.id, draft.size)}>
            <CastleIcon name={s.id === 'habitat' ? 'tube' : s.id === 'classico' ? 'keep' : 'tower'} size={22} />
            <b>{s.label}</b>
            <small>{s.hint}</small>
          </button>
        {/each}
      </div>
      <h4 class="cg-h">Misura</h4>
      <div class="cg-cards sizes" role="radiogroup" aria-label="Misura del castello">
        {#each CASTLE_SIZES as s (s.id)}
          <button type="button" role="radio" aria-checked={draft.size === s.id} class:active={draft.size === s.id} onclick={() => reset(draft.style, s.id)}>
            <b>{s.label}</b>
            <small>{s.hint}</small>
          </button>
        {/each}
      </div>
      {#if sizeDef.width > 400}<p class="cg-note">Un castello così grande viene diviso in sezioni stampabili; potrai cambiarlo al passo «Il mattone».</p>{/if}
    {:else if stepId === 'perimeter'}
      <CastleQuickPanel command={draft.layout} structures={catalog.structures} sections={['shape', 'plan']} planHeight={280} onChange={patchLayout} />
    {:else if stepId === 'towers'}
      <p class="cg-note">Clicca un muro nella pianta per spostare la porta con il ponte levatoio.</p>
      <CastleQuickPanel command={draft.layout} structures={catalog.structures} sections={['plan', 'towers']} initialTool="gate" planHeight={220} onChange={patchLayout} />
    {:else if stepId === 'brick'}
      <CastleBrickSelector value={draft.layout.quick.brick} onChange={(b) => (draft.layout.quick = { ...draft.layout.quick, brick: b })} onOpenEditor={onOpenBrickGuide} />
      <CastleChoice label="Come lo stampi" value={draft.build} options={BUILD_META} onChange={(v: CastleBuild) => (draft.build = v)} />
      <p class="cg-note">{partHint}</p>
    {:else if stepId === 'services'}
      <CastleServicesPanel services={draft.layout.services} scope="layout" onChange={(p: Partial<CastleServices>) => (draft.layout.services = { ...draft.layout.services, ...p })} />
      <CastleQuickPanel command={draft.layout} structures={catalog.structures} sections={['moat']} onChange={patchLayout} />
    {:else if stepId === 'decor'}
      {#if !decorEntries.length}
        <p class="cg-note">Il catalogo non ha ancora decori: puoi saltare questo passo.</p>
      {:else}
        <div class="cg-decor">
          {#each CASTLE_DECOR_CHOICES as c (c.id)}
            {@const ok = decorAvailable.has(c.id as never)}
            <label class:off={!ok} title={ok ? c.hint : 'Non ancora nel catalogo'}>
              <input type="checkbox" disabled={!ok} checked={ok && draft.decor.includes(c.id)} onchange={() => toggleDecor(c.id)} />
              <span><b>{c.label}</b><small>{c.hint}</small></span>
            </label>
          {/each}
        </div>
        <p class="cg-note">{draft.layout.items.length} decori messi in automatico. Puoi trascinarli nella pianta o aggiungerne altri.</p>
        <CastleQuickPanel command={draft.layout} structures={catalog.structures} sections={['plan', 'decor']} planHeight={220} onChange={(p) => Object.assign(draft.layout, p)} />
      {/if}
    {:else if stepId === 'advanced'}
      <p class="cg-note">Facoltativo: gioco di code di rondine, perni, cerniere e sedi dei LED. Con «Stampa provino» ottieni una piastrina di prova da stampare prima del castello.</p>
      <FitsPanel
        value={draft.fits ?? null}
        projectDefault={project.fits ?? null}
        {project}
        couponKit="castle"
        showGasket={draft.layout.moat}
        open
        onChange={(f) => (draft.fits = f)}
        onAddToScene={onAddToScene ? (parts) => onAddToScene?.(parts, null) : undefined}
      />
    {:else if stepId === 'print'}
      <CastleChoice label="Costruzione" value={draft.build} options={BUILD_META} onChange={(v: CastleBuild) => (draft.build = v)} />
      <CastleStyleChooser styles={catalog.styles ?? []} value={look?.id ?? null} compact label="Stile del castello (puoi cambiarlo anche dopo)" onPick={(s) => (lookStyle = s.id)} />
      <PrintBedPanel
        value={bed}
        userDefault={$printBedDefault}
        autoNote={bigCastle && !bedTouched ? 'Il castello habitat (120 cm) non entra in nessuna stampante: i pezzi vengono divisi da soli. Togli la spunta per averli interi.' : ''}
        slowNote={bigCastle
          ? 'Dividere il castello habitat richiede alcuni minuti (anche 4–6): la barra mostra l’avanzamento e puoi annullare.'
          : 'Con la divisione l’anteprima richiede più tempo, anche qualche minuto: la barra mostra l’avanzamento.'}
        open
        onChange={changePrintBed}
        onSaveDefault={savePrintBedDefault}
      />
      {#if bedProblem}<p class="mech-inline-error" role="alert">Piano di stampa non valido: {bedProblem}</p>{/if}
      <GuidedResult
        {project}
        commands={[command]}
        layout={draft.layout.layout === 'print' ? 'print' : 'assembly'}
        title={`Castello ${(look?.label ?? CASTLE_STYLES.find((s) => s.id === draft.style)?.label ?? '').toLowerCase()} · ${sizeDef.label}`}
        busyText="Costruisco torri, mura e decori…"
        addLabel="Aggiungi il castello alla scena"
        bedNotesTitle={`${bed.fit ? 'Divisione per il piano di stampa' : 'Piano di stampa'} · ${bedLabel(bed.bed)}`}
        onLayout={(l) => (draft.layout.layout = l)}
        {onAddToScene}
      />
      {#if onOpenBuilder}<button type="button" class="mini" onclick={onOpenBuilder}>Apri l’editor completo dei castelli</button>{/if}
    {/if}
  </GuidedSteps>
</div>

<style>
  .cg {
    --pl-accent: #e6b04f;
    --pl-from: #a8322d;
    --pl-bg: #211910;
    --pl-line: #4a3b2a;
    --pl-track: #3a2d1f;
    color: #f3e6cf;
  }
  .cg-h {
    margin: 2px 0 0;
    font-size: 11px;
    letter-spacing: 0.6px;
    text-transform: uppercase;
    color: #e6b04f;
  }
  .cg-cards {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 5px;
  }
  .cg-cards.sizes {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .cg-cards button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    padding: 7px 5px;
    text-align: center;
    background: #241b12;
    border-color: #4a3b2a;
    border-radius: 8px;
    color: inherit;
  }
  .cg-cards button.active {
    border-color: #e6b04f;
    background: #3a2a17;
    box-shadow: 0 0 0 1px #e6b04f55, 0 0 14px #e6b04f33;
  }
  .cg-cards b {
    font-size: 11.5px;
  }
  .cg-cards small {
    font-size: 9.5px;
    color: #c9b48f;
  }
  .cg-note {
    margin: 0;
    font-size: 10.5px;
    color: #c9b48f;
  }
  .cg-decor {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 4px;
  }
  .cg-decor label {
    display: flex;
    gap: 6px;
    align-items: flex-start;
    padding: 5px 7px;
    border: 1px solid #4a3b2a;
    border-radius: 6px;
    background: #211910;
    font-size: 11px;
  }
  .cg-decor label.off {
    opacity: 0.5;
  }
  .cg-decor span {
    display: flex;
    flex-direction: column;
  }
  .cg-decor small {
    font-size: 9.5px;
    color: #c9b48f;
  }
</style>
