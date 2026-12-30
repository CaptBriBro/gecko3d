<script lang="ts">
  import { onDestroy } from 'svelte';
  import { api } from '$lib/services/api';
  import type { TrackFamilyCatalog, TrackLayoutCommand, TrackLayoutItem, TrackPath, TrackPlan } from '$lib/models/track';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import { familyPresets, localPlan, minimumElevation, planSignature, type TrackPreset } from '$lib/editor/trackPlan';
  import TrackBuildOptions from './TrackBuildOptions.svelte';
  import TrackElevationProfile from './TrackElevationProfile.svelte';
  import TrackHeightPanel from './TrackHeightPanel.svelte';
  import { isRaised } from '$lib/editor/trackHeights';
  import TrackLevelStepper from './TrackLevelStepper.svelte';
  import TrackPieceCatalog from './TrackPieceCatalog.svelte';
  import TrackPieceInspector from './TrackPieceInspector.svelte';
  import TrackPlanView from './TrackPlanView.svelte';
  import TrackPresetPicker from './TrackPresetPicker.svelte';
  import TrackSequenceList from './TrackSequenceList.svelte';

  const MAX_ITEMS = 40;

  // Circuit editor: sequence of pieces + live 2D plan (server-checked) + profile.
  let {
    family,
    command,
    color,
    planHeight = 280,
    onChange
  }: {
    family: TrackFamilyCatalog;
    command: TrackLayoutCommand;
    color: string;
    planHeight?: number;
    onChange: (patch: Partial<TrackLayoutCommand>) => void;
  } = $props();

  let selected = $state(-1);
  let tab = $state<'pieces' | 'selected' | 'options'>('pieces');
  let serverPlan = $state<{ sig: string; plan: TrackPlan } | null>(null);
  let planError = $state('');
  let planLoading = $state(false);
  let timer: ReturnType<typeof setTimeout> | undefined;
  let ticket = 0;

  onDestroy(() => {
    ticket++;
    if (timer) clearTimeout(timer);
  });

  let step = $derived(family.height_step);
  let presets = $derived(familyPresets(family));
  let curated = $derived(presets.some((p) => p.curated));
  let examplesOpen = $state(true);
  let sig = $derived(planSignature(family.id, command.items, command.elevation));
  let local = $derived(localPlan(command.items, family.pieces, command.elevation));
  let plan = $derived<TrackPlan | null>(serverPlan && serverPlan.sig === sig ? serverPlan.plan : local);
  let approximate = $derived(!(serverPlan && serverPlan.sig === sig) && !!local?.approximate);
  let heights = $derived(plan?.pieces.map((p) => p.start[2]) ?? []);
  let selectedItem = $derived(selected >= 0 ? command.items[selected] : undefined);
  let selectedDef = $derived(selectedItem ? family.pieces.find((p) => p.id === selectedItem.piece) : undefined);
  let minElevation = $derived(minimumElevation(command.items, family.pieces, step));
  let maxZ = $derived(Math.max(0, ...(plan?.pieces ?? []).flatMap((p) => p.points.map((q) => q[2]))));
  let missing = $derived(local?.missing ?? []);

  $effect(() => {
    // re-check the plan on the server after edits (debounced)
    const currentSig = sig;
    const items = $state.snapshot(command.items) as TrackLayoutItem[];
    const elevation = command.elevation;
    const fid = family.id;
    if (timer) clearTimeout(timer);
    if (!items.length) {
      planError = '';
      planLoading = false;
      return;
    }
    planLoading = true;
    timer = setTimeout(async () => {
      const t = ++ticket;
      try {
        const p = await api.trackPlan(fid, items, elevation);
        if (t !== ticket) return;
        serverPlan = { sig: currentSig, plan: p };
        planError = '';
      } catch (e) {
        if (t !== ticket) return;
        planError = formatMechanicalError(e);
      } finally {
        if (t === ticket) planLoading = false;
      }
    }, 260);
  });

  $effect(() => {
    if (selected >= command.items.length) selected = command.items.length - 1;
  });

  function setItems(items: TrackLayoutItem[], select = selected) {
    const patch: Partial<TrackLayoutCommand> = { items };
    const need = minimumElevation(items, family.pieces, step);
    if (command.elevation < need) patch.elevation = need;
    onChange(patch);
    selected = Math.min(select, items.length - 1);
  }

  function addPiece(id: string) {
    if (command.items.length >= MAX_ITEMS) return;
    const at = selected >= 0 ? selected + 1 : command.items.length;
    const items = [...command.items];
    items.splice(at, 0, { piece: id, options: {} });
    setItems(items, at);
  }

  function replaceSelected(id: string) {
    if (selected < 0) return addPiece(id);
    const items = command.items.map((it, i) => (i === selected ? { piece: id, options: {} } : it));
    setItems(items);
  }

  function move(i: number, delta: number) {
    const j = i + delta;
    if (j < 0 || j >= command.items.length) return;
    const items = [...command.items];
    [items[i], items[j]] = [items[j], items[i]];
    setItems(items, j);
  }

  function duplicate(i: number) {
    if (command.items.length >= MAX_ITEMS) return;
    const items = [...command.items];
    items.splice(i + 1, 0, structuredClone($state.snapshot(command.items[i])) as TrackLayoutItem);
    setItems(items, i + 1);
  }

  function remove(i: number) {
    setItems(
      command.items.filter((_, k) => k !== i),
      Math.max(-1, Math.min(i, command.items.length - 2))
    );
  }

  function clear() {
    if (command.items.length > 3 && !confirm('Svuotare tutto il circuito?')) return;
    setItems([], -1);
  }

  function pickPreset(p: TrackPreset) {
    if (command.items.length && !confirm(`Sostituire il circuito attuale con «${p.label}»?`)) return;
    const patch: Partial<TrackLayoutCommand> = {
      items: structuredClone($state.snapshot(p.items)) as TrackLayoutItem[],
      elevation: Math.max(p.elevation, minimumElevation(p.items, family.pieces, step))
    };
    if (p.supports !== undefined) patch.supports = p.supports;
    if (p.vehicle !== undefined) patch.vehicle = p.vehicle;
    onChange(patch);
    selected = -1;
  }

  function setPath(path: TrackPath | null) {
    if (selected < 0) return;
    setItems(command.items.map((it, i) => (i === selected ? { ...it, path } : it)));
  }

  function selectPiece(i: number) {
    selected = i === selected ? -1 : i;
    if (selected >= 0) tab = 'selected';
  }
</script>

<div class="tle">
  <details class="tle-block" bind:open={examplesOpen}>
    <summary class="tle-title">
      <h4>Esempi pronti</h4>
      <small>{curated ? `${presets.length} circuiti verificati per ${family.label}` : `calcolati dal catalogo ${family.label}`}</small>
    </summary>
    <TrackPresetPicker {presets} pieces={family.pieces} {color} heightStep={step} onPick={pickPreset} />
  </details>

  <TrackPlanView
    {plan}
    {color}
    deckWidth={family.deck_width}
    heightStep={step}
    {selected}
    height={planHeight}
    {approximate}
    loading={planLoading}
    onSelect={selectPiece}
  />
  {#if planError}
    <div class="mech-inline-error" role="alert"><strong>Pianta non verificata:</strong> {planError}</div>
  {/if}
  {#if missing.length}
    <div class="mech-inline-error" role="alert">Pezzi non presenti nel catalogo attuale: {missing.join(', ')}. Rimuovili o sostituiscili.</div>
  {/if}
  {#if plan && !plan.closed && command.items.length > 2}
    <p class="tle-note">
      Il circuito è aperto: mancano {plan.closure_gap.toFixed(0)} mm e {plan.closure_yaw.toFixed(0)}° per tornare alla partenza. Va bene per un
      percorso aperto; per un anello aggiungi curve fino a sommare 360° e rettilinei uguali sui due lati.
    </p>
  {/if}

  <TrackElevationProfile {plan} {color} heightStep={step} {selected} onSelect={selectPiece} />
  <TrackHeightPanel
    {family}
    {plan}
    items={command.items}
    elevation={command.elevation}
    base={command.support_base ?? 0}
    onApply={(p) => onChange(p)}
  />
  {#if maxZ > 0}
    <p class="tle-note">Punto più alto: {Math.round(maxZ)} mm ({(maxZ / step).toFixed(1)} livelli da {step} mm).</p>
  {/if}

  <TrackSequenceList
    items={command.items}
    pieces={family.pieces}
    {color}
    {selected}
    max={MAX_ITEMS}
    {heights}
    heightStep={step}
    onSelect={selectPiece}
    onMove={move}
    onDuplicate={duplicate}
    onRemove={remove}
    onClear={clear}
  />

  <div class="tab-strip tle-tabs" role="tablist">
    <button type="button" role="tab" aria-selected={tab === 'pieces'} class:active={tab === 'pieces'} onclick={() => (tab = 'pieces')}>Catalogo pezzi</button>
    <button type="button" role="tab" aria-selected={tab === 'selected'} class:active={tab === 'selected'} onclick={() => (tab = 'selected')}>
      Pezzo selezionato{selected >= 0 ? ` (${selected + 1})` : ''}
    </button>
    <button type="button" role="tab" aria-selected={tab === 'options'} class:active={tab === 'options'} onclick={() => (tab = 'options')}>Quota e stampa</button>
  </div>

  {#if tab === 'pieces'}
    <p class="tle-note">
      {command.items.length >= MAX_ITEMS
        ? `Hai raggiunto il massimo di ${MAX_ITEMS} pezzi per circuito.`
        : selected >= 0
          ? `«Aggiungi» inserisce il pezzo dopo il n. ${selected + 1}. Clic sulla scheda per sostituire il pezzo selezionato.`
          : '«Aggiungi» mette il pezzo in fondo al circuito.'}
    </p>
    <TrackPieceCatalog
      pieces={family.pieces}
      {color}
      heightStep={step}
      selected={selectedItem?.piece ?? ''}
      actionLabel={command.items.length >= MAX_ITEMS ? '' : 'Aggiungi'}
      actionTitle={selected >= 0 ? `Inserisci dopo il pezzo ${selected + 1}` : 'Aggiungi in fondo'}
      maxHeight={360}
      onSelect={(id) => (selected >= 0 ? replaceSelected(id) : addPiece(id))}
      onAction={addPiece}
    />
  {:else if tab === 'selected'}
    {#if selectedItem && selectedDef}
      <TrackPieceInspector
        piece={selectedDef}
        path={selectedItem.path}
        heightStep={step}
        {color}
        title="Pezzo n. {selected + 1} · parte a {Math.round(heights[selected] ?? 0)} mm"
        onPathChange={setPath}
      />
    {:else}
      <p class="tle-note">Seleziona un pezzo nella pianta, nel profilo o nell’elenco per modificarlo.</p>
    {/if}
  {:else}
    <TrackLevelStepper
      label="Quota di partenza del primo pezzo"
      value={command.elevation}
      step={step}
      min={minElevation}
      max={800}
      hint={`Ogni livello = ${step} mm. ${minElevation > 0 ? `Il circuito scende: serve almeno ${minElevation} mm di partenza per non andare sotto il pavimento.` : 'Con quota 0 il primo pezzo appoggia a terra.'}`}
      onChange={(v) => onChange({ elevation: v })}
    />
    <TrackBuildOptions
      connector={command.connector}
      clearance={command.clearance}
      ties={command.ties}
      supports={command.supports}
      supportMode={command.support_mode ?? 'full'}
      supportSpan={command.support_span ?? null}
      supportBase={command.support_base ?? 0}
      heightStep={step}
      raised={isRaised(plan) || maxZ > 0}
      onChange={(p) => onChange(p)}
    />
    <label class="check tle-check">
      <input type="checkbox" checked={command.vehicle} onchange={(e) => onChange({ vehicle: e.currentTarget.checked })} />
      Metti un veicolo di esempio sul primo pezzo
    </label>
  {/if}
</div>

<style>
  .tle {
    display: flex;
    flex-direction: column;
    gap: 7px;
  }
  .tle-block {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .tle-title {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 2px 6px;
    cursor: pointer;
    list-style: none;
    margin-bottom: 4px;
  }
  .tle-title::-webkit-details-marker {
    display: none;
  }
  .tle-title::before {
    content: '▸';
    font-size: 10px;
    color: #83b2ac;
    transition: transform 0.12s;
  }
  details[open] > .tle-title::before {
    transform: rotate(90deg);
  }
  h4 {
    margin: 0;
    font-size: 10px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: #83b2ac;
  }
  .tle-title small {
    font-size: 9.5px;
  }
  .tle-note {
    margin: 0;
    font-size: 10.5px;
    color: #9fb8cf;
    line-height: 1.4;
  }
  .tle-tabs {
    margin-bottom: 0;
  }
  .tle-check {
    font-size: 11px;
    margin: 2px 0;
  }
  .tle-check input {
    width: auto;
  }
</style>
