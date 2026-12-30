<script lang="ts">
  import { untrack } from 'svelte';
  import { api } from '$lib/services/api';
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import type { CadObject, Project } from '$lib/models/project';
  import { TRACK_FAMILY_META, type TrackFamilyCatalog, type TrackFamilyId, type TrackLayoutCommand, type TrackPlan, type TrackVehicleCommand } from '$lib/models/track';
  import { buildPresets, curatedPresets, familyColor, loadTrackCatalog, localPlan, minimumElevation, planSignature, type TrackPreset } from '$lib/editor/trackPlan';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import {
    GUIDED_PATHS,
    trackClosureNote,
    trackGuideCommands,
    trackGuideDefaults,
    trackShapeOptions,
    trackStepIssue,
    type TrackGuideDraft,
    type TrackShapeId
  } from '$lib/workflow/guidedBuild';
  import TrackBuildOptions from '../track/TrackBuildOptions.svelte';
  import TrackFamilyPicker from '../track/TrackFamilyPicker.svelte';
  import TrackLayoutEditor from '../track/TrackLayoutEditor.svelte';
  import TrackLevelStepper from '../track/TrackLevelStepper.svelte';
  import TrackMiniPlan from '../track/TrackMiniPlan.svelte';
  import TrackPlanView from '../track/TrackPlanView.svelte';
  import TrackVehiclePanel from '../track/TrackVehiclePanel.svelte';
  import GuidedResult from './GuidedResult.svelte';
  import { get } from 'svelte/store';
  import PrintBedPanel from '../fits/PrintBedPanel.svelte';
  import { TRACK_BED_TEXT, bedError, bedLabel, trackBed, trackFamilySplitsItself, type PrintBed } from '$lib/models/printBed';
  import { printBedDefault, savePrintBedDefault } from '$lib/stores/printBed';
  import FitsPanel from '../fits/FitsPanel.svelte';
  import GuidedSteps from './GuidedSteps.svelte';

  // Guided path "Crea un circuito": family → shape → heights → vehicle → preview → scene.
  // Every step reuses the Piste & Binari components; the result uses the same commands.
  let {
    project,
    initialFamily = 'train',
    onAddToScene,
    onExit,
    onOpenBuilder
  }: {
    project: Project;
    initialFamily?: TrackFamilyId;
    onAddToScene?: (parts: CadObject[], replaceGroupId?: string | null) => void;
    onExit?: () => void;
    onOpenBuilder?: (family: TrackFamilyId) => void;
  } = $props();

  let catalogs = $state<TrackFamilyCatalog[]>([]);
  let loading = $state(true);
  let loadError = $state('');
  let draft = $state<TrackGuideDraft>(trackGuideDefaults(untrack(() => initialFamily)));
  let index = $state(0);

  async function load(force = false) {
    loading = true;
    loadError = '';
    try {
      catalogs = await loadTrackCatalog(force);
      if (!catalogs.some((c) => c.id === draft.family) && catalogs[0]) draft.family = catalogs[0].id;
      if (!draft.items.length) applyShape(draft.shape);
    } catch (e) {
      loadError = formatMechanicalError(e);
    } finally {
      loading = false;
    }
  }
  void load();

  let fam = $derived(catalogs.find((c) => c.id === draft.family) ?? null);
  let color = $derived(familyColor(draft.family, fam));
  let presets = $derived(fam ? guidePresets(fam) : []);
  let shapes = $derived(trackShapeOptions(presets));
  let minElevation = $derived(fam ? minimumElevation(draft.items, fam.pieces, fam.height_step) : 0);
  let local = $derived(fam ? localPlan(draft.items, fam.pieces, draft.elevation) : null);

  // authoritative plan from the server (closure), debounced
  let serverPlan = $state<{ sig: string; plan: TrackPlan } | null>(null);
  let sig = $derived(planSignature(draft.family, draft.items, draft.elevation));
  let planTimer: ReturnType<typeof setTimeout> | undefined;
  $effect(() => {
    const s = sig;
    const fid = draft.family;
    const items = $state.snapshot(draft.items);
    const elevation = draft.elevation;
    if (!items.length) return;
    if (planTimer) clearTimeout(planTimer);
    planTimer = setTimeout(async () => {
      try {
        const plan = await api.trackPlan(fid, items, elevation);
        if (s === sig) serverPlan = { sig: s, plan };
      } catch {
        // keep the local plan
      }
    }, 400);
    return () => planTimer && clearTimeout(planTimer);
  });
  let plan = $derived<TrackPlan | null>(serverPlan?.sig === sig ? serverPlan.plan : local);
  let closed = $derived<boolean | null>(plan ? plan.closed : null);

  let ctx = $derived({
    families: catalogs.map((c) => c.id),
    heightStep: fam?.height_step ?? 0,
    minElevation,
    hasVehicles: !!fam?.vehicles.some((v) => v.role === 'lead'),
    closed
  });
  let issues = $derived(GUIDED_PATHS.track.steps.map((s) => trackStepIssue(s.id, draft, ctx)));
  let stepId = $derived(GUIDED_PATHS.track.steps[index]?.id ?? 'family');

  /** Curated examples first (verified on the server), computed presets as a fallback. */
  function guidePresets(f: TrackFamilyCatalog): TrackPreset[] {
    const curated = curatedPresets(f);
    const ids = new Set(curated.map((p) => p.id));
    return [...curated, ...buildPresets(f).filter((p) => !ids.has(p.id))];
  }

  function applyShape(id: TrackShapeId) {
    const f = catalogs.find((c) => c.id === draft.family);
    if (!f) {
      draft.shape = id;
      return;
    }
    const all = guidePresets(f);
    const opt = trackShapeOptions(all).find((o) => o.id === id);
    const preset = all.find((p) => p.id === opt?.preset);
    let items = preset ? structuredClone(preset.items) : [];
    if (!items.length && id === 'free') {
      const straight = f.pieces.find((p) => Math.abs(p.end[3]) < 1e-3 && Math.abs(p.end[2]) < 1e-3 && Math.abs(p.end[1]) < 1e-3);
      if (straight) items = [{ piece: straight.id, options: {} }, { piece: straight.id, options: {} }];
    }
    draft.shape = id;
    draft.items = items;
    draft.expectOpen = preset?.closed === false;
    if (preset?.supports !== undefined) draft.supports = preset.supports;
    draft.elevation = Math.max(minimumElevation(items, f.pieces, f.height_step), preset?.elevation ?? 0);
  }

  function selectFamily(id: TrackFamilyId) {
    if (id === draft.family) return;
    draft = { ...trackGuideDefaults(id), shape: draft.shape, layout: draft.layout };
    applyShape(draft.shape);
  }

  let layoutCommand = $derived<TrackLayoutCommand>(trackGuideCommands(draft).layout);
  let vehicleCommand = $derived<TrackVehicleCommand>(
    trackGuideCommands({ ...draft, vehicle: true }).vehicle as TrackVehicleCommand
  );
  // print volume: the user's printer (shared with the castle kit); ticked = split oversized pieces
  let printBed = $state<PrintBed>({ ...get(printBedDefault) });
  let bedApplies = $derived(!trackFamilySplitsItself(draft.family));
  let bedProblem = $derived(printBed.fit ? bedError(printBed.bed) : '');
  let commands = $derived.by<MechanicalCommand[]>(() => {
    const c = trackGuideCommands(draft, project.fits ?? null, bedApplies && !bedProblem ? trackBed(printBed) : null);
    return c.vehicle ? [c.layout, c.vehicle] : [c.layout];
  });
</script>

<GuidedSteps path="track" {index} {issues} {onExit} onIndex={(i) => (index = i)}>
  {#if loadError}
    <div class="mech-inline-error" role="alert">Catalogo piste non disponibile: {loadError} <button type="button" class="mini" onclick={() => load(true)}>Riprova</button></div>
  {:else if loading && !catalogs.length}
    <div class="mech-empty">Caricamento del catalogo piste…</div>
  {:else if stepId === 'family'}
    <TrackFamilyPicker value={draft.family} {catalogs} {loading} onChange={selectFamily} />
    <p class="tg-note">{fam?.description || TRACK_FAMILY_META[draft.family].tagline}{fam ? ` · ogni livello di altezza = ${fam.height_step} mm` : ''}</p>
  {:else if fam && stepId === 'shape'}
    <div class="tg-shapes" role="radiogroup" aria-label="Forma del circuito">
      {#each shapes as s (s.id)}
        {@const p = presets.find((x) => x.id === s.preset)}
        {@const pplan = p ? localPlan(p.items, fam.pieces, p.elevation) : null}
        <button type="button" role="radio" aria-checked={draft.shape === s.id} class:active={draft.shape === s.id} disabled={!s.available} title={s.available ? (p?.description ?? s.hint) : 'Questa famiglia non ha ancora i pezzi per questa forma'} onclick={() => applyShape(s.id)}>
          {#if pplan}<span class="tg-plan"><TrackMiniPlan plan={pplan} {color} heightStep={fam.height_step} width={150} height={74} /></span>{:else}<span class="tg-free">✎</span>{/if}
          <b>{s.label}</b>
          {#if p && s.available}<span class="tg-example">{p.label} · {p.items.length} pezzi</span>{/if}
          <small>{s.available ? s.hint : 'non disponibile per questa famiglia'}</small>
        </button>
      {/each}
    </div>
    <details class="tg-adv">
      <summary>Modifica pezzo per pezzo ({draft.items.length} pezzi)</summary>
      <TrackLayoutEditor family={fam} command={layoutCommand} {color} planHeight={240} onChange={(p) => {
        if (p.items) draft.items = p.items;
        if (p.elevation !== undefined) draft.elevation = p.elevation;
        if (p.supports !== undefined) draft.supports = p.supports;
        if (p.connector !== undefined) draft.connector = p.connector;
        if (p.ties !== undefined) draft.ties = p.ties;
        if (p.clearance !== undefined) draft.clearance = p.clearance;
      }} />
    </details>
  {:else if fam && stepId === 'heights'}
    <TrackLevelStepper label="Altezza della partenza" value={draft.elevation} step={fam.height_step} min={minElevation} max={800} hint={minElevation > 0 ? `Con questa forma serve almeno ${minElevation} mm perché il circuito non scenda sotto il pavimento.` : 'A terra va benissimo per un circuito in piano.'} onChange={(v) => (draft.elevation = v)} />
    <TrackBuildOptions connector={draft.connector} clearance={draft.clearance} ties={draft.ties} supports={draft.supports} supportMode={draft.support_mode ?? 'full'} supportSpan={draft.support_span ?? null} supportBase={draft.support_base ?? 0} raised={draft.elevation > 0 || !!local?.pieces.some((p) => p.points.some((q) => q[2] > 1e-6))} onChange={(p) => Object.assign(draft, p)} />
  {:else if fam && stepId === 'vehicle'}
    <label class="check"><input type="checkbox" checked={draft.vehicle} onchange={(e) => (draft.vehicle = e.currentTarget.checked)} /> Aggiungi un veicolo da stampare</label>
    {#if draft.vehicle}
      <TrackVehiclePanel family={fam} command={vehicleCommand} {color} onChange={(p) => {
        if (p.style !== undefined) draft.vehicleStyle = p.style;
        if (p.modules !== undefined) draft.modules = p.modules;
        if (p.module_style !== undefined) draft.moduleStyle = p.module_style;
      }} />
    {/if}
  {:else if fam && stepId === 'preview'}
    <TrackPlanView {plan} {color} deckWidth={fam.deck_width} heightStep={fam.height_step} height={260} approximate={serverPlan?.sig !== sig} />
    <p class="tg-closure" class:ok={closed} class:open={closed === false}>{trackClosureNote(draft, closed)}</p>
    {#if closed === false && draft.shape !== 'free'}
      <button type="button" class="mini" onclick={() => (index = 1)}>Torna alla forma</button>
    {/if}
  {:else if fam && stepId === 'advanced'}
    <p class="tg-note">Facoltativo: se è la prima stampa lascia «Normale». Con «Stampa provino» ottieni una piastrina con i giunti veri a 5 giochi diversi.</p>
    <FitsPanel
      value={draft.fits ?? null}
      projectDefault={project.fits ?? null}
      {project}
      couponKit="track"
      couponFamily={draft.family}
      showGasket={draft.family === 'aquatic'}
      open
      onChange={(f) => (draft.fits = f)}
      onAddToScene={onAddToScene ? (parts) => onAddToScene?.(parts, null) : undefined}
    />
  {:else if fam && stepId === 'finish'}
    {#if bedApplies}
      <PrintBedPanel
        value={printBed}
        userDefault={$printBedDefault}
        {...TRACK_BED_TEXT}
        slowNote="Con la divisione l’anteprima del circuito richiede più tempo (anche qualche minuto): la barra mostra l’avanzamento."
        onChange={(pb) => (printBed = { ...pb })}
        onSaveDefault={savePrintBedDefault}
      />
      {#if bedProblem}<p class="mech-inline-error" role="alert">Piano di stampa non valido: {bedProblem}</p>{/if}
    {/if}
    <GuidedResult
      {project}
      {commands}
      layout={draft.layout === 'print' ? 'print' : 'assembly'}
      title={`${fam.label} · circuito guidato`}
      addLabel="Aggiungi il circuito alla scena"
      bedNotesTitle={bedApplies ? (printBed.fit && !bedProblem ? `Divisione per il piano di stampa · ${bedLabel(printBed.bed)}` : 'Piano di stampa') : ''}
      onLayout={(l) => (draft.layout = l)}
      {onAddToScene}
    />
    <p class="tg-note">
      «Per la stampa» dispone i pezzi separati sul piatto; «Montato» mostra il circuito finito.
      {#if onOpenBuilder}<button type="button" class="mini" onclick={() => onOpenBuilder?.(draft.family)}>Apri l’editor completo</button>{/if}
    </p>
  {/if}
</GuidedSteps>

<style>
  .tg-note {
    margin: 0;
    font-size: 10.5px;
    color: var(--muted);
  }
  .tg-shapes {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 5px;
  }
  .tg-shapes button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 6px 4px;
    background: #141d27;
    border-color: #2a3b4e;
    border-radius: 8px;
  }
  .tg-shapes button.active {
    border-color: #69c7b2;
    background: #172a28;
  }
  .tg-shapes b {
    font-size: 11.5px;
  }
  .tg-plan {
    display: block;
    width: 100%;
    max-width: 170px;
  }
  .tg-example {
    font-size: 10px;
    color: #cfe3f3;
    text-align: center;
  }
  .tg-shapes small {
    font-size: 9.5px;
    text-align: center;
  }
  .tg-free {
    display: grid;
    place-items: center;
    height: 50px;
    font-size: 26px;
    color: #69c7b2;
  }
  .tg-adv {
    padding: 5px 8px;
    background: #131f2b;
    border: 1px solid #2a3e52;
    border-radius: 6px;
    font-size: 11px;
  }
  .tg-adv summary {
    cursor: pointer;
    color: #9ec0dc;
    font-weight: 600;
  }
  .tg-closure {
    margin: 0;
    font-size: 11px;
    padding: 5px 8px;
    border-radius: 6px;
    border: 1px solid #2a3e52;
  }
  .tg-closure.ok {
    color: #bff0dc;
    border-color: #3f8f74;
    background: #173229;
  }
  .tg-closure.open {
    color: #f4d38d;
    border-color: #d6a04488;
    background: #2f2516;
  }
</style>
