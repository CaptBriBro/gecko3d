<script lang="ts">
  import { onDestroy, untrack } from 'svelte';
  import { api } from '$lib/services/api';
  import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import {
    TRACK_FAMILY_META,
    defaultLayoutCommand,
    defaultPieceCommand,
    defaultSupportCommand,
    defaultVehicleCommand,
    isTrackCommand,
    isTrackFamily,
    type TrackCommand,
    type TrackFamilyCatalog,
    type TrackFamilyId,
    type TrackLayoutCommand,
    type TrackLayoutMode,
    type TrackPath,
    type TrackPieceCommand,
    type TrackSupportCommand,
    type TrackVehicleCommand
  } from '$lib/models/track';
  import { buildPartLabels, formatMechanicalError } from '$lib/editor/irisHelpers';
  import { defaultPreset, familyColor, familyLabel, loadTrackCatalog, minimumElevation } from '$lib/editor/trackPlan';
  import TrackBuildOptions from './TrackBuildOptions.svelte';
  import TrackFamilyPicker from './TrackFamilyPicker.svelte';
  import TrackIcon, { type TrackIconName } from './TrackIcon.svelte';
  import TrackLayoutEditor from './TrackLayoutEditor.svelte';
  import TrackPieceCatalog from './TrackPieceCatalog.svelte';
  import TrackPieceInspector from './TrackPieceInspector.svelte';
  import TrackPreviewCard from './TrackPreviewCard.svelte';
  import TrackSupportPanel from './TrackSupportPanel.svelte';
  import TrackVehiclePanel from './TrackVehiclePanel.svelte';
  import TrackSimPanel from './sim/TrackSimPanel.svelte';
  import FitsPanel from '../fits/FitsPanel.svelte';
  import { effectiveFits, type Fits } from '$lib/models/fits';
  import { get } from 'svelte/store';
  import PrintBedPanel from '../fits/PrintBedPanel.svelte';
  import { TRACK_BED_TEXT, bedError, bedLabel, markSpoolReferences, printBedFromTrack, splitBedNotes, trackBed, trackFamilySplitsItself, type PrintBed } from '$lib/models/printBed';
  import { printBedDefault, savePrintBedDefault } from '$lib/stores/printBed';

  type Mode = 'piece' | 'layout' | 'support' | 'vehicle';
  interface Drafts {
    piece: TrackPieceCommand;
    layout: TrackLayoutCommand;
    support: TrackSupportCommand;
    vehicle: TrackVehicleCommand;
  }

  let {
    project,
    initialFamily = 'coaster',
    initialMode = 'layout',
    initialRecipe = null,
    editingGroupId = null,
    onAddToScene,
    onUpdateProject
  }: {
    project: Project;
    initialFamily?: TrackFamilyId;
    initialMode?: Mode;
    initialRecipe?: MechanicalCommand | null;
    editingGroupId?: string | null;
    onAddToScene: (parts: CadObject[], replaceGroupId?: string | null) => void;
    /** saves project-level settings (default fits) */
    onUpdateProject?: (p: Project) => void;
  } = $props();

  const MODES: { id: Mode; label: string; icon: TrackIconName; hint: string }[] = [
    { id: 'layout', label: 'Circuito', icon: 'layout', hint: 'Componi un percorso pezzo dopo pezzo' },
    { id: 'piece', label: 'Pezzo singolo', icon: 'piece', hint: 'Un pezzo del catalogo, anche personalizzato' },
    { id: 'support', label: 'Sostegni', icon: 'support', hint: 'Colonne impilabili per sollevare il binario' },
    { id: 'vehicle', label: 'Veicoli', icon: 'vehicle', hint: 'Mezzo di testa e moduli trainati' }
  ];
  const MODE_OF: Record<TrackCommand['kind'], Mode> = {
    modular_track: 'piece',
    track_layout: 'layout',
    track_support: 'support',
    track_vehicle: 'vehicle'
  };

  // ------------------------------------------------------------ catalogue
  let catalogs = $state<TrackFamilyCatalog[]>([]);
  let catalogLoading = $state(true);
  let catalogError = $state('');

  async function loadCatalog(force = false) {
    catalogLoading = true;
    catalogError = '';
    try {
      catalogs = await loadTrackCatalog(force);
    } catch (e) {
      catalogError = formatMechanicalError(e);
    } finally {
      catalogLoading = false;
    }
  }
  void loadCatalog();

  // ------------------------------------------------------------ state
  let family = $state<TrackFamilyId>('coaster');
  let mode = $state<Mode>('layout');
  let drafts = $state<Partial<Record<TrackFamilyId, Drafts>>>({});
  let fullscreen = $state(false);
  /** "Simula marcia" tab: run the vehicles along the current circuit (not a build mode) */
  let simulating = $state(false);
  let lastInitFamily: TrackFamilyId | '' = '';
  let lastInitMode: Mode | '' = '';
  let lastEditGroupId: string | null = null;
  /** print volume: the user's printer (shared with the castle kit); ticked = split oversized pieces */
  let printBed = $state<PrintBed>({ ...get(printBedDefault) });

  let fam = $derived(catalogs.find((c) => c.id === family) ?? null);
  let color = $derived(familyColor(family, fam));
  let draft = $derived(drafts[family]);

  function freshDrafts(cat: TrackFamilyCatalog | null, id: TrackFamilyId): Drafts {
    const preset = cat ? defaultPreset(cat) : undefined;
    const layout = defaultLayoutCommand(id, preset ? structuredClone(preset.items) : []);
    if (cat && preset) {
      layout.elevation = Math.max(preset.elevation, minimumElevation(preset.items, cat.pieces, cat.height_step));
      if (preset.supports !== undefined) layout.supports = preset.supports;
    }
    return {
      piece: defaultPieceCommand(id, cat?.pieces[0]?.id ?? ''),
      layout,
      support: defaultSupportCommand(id),
      vehicle: defaultVehicleCommand(id)
    };
  }

  // create the drafts of a family once its catalogue is known (or fix an empty piece id)
  $effect(() => {
    const id = family;
    const cat = fam;
    const current = drafts[id];
    if (!current) {
      if (cat || !catalogLoading) {
        drafts[id] = freshDrafts(cat, id);
        if (cat) untrack(() => schedulePreview(true));
      }
      return;
    }
    if (cat && !current.piece.piece && cat.pieces[0]) {
      drafts[id] = { ...current, piece: { ...current.piece, piece: cat.pieces[0].id } };
    }
  });

  // tool switch / reopen an existing group from the scene
  $effect(() => {
    const groupId = editingGroupId;
    const recipe = initialRecipe;
    const fidInit = initialFamily;
    const modeInit = initialMode;
    untrack(() => applyInitial(groupId, recipe, fidInit, modeInit));
  });

  function applyInitial(editingGroupId: string | null, initialRecipe: MechanicalCommand | null, initialFamily: TrackFamilyId, initialMode: Mode) {
    if (editingGroupId && editingGroupId !== lastEditGroupId && isTrackCommand(initialRecipe)) {
      lastEditGroupId = editingGroupId;
      const recipe = structuredClone($state.snapshot(initialRecipe)) as TrackCommand;
      const fid = isTrackFamily(recipe.family) ? recipe.family : 'coaster';
      const base = drafts[fid] ?? freshDrafts(catalogs.find((c) => c.id === fid) ?? null, fid);
      const m = MODE_OF[recipe.kind];
      drafts[fid] = { ...base, [m]: { ...base[m], ...recipe, replace_group: null } } as Drafts;
      if (recipe.kind === 'modular_track' || recipe.kind === 'track_layout') printBed = printBedFromTrack(recipe.bed, printBed);
      family = fid;
      mode = m;
      lastInitFamily = initialFamily;
      lastInitMode = initialMode;
      schedulePreview(true);
      return;
    }
    if (!editingGroupId && lastEditGroupId) lastEditGroupId = null;
    if (initialFamily !== lastInitFamily || initialMode !== lastInitMode) {
      lastInitFamily = initialFamily;
      lastInitMode = initialMode;
      family = initialFamily;
      mode = initialMode;
      schedulePreview(true);
    }
  }

  function currentCommand(): TrackCommand | null {
    if (!draft) return null;
    return draft[mode];
  }

  function patchDraft<M extends Mode>(m: M, patch: Partial<Drafts[M]>) {
    const d = drafts[family];
    if (!d) return;
    drafts[family] = { ...d, [m]: { ...d[m], ...patch } };
    schedulePreview();
  }

  function selectFamily(id: TrackFamilyId) {
    if (id === family) return;
    family = id;
    resetResult();
    schedulePreview(true);
  }

  /** Arrow keys move between the mode tabs (roving focus). */
  function modeKey(e: KeyboardEvent) {
    const i = MODES.findIndex((m) => m.id === mode);
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const next = MODES[(i + d + MODES.length) % MODES.length];
    selectMode(next.id);
    const bar = (e.currentTarget as HTMLElement).parentElement;
    (bar?.children[MODES.indexOf(next)] as HTMLElement | undefined)?.focus();
  }

  function selectMode(m: Mode) {
    simulating = false;
    if (m === mode) return;
    mode = m;
    resetResult();
    schedulePreview(true);
  }

  function setLayout(l: TrackLayoutMode) {
    patchDraft(mode, { layout: l } as Partial<Drafts[typeof mode]>);
    schedulePreview(true);
  }

  // ------------------------------------------------------------ validation
  let blocker = $derived.by(() => {
    if (catalogLoading && !fam) return 'Caricamento del catalogo…';
    if (!fam) return `La famiglia «${familyLabel(family)}» non è ancora disponibile sul server.`;
    const cmd = draft?.[mode];
    if (!cmd) return 'Preparazione…';
    if (bedApplies && printBed.fit && bedError(printBed.bed)) return `Piano di stampa non valido: ${bedError(printBed.bed)}`;
    if (cmd.kind === 'modular_track') {
      if (!fam.pieces.some((p) => p.id === cmd.piece)) return 'Scegli un pezzo dal catalogo.';
    } else if (cmd.kind === 'track_layout') {
      if (!cmd.items.length) return 'Aggiungi almeno un pezzo al circuito.';
      const ids = new Set(fam.pieces.map((p) => p.id));
      if (cmd.items.some((i) => !ids.has(i.piece))) return 'Il circuito contiene pezzi non presenti nel catalogo.';
    } else if (cmd.kind === 'track_vehicle') {
      if (!fam.vehicles.some((v) => v.role === 'lead')) return 'Questa famiglia non ha ancora veicoli.';
    }
    return '';
  });

  // ------------------------------------------------------------ preview
  let busy = $state(false);
  // the whole circuit is heavy to build in 3D: there the 2D plan is live and the 3D on demand
  let liveByMode = $state<Record<Mode, boolean>>({ piece: true, layout: false, support: true, vehicle: true });
  let live = $derived(liveByMode[mode]);
  let stale = $state(false);
  let error = $state('');
  let warnings = $state<string[]>([]);
  // print splitting: single pieces and whole circuits (supports / vehicles never; the aquatic channel cuts itself)
  let bedApplies = $derived((mode === 'piece' || mode === 'layout') && !trackFamilySplitsItself(family));
  let notes = $derived(bedApplies ? splitBedNotes(warnings) : { bed: [], other: warnings });
  /** the print volume the shown notes were computed with */
  let notesBed = $state<PrintBed | null>(null);

  function changePrintBed(pb: PrintBed) {
    printBed = { ...pb };
    schedulePreview();
  }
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
    busy = false;
    error = 'Calcolo annullato: modifica qualcosa o premi «Aggiorna anteprima» per riprovare.';
    stale = generated.length > 0;
  }
  let timer: ReturnType<typeof setTimeout> | undefined;

  let partLabels = $derived(buildPartLabels(generated));

  onDestroy(() => {
    dropJob();
    ticket++;
    if (timer) clearTimeout(timer);
  });

  function resetResult() {
    dropJob();
    ticket++;
    if (timer) clearTimeout(timer);
    timer = undefined;
    busy = false;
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
    if (!live) return;
    const delay = immediate ? 60 : mode === 'layout' ? 750 : 450;
    timer = setTimeout(() => {
      timer = undefined;
      if (blocker) return;
      void calculate(false);
    }, delay);
  }

  async function calculate(addImmediately: boolean) {
    if (timer) clearTimeout(timer);
    timer = undefined;
    const cmd = currentCommand();
    if (!cmd || blocker) return;
    dropJob();
    const t = ++ticket;
    const j = startJob('track');
    job = j;
    busy = true;
    error = '';
    const command = structuredClone($state.snapshot(cmd)) as TrackCommand;
    delete command.replace_group;
    // the group's own fits, else the project default (always explicit: every connector honours them)
    command.fits = effectiveFits(command.fits, project.fits);
    if (command.kind === 'modular_track' || command.kind === 'track_layout') command.bed = bedApplies ? trackBed(printBed) : null;
    const usedBed = { ...printBed };
    try {
      // the track command does not need the existing scene: send it empty
      const r = await api.mechanical({ ...project, cad_objects: [] }, command, j.call([0, addImmediately ? 1 : 0.85]));
      if (t !== ticket) return;
      const keep = new Set([...r.printable_ids, ...(r.reference_ids ?? [])]);
      // pieces of filament used as pins are cut from the spool: never exported as STL
      const objs = markSpoolReferences(r.objects.filter((o) => keep.has(o.id)));
      warnings = r.warnings ?? [];
      notesBed = usedBed;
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
      if (t === ticket) busy = false;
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

  /** Choose a catalogue piece; raise the start if the piece would go below the floor. */
  function pickPiece(id: string) {
    const def = fam?.pieces.find((p) => p.id === id);
    const step = fam?.height_step ?? 0;
    const need = def ? Math.max(0, -Math.min(0, def.end[2], ...def.points.map((q) => q[2]))) : 0;
    const min = step > 0 ? Math.ceil(need / step - 1e-6) * step : need;
    const current = draft?.piece.elevation ?? 0;
    patchDraft('piece', { piece: id, path: null, elevation: Math.max(current, min) });
  }

  let addLabel = $derived.by(() => {
    if (busy) return 'Calcolo…';
    const n = generated.length && !stale ? ` (${generated.length} pezzi)` : '';
    return editingGroupId ? `Aggiorna nella scena${n}` : `Aggiungi alla scena${n}`;
  });

  let previewTitle = $derived(`${familyLabel(family, fam)} · ${MODES.find((m) => m.id === mode)?.label ?? ''}`);
  let selectedPieceDef = $derived(
    draft && fam ? fam.pieces.find((p) => p.id === draft.piece.piece) : undefined
  );
</script>

<div class="track-builder" class:tb-fullscreen={fullscreen} style="--accent:{color}">
  <div class="tb-top">
    <h4 class="tb-h tb-top-title">Famiglia di piste</h4>
    <button type="button" class="mini tb-expand" onclick={() => (fullscreen = !fullscreen)} title={fullscreen ? 'Torna al pannello laterale' : 'Apri a tutto schermo con anteprima affiancata'}>
      <TrackIcon name={fullscreen ? 'collapse' : 'expand'} size={13} />
      {fullscreen ? 'Riduci' : 'Tutto schermo'}
    </button>
  </div>
  <div class="tb-family">
    <TrackFamilyPicker value={family} {catalogs} loading={catalogLoading} compact={!fullscreen} onChange={selectFamily} />
  </div>

  {#if catalogError}
    <div class="mech-inline-error" role="alert">
      <strong>Catalogo piste non disponibile:</strong> {catalogError}
      <div style="margin-top:6px"><button type="button" class="mini" onclick={() => loadCatalog(true)}>Riprova</button></div>
    </div>
  {:else if !catalogLoading && !fam}
    <div class="tb-unavailable">
      <TrackIcon name={family} size={28} />
      <div>
        <b>{TRACK_FAMILY_META[family].label}: in arrivo</b>
        <p>Il server non offre ancora questa famiglia. {catalogs.length ? 'Puoi usare intanto: ' + catalogs.map((c) => c.label).join(', ') + '.' : 'Nessuna famiglia è ancora disponibile.'}</p>
        <button type="button" class="mini" onclick={() => loadCatalog(true)}>Ricarica catalogo</button>
      </div>
    </div>
  {/if}

  {#if fam}
    <div class="tb-family-info">
      <span class="tb-dot"></span>
      <span>{fam.description || TRACK_FAMILY_META[family].tagline}</span>
      <span class="tb-step" title="Tutti i dislivelli e i sostegni sono multipli di questo passo">ogni livello = <b>{fam.height_step} mm</b></span>
    </div>
  {/if}

  <div class="tb-modes" role="tablist" aria-label="Cosa vuoi creare">
    {#each MODES as m (m.id)}
      <button type="button" role="tab" aria-selected={!simulating && mode === m.id} tabindex={!simulating && mode === m.id ? 0 : -1} class:active={!simulating && mode === m.id} title={m.hint} onclick={() => selectMode(m.id)} onkeydown={modeKey}>
        <TrackIcon name={m.icon} size={16} />
        <span>{m.label}</span>
      </button>
    {/each}
    <button type="button" role="tab" aria-selected={simulating} tabindex={simulating ? 0 : -1} class:active={simulating}
            title="Fai correre i veicoli sul circuito: aggancio, ingombri, dislivelli e velocità" onclick={() => (simulating = true)}>
      <TrackIcon name="simulate" size={16} />
      <span>Simula marcia</span>
    </button>
  </div>

  {#if simulating}
    <div class="tb-sim">
      {#if fam && draft}
        {#if draft.layout.items.length}
          {#key family}
            <TrackSimPanel family={fam} layout={draft.layout} vehicle={draft.vehicle} {color} {fullscreen} />
          {/key}
        {:else}
          <p class="tb-blocker">Componi prima un circuito nella scheda «Circuito»: la simulazione usa quei pezzi e i veicoli della scheda «Veicoli».</p>
        {/if}
      {:else if catalogLoading}
        <div class="mech-empty">Caricamento del catalogo piste…</div>
      {/if}
    </div>
  {:else}
  <div class="tb-workspace" class:split={fullscreen}>
    <div class="tb-controls">
      {#if fam && draft}
        {#if mode === 'layout'}
          <TrackLayoutEditor family={fam} command={draft.layout} {color} planHeight={fullscreen ? 380 : 260} onChange={(p) => patchDraft('layout', p)} />
        {:else if mode === 'piece'}
          {#if selectedPieceDef}
            <TrackPieceInspector
              piece={selectedPieceDef}
              path={draft.piece.path}
              heightStep={fam.height_step}
              {color}
              elevation={draft.piece.elevation}
              title="Pezzo scelto"
              onPathChange={(path: TrackPath | null) => patchDraft('piece', { path })}
              onElevationChange={(v) => patchDraft('piece', { elevation: v })}
            />
            <details class="tb-adv">
              <summary>Giunti e opzioni di stampa</summary>
              <TrackBuildOptions
                connector={draft.piece.connector}
                clearance={draft.piece.clearance}
                ties={draft.piece.ties}
                supports={draft.piece.supports}
                supportMode={draft.piece.support_mode ?? 'full'}
                supportSpan={draft.piece.support_span ?? null}
                supportBase={draft.piece.support_base ?? 0}
                heightStep={fam.height_step}
                raised={draft.piece.elevation > 0 || Math.abs(selectedPieceDef.path.rise ?? 0) > 0 || Math.abs(selectedPieceDef.end[2] ?? 0) > 0}
                onChange={(p) => patchDraft('piece', p)}
              />
            </details>
          {/if}
          <h4 class="tb-h">Catalogo {fam.label}</h4>
          <TrackPieceCatalog
            pieces={fam.pieces}
            {color}
            heightStep={fam.height_step}
            selected={draft.piece.piece}
            maxHeight={fullscreen ? 0 : 420}
            onSelect={pickPiece}
          />
        {:else if mode === 'support'}
          <TrackSupportPanel family={fam} command={draft.support} {color} onChange={(p) => patchDraft('support', p)} />
        {:else}
          <TrackVehiclePanel family={fam} command={draft.vehicle} {color} onChange={(p) => patchDraft('vehicle', p)} />
        {/if}
        {#if bedApplies}
          <PrintBedPanel
            value={printBed}
            userDefault={$printBedDefault}
            {...TRACK_BED_TEXT}
            slowNote={mode === 'layout' ? 'Dividere i pezzi di un circuito intero allunga il calcolo (anche qualche minuto): la barra mostra l’avanzamento.' : 'Dividere il pezzo aggiunge qualche secondo di calcolo.'}
            disabled={busy}
            onChange={changePrintBed}
            onSaveDefault={savePrintBedDefault}
          />
        {/if}
        <FitsPanel
          value={draft[mode].fits ?? null}
          projectDefault={project.fits ?? null}
          {project}
          couponKit="track"
          couponFamily={family}
          showGasket={family === 'aquatic'}
          onChange={(f: Fits | null) => patchDraft(mode, { fits: f } as Partial<Drafts[typeof mode]>)}
          onSaveDefault={onUpdateProject ? (f) => onUpdateProject?.({ ...project, fits: f }) : undefined}
          onAddToScene={(parts) => onAddToScene(parts, null)}
        />
      {:else if catalogLoading}
        <div class="mech-empty">Caricamento del catalogo piste…</div>
      {/if}
    </div>

    <div class="tb-preview">
      {#if fam && draft}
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
          layout={draft[mode].layout}
          {live}
          height={fullscreen ? 520 : 280}
          onLayout={setLayout}
          onLive={(on) => {
            liveByMode[mode] = on;
            if (on && (stale || !generated.length)) schedulePreview(true);
          }}
          onRefresh={() => calculate(false)}
        />

        {#if mode === 'layout' && !live && !generated.length && !busy && !blocker}
          <p class="tb-note">La pianta 2D si aggiorna subito. Il modello 3D del circuito intero richiede qualche secondo: premi «Aggiorna anteprima» quando vuoi vederlo, oppure attiva «Live».</p>
        {/if}
        {#if blocker && !catalogLoading}
          <p class="tb-blocker">{blocker}</p>
        {/if}

        <div class="tb-actions">
          <button type="button" class="primary" disabled={busy || !!blocker || !!error} onclick={addToScene}>
            <TrackIcon name="plus" size={14} />
            {addLabel}
          </button>
          <button type="button" disabled={busy || !!blocker} onclick={() => calculate(false)}>Aggiorna anteprima</button>
        </div>
        {#if editingGroupId}
          <p class="tb-note">Stai modificando un gruppo già in scena: «Aggiorna nella scena» lo sostituisce mantenendo la posizione.</p>
        {/if}

        {#if notes.bed.length}
          <div class="tb-notes tb-bed" role="status">
            <b>{(notesBed ?? printBed).fit ? `Divisione per il piano di stampa · ${bedLabel((notesBed ?? printBed).bed)}` : 'Piano di stampa'}</b>
            <ul>
              {#each notes.bed as w, i (i)}
                <li class:warn={/superano|non /i.test(w)}>{w}</li>
              {/each}
            </ul>
            {#if bedApplies && !printBed.fit && !busy && notes.bed.some((w) => /superano/i.test(w))}
              <button type="button" class="mini primary tb-bed-fix" onclick={() => { changePrintBed({ ...printBed, fit: true }); void calculate(false); }}>
                Dividi i pezzi troppo grandi e rigenera
              </button>
            {/if}
          </div>
        {/if}
        {#if notes.other.length}
          <div class="tb-notes" role="status">
            <b>Note dal generatore</b>
            <ul>
              {#each notes.other as w, i (i)}
                <li class:warn={/aperto|attenzione|support|non |sotto|troppo/i.test(w)}>{w}</li>
              {/each}
            </ul>
          </div>
        {/if}
      {/if}
    </div>
  </div>
  {/if}
</div>

<style>
  .track-builder {
    display: flex;
    flex-direction: column;
    gap: 8px;
    container: trackbuilder / inline-size;
  }
  .track-builder.tb-fullscreen {
    position: fixed;
    inset: 14px;
    z-index: 900;
    background: #101822;
    border: 1px solid #3c546c;
    border-radius: 10px;
    padding: 14px;
    box-shadow: 0 24px 64px rgba(0, 0, 0, 0.72);
    overflow: hidden;
  }
  .tb-top {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .tb-top-title {
    flex: 1;
    margin: 0;
  }
  .tb-family {
    min-width: 0;
  }
  .tb-expand {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    white-space: nowrap;
    border-color: #4f7b9e;
    color: #cbe7ff;
  }
  .tb-family-info {
    display: flex;
    align-items: center;
    gap: 7px;
    font-size: 10.5px;
    color: #a9bfd3;
    line-height: 1.35;
  }
  .tb-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--accent);
    flex-shrink: 0;
  }
  .tb-step {
    margin-left: auto;
    white-space: nowrap;
    padding: 2px 8px;
    border-radius: 999px;
    background: #2a2414;
    border: 1px solid #c99c45;
    color: #fce4a7;
    font-size: 10px;
  }
  .tb-modes {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 3px;
    padding: 3px;
    background: #111922;
    border: 1px solid #253445;
    border-radius: 8px;
  }
  .tb-modes button {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 3px;
    min-width: 0;
    padding: 6px 3px;
    border: 0;
    border-radius: 6px;
    background: transparent;
    color: #9fb4c9;
    font-size: 11px;
    line-height: 1.2;
    text-align: center;
    white-space: normal;
  }
  .tb-modes button span {
    overflow-wrap: anywhere;
  }
  @container trackbuilder (min-width: 520px) {
    .tb-modes button {
      flex-direction: row;
      gap: 6px;
      padding: 7px 6px;
      font-size: 12px;
    }
  }
  .tb-modes button:hover:not(.active) {
    background: #1d2a38;
    color: #dce7f2;
  }
  .tb-modes button.active {
    background: color-mix(in srgb, var(--accent) 24%, #1b2734);
    color: #f4f9fd;
    font-weight: 600;
    box-shadow: inset 0 -2px 0 var(--accent);
  }
  .tb-sim {
    min-width: 0;
  }
  .tb-workspace {
    display: flex;
    flex-direction: column;
    gap: 10px;
    min-height: 0;
  }
  .tb-workspace.split {
    display: grid;
    grid-template-columns: minmax(360px, 480px) minmax(0, 1fr);
    gap: 14px;
    flex: 1;
    overflow: hidden;
  }
  .tb-workspace.split .tb-controls,
  .tb-workspace.split .tb-preview {
    overflow-y: auto;
    padding-right: 4px;
  }
  .tb-controls,
  .tb-preview {
    display: flex;
    flex-direction: column;
    gap: 8px;
    min-height: 0;
  }
  .tb-controls > *,
  .tb-preview > * {
    flex-shrink: 0;
  }
  .tb-h {
    margin: 4px 0 0;
    font-size: 10px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: #83b2ac;
  }
  .tb-adv {
    padding: 5px 8px;
    background: #131f2b;
    border: 1px solid #2a3e52;
    border-radius: 6px;
    font-size: 11px;
  }
  .tb-adv summary {
    cursor: pointer;
    color: #9ec0dc;
    font-weight: 600;
  }
  .tb-adv[open] summary {
    margin-bottom: 6px;
  }
  .tb-actions {
    display: flex;
    gap: 6px;
    flex-wrap: wrap;
  }
  .tb-actions .primary {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    flex: 1;
    justify-content: center;
  }
  .tb-blocker {
    margin: 0;
    font-size: 11px;
    color: #f4d38d;
    padding: 5px 8px;
    border: 1px solid #d6a04488;
    background: #2f2516;
    border-radius: 6px;
  }
  .tb-note {
    margin: 0;
    font-size: 10px;
    color: #8fb0cc;
  }
  .tb-notes {
    font-size: 10.5px;
    padding: 6px 9px;
    background: #131f2b;
    border: 1px solid #2a3e52;
    border-radius: 6px;
    color: #c4d4e3;
  }
  .tb-notes ul {
    margin: 4px 0 0;
    padding-left: 16px;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .tb-notes li.warn {
    color: #f4d38d;
  }
  .tb-notes.tb-bed {
    border-color: #4fa991;
    color: #cfe9df;
  }
  .tb-bed-fix {
    margin-top: 6px;
  }
  .tb-unavailable {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    padding: 10px;
    border: 1px dashed #4a5f74;
    border-radius: 8px;
    color: #9fb4c9;
    background: #141d27;
  }
  .tb-unavailable b {
    color: #e4eef7;
    font-size: 12px;
  }
  .tb-unavailable p {
    margin: 3px 0 6px;
    font-size: 10.5px;
    line-height: 1.4;
  }
</style>
