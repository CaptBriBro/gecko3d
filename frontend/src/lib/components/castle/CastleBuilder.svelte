<script lang="ts">
  import { onDestroy, untrack } from 'svelte';
  import { api } from '$lib/services/api';
  import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import type { StudioToolId } from '$lib/editor/studioMenu';
  import {
    DEFAULT_MASONRY,
    defaultBrickCommand,
    defaultLayoutCommand,
    defaultQuickBuild,
    defaultStructureCommand,
    isCastleCommand,
    type CastleBrickCommand,
    type CastleCatalog,
    type CastleCatalogEntry,
    type CastleCommand,
    type CastleLayoutCommand,
    type CastleStructureCommand,
    type Masonry,
    type QuickBuild
  } from '$lib/models/castle';
  import { emptyCastleCatalog, brickFromEntry, entryOutline, isDecorEntry, isTowerEntry, loadCastleCatalog, structureFromEntry, structureGlyphKind } from '$lib/editor/castlePlan';
  import { buildPartLabels, formatMechanicalError } from '$lib/editor/irisHelpers';
  import { designedBrick } from '$lib/stores/castleBrick';
  import TrackIcon from '../track/TrackIcon.svelte';
  import TrackPreviewCard from '../track/TrackPreviewCard.svelte';
  import CastleBrickPanel from './CastleBrickPanel.svelte';
  import CastleBrickLivePreview from './CastleBrickLivePreview.svelte';
  import CastleGridInfo from './CastleGridInfo.svelte';
  import CastleIcon from './CastleIcon.svelte';
  import CastleLayoutEditor from './CastleLayoutEditor.svelte';
  import CastleMasonryPanel from './CastleMasonryPanel.svelte';
  import CastleModePicker, { CASTLE_MODES, type CastleMode } from './CastleModePicker.svelte';
  import CastleQuickPanel from './CastleQuickPanel.svelte';
  import CastleStructureCatalog from './CastleStructureCatalog.svelte';
  import CastleStructureInspector from './CastleStructureInspector.svelte';
  import CastleVariantStrip from './CastleVariantStrip.svelte';
  import CastleStyleChooser from './CastleStyleChooser.svelte';
  import { restyleCommand, styleById, styledMasonry, withModifierPreset } from '$lib/editor/castleStyles';
  import FitsPanel from '../fits/FitsPanel.svelte';
  import { effectiveFits, type Fits } from '$lib/models/fits';
  import type { CastleStyle } from '$lib/models/castle';
  import { get } from 'svelte/store';
  import PrintBedPanel from '../fits/PrintBedPanel.svelte';
  import { bedError, bedLabel, bedSplitApplies, effectivePrintBed, printBedFromOptions, splitBedNotes, withPrintBed, type PrintBed } from '$lib/models/printBed';
  import { printBedDefault, savePrintBedDefault } from '$lib/stores/printBed';

  type QuickCommand = CastleLayoutCommand & { quick: QuickBuild };
  interface Drafts {
    quick: QuickCommand;
    layout: CastleLayoutCommand;
    structures: CastleStructureCommand;
    bricks: CastleBrickCommand;
  }

  let {
    project,
    initialTool = 'castle-quick',
    initialRecipe = null,
    editingGroupId = null,
    onAddToScene,
    onUpdateProject
  }: {
    project: Project;
    initialTool?: StudioToolId;
    initialRecipe?: MechanicalCommand | null;
    editingGroupId?: string | null;
    onAddToScene: (parts: CadObject[], replaceGroupId?: string | null) => void;
    /** saves project-level settings (default fits) */
    onUpdateProject?: (p: Project) => void;
  } = $props();

  const MODE_OF_TOOL: Partial<Record<StudioToolId, CastleMode>> = {
    'castle-quick': 'quick',
    'castle-layout': 'layout',
    'castle-structures': 'structures',
    'castle-bricks': 'bricks'
  };

  // ------------------------------------------------------------ catalogue
  let catalog = $state<CastleCatalog>(emptyCastleCatalog());
  let catalogLoaded = $state(false);
  let catalogLoading = $state(true);
  let catalogError = $state('');

  async function loadCatalog(force = false) {
    catalogLoading = true;
    catalogError = '';
    try {
      catalog = await loadCastleCatalog(force);
      catalogLoaded = true;
      untrack(() => adoptCatalogDefaults());
    } catch (e) {
      catalogError = formatMechanicalError(e);
    } finally {
      catalogLoading = false;
    }
  }
  void loadCatalog();

  // ------------------------------------------------------------ drafts
  let mode = $state<CastleMode>('quick');
  let masonry = $state<Masonry>({ ...DEFAULT_MASONRY });
  let drafts = $state<Drafts>({
    quick: { ...defaultLayoutCommand(), preset: 'quick', quick: defaultQuickBuild() },
    layout: defaultLayoutCommand(),
    structures: defaultStructureCommand(''),
    bricks: defaultBrickCommand('')
  });
  let fullscreen = $state(false);
  // print volume: the user's printer by default; the habitat castle splits on its own until the box is touched
  let printBed = $state<PrintBed>({ ...get(printBedDefault) });
  let bedTouched = $state(false);
  let lastInitTool = '';
  let lastEditGroupId: string | null = null;
  // fields chosen by the user/recipe must not be overwritten by catalogue defaults
  let fromRecipe = false;

  /** Fill empty ids with the first catalogue entries once the catalogue is known. */
  function adoptCatalogDefaults() {
    const d = drafts;
    if (!d.bricks.shape) {
      const first = catalog.bricks.find((b) => b.id !== 'custom');
      drafts.bricks = first ? brickFromEntry(d.bricks, first) : { ...d.bricks, shape: 'custom', outline: [[0, 0], [16, 0], [16, 8], [0, 8]] };
    }
    if (!d.structures.structure) {
      const first = catalog.structures.find((s) => !isDecorEntry(s) && structureGlyphKind(s.id, s.group) === 'tower_round') ?? catalog.structures.find((s) => !isDecorEntry(s)) ?? catalog.structures[0];
      if (first) drafts.structures = structureFromEntry(d.structures, first);
    }
    const towers = catalog.structures.filter(isTowerEntry);
    if (!fromRecipe && towers.length && !towers.some((t) => t.id === d.quick.quick.tower) && d.quick.quick.tower !== 'none') {
      const t = towers.find((x) => structureGlyphKind(x.id, x.group) === 'tower_round') ?? towers[0];
      drafts.quick = { ...d.quick, quick: { ...d.quick.quick, tower: t.id } };
    }
    if (!fromRecipe && d.layout.preset === 'custom' && !d.layout.items.length && catalog.presets.length) {
      const pref = catalog.presets.find((p) => /square|quadr/i.test(p.id)) ?? catalog.presets[0];
      drafts.layout = { ...d.layout, preset: pref.id, size: typeof pref.defaults.size === 'number' ? pref.defaults.size : d.layout.size };
    }
    schedulePreview(true);
  }

  // tool switch / reopen an existing group from the scene
  $effect(() => {
    const groupId = editingGroupId;
    const recipe = initialRecipe;
    const tool = initialTool;
    untrack(() => applyInitial(groupId, recipe, tool));
  });

  function applyInitial(groupId: string | null, recipe: MechanicalCommand | null, tool: StudioToolId) {
    if (groupId && groupId !== lastEditGroupId && isCastleCommand(recipe)) {
      lastEditGroupId = groupId;
      fromRecipe = true;
      const r = structuredClone($state.snapshot(recipe)) as CastleCommand;
      r.replace_group = null;
      masonry = { ...DEFAULT_MASONRY, ...r.masonry };
      const pb = r.kind === 'castle_brick' ? null : printBedFromOptions(r.options as Record<string, unknown>);
      if (pb) {
        printBed = pb;
        bedTouched = true;
      }
      if (r.kind === 'castle_brick') {
        drafts.bricks = { ...drafts.bricks, ...r };
        mode = 'bricks';
      } else if (r.kind === 'castle_structure') {
        drafts.structures = { ...drafts.structures, ...r };
        mode = 'structures';
      } else if (r.preset === 'quick' && r.quick) {
        drafts.quick = { ...drafts.quick, ...r, quick: { ...defaultQuickBuild(), ...r.quick } };
        mode = 'quick';
      } else {
        drafts.layout = { ...drafts.layout, ...r };
        mode = 'layout';
      }
      lastInitTool = tool;
      resetResult();
      schedulePreview(true);
      return;
    }
    if (!groupId && lastEditGroupId) lastEditGroupId = null;
    if (tool !== lastInitTool) {
      lastInitTool = tool;
      const m = MODE_OF_TOOL[tool];
      if (m && m !== mode) {
        mode = m;
        resetResult();
      }
      schedulePreview(true);
    }
  }

  function patchDraft<K extends CastleMode>(k: K, patch: Partial<Drafts[K]>) {
    drafts[k] = { ...drafts[k], ...patch } as Drafts[K];
    if (k === 'bricks') designedBrick.set($state.snapshot(currentBrick()) as CastleBrickCommand);
    schedulePreview();
  }

  function patchMasonry(patch: Partial<Masonry>) {
    masonry = { ...masonry, ...patch };
    if (mode === 'bricks') designedBrick.set($state.snapshot(currentBrick()) as CastleBrickCommand);
    schedulePreview();
  }

  function currentBrick(): CastleBrickCommand {
    return { ...drafts.bricks, masonry: { ...masonry } };
  }

  function selectMode(m: CastleMode) {
    if (m === mode) return;
    mode = m;
    resetResult();
    schedulePreview(true);
  }

  function setLayoutMode(l: 'assembly' | 'print') {
    patchDraft(mode, { layout: l } as Partial<Drafts[typeof mode]>);
    schedulePreview(true);
  }

  /** The command sent to the backend: shared masonry injected everywhere. */
  function buildCommand(): CastleCommand {
    const mas = { ...masonry };
    const withMasonry = (s: CastleStructureCommand): CastleStructureCommand => ({ ...s, masonry: mas, brick: s.brick ? { ...s.brick, masonry: mas } : s.brick ?? null });
    let cmd: CastleCommand;
    if (mode === 'bricks') cmd = currentBrick();
    else if (mode === 'structures') cmd = withMasonry(drafts.structures);
    else {
      const l = mode === 'quick' ? drafts.quick : drafts.layout;
      cmd = {
        ...l,
        masonry: mas,
        items: l.items.map((it) => ({ ...it, structure: withMasonry(it.structure) })),
        quick: mode === 'quick' && l.quick ? { ...l.quick, brick: l.quick.brick ? { ...l.quick.brick, masonry: mas } : null } : null,
        preset: mode === 'quick' ? 'quick' : l.preset === 'quick' ? 'custom' : l.preset
      };
    }
    const out = structuredClone($state.snapshot(cmd)) as CastleCommand;
    delete out.replace_group;
    if (bedApplies && out.kind !== 'castle_brick') out.options = withPrintBed(out.options, bedEffective);
    // the group's own fits, else the project default (layouts pass them on to every structure)
    out.fits = effectiveFits(out.fits, project.fits);
    return out;
  }

  // ------------------------------------------------------------ validation
  let blocker = $derived.by(() => {
    if (catalogLoading && !catalogLoaded) return 'Caricamento del catalogo…';
    if (bedApplies && bedError(printBed.bed)) return `Piano di stampa non valido: ${bedError(printBed.bed)}`;
    if (mode === 'bricks') {
      const b = drafts.bricks;
      if (b.shape === 'custom') return (b.outline?.length ?? 0) >= 3 ? '' : 'Disegna una sagoma con almeno 3 angoli.';
      if (!catalog.bricks.length) return 'Il catalogo dei mattoni non è ancora disponibile: usa «Disegna mattone».';
      if (!catalog.bricks.some((x) => x.id === b.shape)) return 'Scegli un mattone dal catalogo.';
      return '';
    }
    if (mode === 'structures') {
      if (!catalog.structures.length) return 'Le strutture non sono ancora disponibili sul server.';
      if (!catalog.structures.some((x) => x.id === drafts.structures.structure)) return 'Scegli una struttura dal catalogo.';
      return '';
    }
    if (mode === 'quick') {
      const q = drafts.quick.quick;
      if (q.perimeter.length < 2) return 'Disegna il perimetro: clicca almeno due punti sulla griglia.';
      if (q.closed && q.perimeter.length < 3) return 'Per chiudere le mura servono almeno 3 angoli.';
      return '';
    }
    const l = drafts.layout;
    if (!l.items.length && (l.preset === 'custom' || l.preset === 'quick')) return 'Scegli un castello pronto oppure aggiungi strutture alla pianta.';
    const ids = new Set(catalog.structures.map((s) => s.id));
    if (l.items.length && catalog.structures.length && l.items.some((i) => !ids.has(i.structure.structure))) return 'La pianta contiene strutture non presenti nel catalogo.';
    return '';
  });

  // ------------------------------------------------------------ preview
  let busy = $state(false);
  let busySeconds = $state(0);
  let liveByMode = $state<Record<CastleMode, boolean>>({ quick: false, layout: false, structures: true, bricks: false }); // bricks: the pinned live preview shows one stone; all variants on demand
  let live = $derived(liveByMode[mode]);
  let stale = $state(false);
  let error = $state('');
  let warnings = $state<string[]>([]);
  let generated = $state<CadObject[]>([]);
  let previewMeshes = $state.raw<Mesh[]>([]);
  let ticket = 0;
  // percent loader: one progress id + abort signal per calculation
  let job = $state<ProgressJob | null>(null);

  function dropJob(tellServer = true) {
    if (!job) return;
    job.abort();
    if (tellServer && busy) void api.cancelProgress(job.id).catch(() => {});
    job = null;
  }

  function cancelCalculation() {
    dropJob(false); // the loader already asked the server to stop
    ticket++;
    setBusy(false);
    error = 'Calcolo annullato: modifica qualcosa o premi «Aggiorna anteprima» per riprovare.';
    stale = generated.length > 0;
  }
  let timer: ReturnType<typeof setTimeout> | undefined;
  let clock: ReturnType<typeof setInterval> | undefined;

  let partLabels = $derived(buildPartLabels(generated));

  onDestroy(() => {
    dropJob();
    ticket++;
    if (timer) clearTimeout(timer);
    if (clock) clearInterval(clock);
  });

  function setBusy(on: boolean) {
    busy = on;
    if (clock) clearInterval(clock);
    clock = undefined;
    busySeconds = 0;
    if (on) clock = setInterval(() => (busySeconds += 1), 1000);
  }

  function resetResult() {
    dropJob();
    ticket++;
    if (timer) clearTimeout(timer);
    timer = undefined;
    setBusy(false);
    generated = [];
    previewMeshes = [];
    warnings = [];
    error = '';
    stale = false;
  }

  function schedulePreview(immediate = false) {
    if (timer) clearTimeout(timer);
    timer = undefined;
    stale = generated.length > 0;
    error = '';
    if (!liveByMode[mode]) return;
    const delay = immediate ? 80 : mode === 'bricks' ? 500 : 900;
    timer = setTimeout(() => {
      timer = undefined;
      if (blocker) return;
      void calculate(false);
    }, delay);
  }

  async function calculate(addImmediately: boolean) {
    if (timer) clearTimeout(timer);
    timer = undefined;
    if (blocker) return;
    dropJob();
    const t = ++ticket;
    const j = startJob('castle');
    job = j;
    setBusy(true);
    error = '';
    const command = buildCommand();
    try {
      // the castle command does not need the existing scene: send it empty
      const r = await api.mechanical({ ...project, cad_objects: [] }, command, j.call([0, addImmediately ? 1 : 0.85]));
      if (t !== ticket) return;
      const keep = new Set([...r.printable_ids, ...(r.reference_ids ?? [])]);
      const objs = r.objects.filter((o) => keep.has(o.id));
      warnings = r.warnings ?? [];
      notesBed = { ...bedEffective };
      if (addImmediately) {
        fullscreen = false;
        onAddToScene(objs, editingGroupId);
        return;
      }
      const m = await api.mesh(objs, false, j.call([0.85, 1]));
      if (t !== ticket) return;
      if (m.errors.length) throw Error(m.errors.join('; '));
      generated = objs;
      previewMeshes = m.meshes.filter((x) => keep.has(x.id));
      stale = false;
    } catch (e) {
      if (t !== ticket) return;
      error = isCancelError(e) ? 'Calcolo annullato.' : formatMechanicalError(e);
      stale = generated.length > 0;
    } finally {
      if (t === ticket) setBusy(false);
    }
  }

  function addToScene() {
    if (generated.length && !stale && !error) {
      fullscreen = false;
      onAddToScene($state.snapshot(generated) as CadObject[], editingGroupId);
    } else {
      void calculate(true);
    }
  }

  function pickBrick(e: CastleCatalogEntry) {
    const next = brickFromEntry(drafts.bricks, e);
    if (e.id === 'custom') {
      // the "Su misura" entry opens the outline editor starting from a rectangle
      const m = masonry.module;
      next.outline = entryOutline(e) ?? [[0, 0], [next.length * m, 0], [next.length * m, next.depth * m], [0, next.depth * m]];
    }
    patchDraft('bricks', next);
  }

  function pickStructure(e: CastleCatalogEntry) {
    const look = e.defaults.masonry;   // a dry-stone wall brings its own stone, unless a style is chosen
    if (look && typeof look === 'object' && !currentStyle) masonry = { ...masonry, ...(look as Partial<Masonry>) };
    patchDraft('structures', structureFromEntry(drafts.structures, e));
  }

  // ------------------------------------------------------------ castle style (look only)
  let currentStyle = $derived(styleById(catalog.styles ?? [], drafts[mode].style));
  let currentPreset = $derived.by(() => {
    const o = drafts.bricks.options as Record<string, unknown>;
    return mode === 'bricks' && typeof o.modifier_preset === 'string' ? o.modifier_preset : null;
  });

  function pickStyle(s: CastleStyle) {
    const prev = currentStyle;
    masonry = styledMasonry({ ...masonry }, s, prev);
    const m = mode;
    patchDraft(m, restyleCommand($state.snapshot(drafts[m]), s, prev, { mode: 'fill' }) as Partial<Drafts[typeof m]>);
    schedulePreview(true);
  }

  function pickPreset(id: string) {
    patchDraft('bricks', withModifierPreset($state.snapshot(drafts.bricks), id));
  }

  function newSeed() {
    let seed = masonry.seed;
    while (seed === masonry.seed) seed = Math.floor(Math.random() * 99_999) + 1;
    patchMasonry({ seed });
  }

  // ------------------------------------------------------------ print volume
  let habitatPreset = $derived(mode === 'layout' && drafts.layout.preset === 'habitat_castle');
  let bedApplies = $derived(mode === 'quick' || mode === 'layout' || (mode === 'structures' && bedSplitApplies(drafts.structures.structure)));
  let bedEffective = $derived(effectivePrintBed(printBed, bedTouched, habitatPreset));
  let bedSlowNote = $derived(
    habitatPreset
      ? 'Il castello habitat diviso per il piano di stampa richiede alcuni minuti (circa 4–6, oltre 100 pezzi): la barra mostra l’avanzamento e puoi annullare.'
      : mode === 'structures'
        ? 'Dividere un pezzo grande aggiunge qualche secondo di calcolo.'
        : 'Con la divisione il calcolo è più lungo: per un castello grande anche qualche minuto (la barra mostra l’avanzamento).'
  );

  function changePrintBed(pb: PrintBed) {
    bedTouched = bedTouched || pb.fit !== bedEffective.fit;
    printBed = { ...pb };
    schedulePreview();
  }

  let notes = $derived(splitBedNotes(warnings));
  /** the print volume the shown notes were computed with */
  let notesBed = $state<PrintBed | null>(null);

  let current = $derived(drafts[mode]);
  let layoutMode = $derived<'assembly' | 'print'>(current.layout === 'print' ? 'print' : 'assembly');
  let structureEntry = $derived(catalog.structures.find((s) => s.id === drafts.structures.structure));
  let addLabel = $derived.by(() => {
    if (busy) return 'Calcolo…';
    const n = generated.length && !stale ? ` (${generated.length} pezzi)` : '';
    return editingGroupId ? `Aggiorna nella scena${n}` : `Aggiungi alla scena${n}`;
  });
  let previewTitle = $derived(`Castello · ${CASTLE_MODES.find((m) => m.id === mode)?.label ?? ''}`);
  let busyText = $derived(
    mode === 'bricks' ? 'Sto scolpendo le pietre…' : 'Sto costruendo il castello…'
  );
  const isBill = (w: string) => /mattoni|pietre|pezzi|distinta|\d+\s*[x×]/i.test(w);
  const isWarn = (w: string) => /attenzione|non |troppo|supera|verifica|sotto|limite/i.test(w);
</script>

<div class="castle-builder" class:cb-fullscreen={fullscreen}>
  <div class="cb-top">
    <div class="cb-title">
      <CastleIcon name="castle" size={22} />
      <div>
        <b>Castelli</b>
        <small>Kit stampabile in pietra: mattoni, mura, torri, porte e fossato</small>
      </div>
    </div>
    <button type="button" class="mini cb-expand" onclick={() => (fullscreen = !fullscreen)} title={fullscreen ? 'Torna al pannello laterale' : 'Apri a tutto schermo con anteprima affiancata'}>
      <TrackIcon name={fullscreen ? 'collapse' : 'expand'} size={13} />
      {fullscreen ? 'Riduci' : 'Tutto schermo'}
    </button>
  </div>

  <CastleModePicker value={mode} onChange={selectMode} />
  <CastleGridInfo module={masonry.module} course={masonry.course} />

  {#if catalogError}
    <div class="mech-inline-error" role="alert">
      <strong>Catalogo castelli non disponibile:</strong> {catalogError}
      <div style="margin-top:6px"><button type="button" class="mini" onclick={() => loadCatalog(true)}>Riprova</button></div>
    </div>
  {/if}

  <div class="cb-workspace" class:split={fullscreen}>
    <div class="cb-controls">
      {#if mode === 'quick'}
        <CastleQuickPanel
          command={drafts.quick}
          structures={catalog.structures}
          planHeight={fullscreen ? 420 : 300}
          onChange={(p) => patchDraft('quick', p as Partial<QuickCommand>)}
          onOpenBrickEditor={() => selectMode('bricks')}
        />
      {:else if mode === 'layout'}
        <CastleLayoutEditor command={drafts.layout} structures={catalog.structures} presets={catalog.presets} planHeight={fullscreen ? 420 : 280} onChange={(p) => patchDraft('layout', p)} />
      {:else if mode === 'structures'}
        <CastleStructureCatalog structures={catalog.structures} selected={drafts.structures.structure} maxHeight={fullscreen ? 300 : 240} onSelect={pickStructure} />
        {#if structureEntry || drafts.structures.structure}
          <CastleStructureInspector command={drafts.structures} entry={structureEntry} {masonry} onChange={(p) => patchDraft('structures', p)} onOpenBrickEditor={() => selectMode('bricks')} />
        {/if}
      {:else}
        <!-- pinned single-stone preview (live, debounced): always visible while editing the brick -->
        <CastleBrickLivePreview {project} brick={currentBrick()} blocked={blocker} height={fullscreen ? 300 : 240} />
        <CastleBrickPanel brick={drafts.bricks} bricks={catalog.bricks} modifierDefs={catalog.modifiers} modifierPresets={catalog.modifier_presets} brickSets={catalog.brick_sets} onChange={(p) => patchDraft('bricks', p)} onPickShape={pickBrick} />
      {/if}

      <details class="cb-adv cb-style" open={!!editingGroupId}>
        <summary>Stile{currentStyle ? ` · ${currentStyle.label}` : ''}</summary>
        <CastleStyleChooser
          styles={catalog.styles ?? []}
          value={currentStyle?.id ?? null}
          presets={mode === 'bricks' ? catalog.modifier_presets : []}
          presetValue={currentPreset}
          disabled={busy}
          compact={!fullscreen}
          onPick={pickStyle}
          onPickPreset={pickPreset}
        />
        {#if editingGroupId}
          <button type="button" class="mini primary" disabled={busy || !!blocker} onclick={() => void calculate(true)}>Cambia stile nella scena</button>
          <small>Rigenera lo stesso gruppo: pianta, misure, incastri e tolleranze restano quelli di prima.</small>
        {/if}
      </details>

      <FitsPanel
        value={drafts[mode].fits ?? null}
        projectDefault={project.fits ?? null}
        {project}
        couponKit="castle"
        showGasket={mode === 'structures' && drafts.structures.structure.startsWith('moat_')}
        onChange={(f: Fits | null) => patchDraft(mode, { fits: f } as Partial<Drafts[typeof mode]>)}
        onSaveDefault={onUpdateProject ? (f) => onUpdateProject?.({ ...project, fits: f }) : undefined}
        onAddToScene={(parts) => onAddToScene(parts, null)}
      />

      {#if bedApplies}
        <PrintBedPanel
          value={bedEffective}
          userDefault={$printBedDefault}
          autoNote={habitatPreset && !bedTouched ? 'Il castello habitat (120 cm) divide i pezzi da solo: togli la spunta per averli interi.' : ''}
          slowNote={bedSlowNote}
          open={habitatPreset}
          disabled={busy}
          onChange={changePrintBed}
          onSaveDefault={savePrintBedDefault}
        />
      {/if}

      <details class="cb-adv" open={mode === 'bricks'}>
        <summary>Aspetto della pietra</summary>
        <CastleMasonryPanel {masonry} finishes={mode !== 'bricks'} onChange={patchMasonry} />
      </details>
    </div>

    <div class="cb-preview">
      <TrackPreviewCard
        meshes={previewMeshes}
        {partLabels}
        title={previewTitle}
        {busy}
        progressId={job?.id ?? null}
        onCancel={cancelCalculation}
        {error}
        {stale}
        hasResult={generated.length > 0}
        partCount={generated.length}
        layout={layoutMode}
        {live}
        height={fullscreen ? 520 : 280}
        {busyText}
        assemblyHint="Pezzi montati come nel castello finito"
        refreshLabel={mode === 'quick' ? 'Genera castello' : 'Aggiorna anteprima'}
        onLayout={setLayoutMode}
        onLive={(on) => {
          liveByMode[mode] = on;
          if (on && (stale || !generated.length)) schedulePreview(true);
        }}
        onRefresh={() => calculate(false)}
      />

      {#if (mode === 'quick' || mode === 'layout') && !live && !generated.length && !busy && !blocker}
        <p class="cb-note">La pianta 2D si aggiorna subito. Il modello 3D del castello richiede qualche secondo: premi «{mode === 'quick' ? 'Genera castello' : 'Aggiorna anteprima'}» quando vuoi vederlo, oppure attiva «Live».</p>
      {/if}
      {#if blocker && !(catalogLoading && !catalogLoaded)}
        <p class="cb-blocker">{blocker}</p>
      {/if}

      <div class="cb-actions">
        {#if mode === 'quick'}
          <button type="button" class="cb-generate" disabled={busy || !!blocker} onclick={() => calculate(false)}>
            <CastleIcon name="magic" size={15} />
            {busy ? `Costruisco… ${busySeconds} s` : generated.length && !stale ? 'Rigenera castello' : 'Genera castello'}
          </button>
        {/if}
        <button type="button" class="primary" disabled={busy || !!blocker || !!error} onclick={addToScene}>
          <TrackIcon name="plus" size={14} />
          {addLabel}
        </button>
        {#if mode !== 'quick'}
          <button type="button" disabled={busy || !!blocker} onclick={() => calculate(false)}>Aggiorna anteprima</button>
        {/if}
      </div>
      {#if editingGroupId}
        <p class="cb-note">Stai modificando un gruppo già in scena: «Aggiorna nella scena» lo sostituisce mantenendo la posizione.</p>
      {/if}

      {#if notes.bed.length}
        <div class="cb-notes cb-bed" role="status">
          <b>{(notesBed ?? bedEffective).fit ? 'Divisione per il piano di stampa' : 'Piano di stampa'} · {bedLabel((notesBed ?? bedEffective).bed)}</b>
          <ul>
            {#each notes.bed as w, i (i)}
              <li class:warn={w.startsWith('⚠') || isWarn(w)}>{w}</li>
            {/each}
          </ul>
          {#if !bedEffective.fit && !busy && notes.bed.some((w) => w.startsWith('⚠'))}
            <button type="button" class="mini primary cb-bed-fix" disabled={busy} onclick={() => { changePrintBed({ ...bedEffective, fit: true }); void calculate(false); }}>
              Dividi i pezzi e rigenera
            </button>
          {/if}
        </div>
      {/if}
      {#if notes.other.length}
        <div class="cb-notes" role="status">
          <b>Note dal generatore</b>
          <ul>
            {#each notes.other as w, i (i)}
              <li class:warn={isWarn(w)} class:bill={!isWarn(w) && isBill(w)}>{w}</li>
            {/each}
          </ul>
        </div>
      {/if}

      {#if mode === 'bricks'}
        <h4 class="cb-h">Varianti affiancate</h4>
        <CastleVariantStrip
          {project}
          brick={currentBrick()}
          blocked={blocker}
          height={fullscreen ? 300 : 200}
          onCount={(n) => patchDraft('bricks', { variants: n })}
          onNewSeed={newSeed}
          onAddToScene={(parts) => onAddToScene(parts, null)}
        />
      {/if}
    </div>
  </div>
</div>

<style>
  .castle-builder {
    --pl-accent: #e6b04f;
    --pl-from: #a8322d;
    --pl-bg: #211910;
    --pl-line: #4a3b2a;
    --pl-track: #3a2d1f;
    /* warm fairy-tale castle theme (sandstone, deep red roofs, gold, lantern glow) */
    --c-stone: #e8d3ac;
    --c-gold: #e6b04f;
    --c-glow: #ffc861;
    --c-red: #a8322d;
    --c-panel: #221b14;
    --c-panel-2: #2a2119;
    --c-border: #4a3b2a;
    --c-text-dim: #c9b79a;
    --c-muted: #a8957a;
    --accent: #e6b04f;
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 8px;
    margin: -4px;
    border-radius: 10px;
    background:
      radial-gradient(120% 60% at 50% 0%, rgba(255, 190, 90, 0.08), transparent 60%),
      linear-gradient(180deg, #1d1711, #17120d);
    border: 1px solid #3a2d1f;
  }
  .castle-builder :global(input),
  .castle-builder :global(select) {
    background: #1a140e;
    border-color: #4e3e2b;
  }
  .castle-builder :global(button.primary) {
    background: linear-gradient(180deg, #b0452f, #8a3022);
    border-color: #d4774f;
    color: #fff4e2;
  }
  .castle-builder :global(.mech-status-pill.ok) {
    background: #3a2c14;
    border-color: var(--c-gold);
    color: #ffe1a3;
  }
  .castle-builder.cb-fullscreen {
    position: fixed;
    inset: 14px;
    margin: 0;
    z-index: 900;
    padding: 14px;
    box-shadow: 0 24px 64px rgba(0, 0, 0, 0.72);
    overflow: hidden;
  }
  .cb-top {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .cb-title {
    flex: 1;
    display: flex;
    align-items: center;
    gap: 8px;
    color: var(--c-gold);
    min-width: 0;
  }
  .cb-title div {
    display: flex;
    flex-direction: column;
    gap: 1px;
    min-width: 0;
  }
  .cb-title b {
    font-size: 13px;
    color: #fff1d8;
    letter-spacing: 0.3px;
  }
  .cb-title small {
    font-size: 10px;
    color: var(--c-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .cb-expand {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    white-space: nowrap;
    border-color: #8a6a3a;
    color: #f3e3c4;
    background: #2b2117;
  }
  .cb-workspace {
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-height: 0;
  }
  .cb-workspace.split {
    display: grid;
    grid-template-columns: minmax(380px, 520px) minmax(0, 1fr);
    gap: 14px;
    flex: 1;
    overflow: hidden;
  }
  .cb-workspace.split .cb-controls,
  .cb-workspace.split .cb-preview {
    overflow-y: auto;
    padding-right: 4px;
  }
  .cb-controls,
  .cb-preview {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
  }
  .cb-controls > *,
  .cb-preview > * {
    flex-shrink: 0;
  }
  .cb-h {
    margin: 4px 0 0;
    font-size: 10px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: var(--c-gold);
  }
  .cb-adv {
    padding: 5px 8px;
    background: var(--c-panel);
    border: 1px solid var(--c-border);
    border-radius: 7px;
    font-size: 11px;
  }
  .cb-adv summary {
    cursor: pointer;
    color: #e9cf9c;
    font-weight: 600;
  }
  .cb-adv[open] summary {
    margin-bottom: 6px;
  }
  .cb-actions {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }
  .cb-actions .primary,
  .cb-generate {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    flex: 1;
    justify-content: center;
  }
  .cb-generate {
    background: linear-gradient(180deg, #e6b04f, #b9822d);
    border-color: #ffd58a;
    color: #2a1a08;
    font-weight: 700;
    box-shadow: 0 0 14px -4px var(--c-glow);
  }
  .cb-generate:hover:not(:disabled) {
    background: linear-gradient(180deg, #f0bf62, #c68e35);
  }
  .cb-blocker {
    margin: 0;
    font-size: 11px;
    color: #f4d38d;
    padding: 5px 8px;
    border: 1px solid #d6a04488;
    background: #2f2516;
    border-radius: 6px;
  }
  .cb-note {
    margin: 0;
    font-size: 10px;
    color: #c8b28c;
  }
  .cb-notes {
    font-size: 10.5px;
    padding: 6px 9px;
    background: var(--c-panel);
    border: 1px solid var(--c-border);
    border-radius: 6px;
    color: #e3d2b2;
  }
  .cb-notes ul {
    margin: 4px 0 0;
    padding-left: 16px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .cb-notes li.warn {
    color: #f4d38d;
  }
  .cb-bed-fix {
    margin-top: 6px;
  }
  .cb-notes.cb-bed {
    border-color: #4fa991;
    color: #cfe9df;
  }
  .cb-notes li.bill {
    color: #fff1d8;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 10px;
  }
</style>
