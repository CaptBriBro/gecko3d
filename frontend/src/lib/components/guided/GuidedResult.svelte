<script lang="ts">
  import { onDestroy } from 'svelte';
  import { api } from '$lib/services/api';
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import { buildPartLabels, formatMechanicalError } from '$lib/editor/irisHelpers';
  import { pieceSummary } from '$lib/workflow/guidedBuild';
  import { isCancelError, jobSpans, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
  import TrackPreviewCard from '../track/TrackPreviewCard.svelte';
  import { markSpoolReferences, splitBedNotes } from '$lib/models/printBed';

  // Last step of a guided path: 3D preview of one or more commands (each becomes
  // its own scene group), piece count, Montato / Per la stampa and "Aggiungi".
  let {
    project,
    commands,
    layout,
    title,
    busyText = 'Calcolo del modello 3D… può richiedere qualche secondo.',
    addLabel = 'Aggiungi alla scena',
    bedNotesTitle = '',
    onLayout,
    onAddToScene,
    onDone
  }: {
    project: Project;
    commands: MechanicalCommand[];
    layout: 'assembly' | 'print';
    title: string;
    busyText?: string;
    addLabel?: string;
    /** when set, the print-volume notes (split pieces, parts too big) get their own box with this title */
    bedNotesTitle?: string;
    onLayout: (l: 'assembly' | 'print') => void;
    onAddToScene?: (parts: CadObject[], replaceGroupId?: string | null) => void;
    onDone?: () => void;
  } = $props();

  let busy = $state(false);
  let seconds = $state(0);
  let error = $state('');
  let warnings = $state<string[]>([]);
  let groups = $state<CadObject[][]>([]);
  let meshes = $state.raw<Mesh[]>([]);
  let builtKey = $state('');
  let added = $state(false);
  let ticket = 0;
  let clock: ReturnType<typeof setInterval> | undefined;
  let job = $state<ProgressJob | null>(null);
  let notes = $derived(bedNotesTitle ? splitBedNotes(warnings) : { bed: [], other: warnings });
  onDestroy(() => {
    if (job && busy) {
      job.abort();
      void api.cancelProgress(job.id).catch(() => {});
    }
    ticket++;
    if (clock) clearInterval(clock);
  });

  function cancel() {
    job?.abort(); // the loader already asked the server to stop
    job = null;
    ticket++;
    setBusy(false);
    error = 'Calcolo annullato: premi «Genera anteprima 3D» per riprovare.';
  }

  let key = $derived(JSON.stringify(commands));
  let stale = $derived(!!builtKey && builtKey !== key);
  let all = $derived(groups.flat());
  let labels = $derived(buildPartLabels(all));
  // reference parts (e.g. pieces of filament used as pins) are not printed
  let summary = $derived(pieceSummary(all.filter((o) => !o.manufacturing_reference).map((o) => o.name)));
  let references = $derived(all.filter((o) => o.manufacturing_reference).length);

  function setBusy(on: boolean) {
    busy = on;
    if (clock) clearInterval(clock);
    clock = undefined;
    seconds = 0;
    if (on) clock = setInterval(() => (seconds += 1), 1000);
  }

  async function build(): Promise<CadObject[][] | null> {
    const t = ++ticket;
    const j = startJob('guide');
    job = j;
    setBusy(true);
    error = '';
    const k = key;
    const spans = jobSpans(commands.length);
    try {
      const out: CadObject[][] = [];
      const notes: string[] = [];
      for (const [i, c] of commands.entries()) {
        const command = structuredClone($state.snapshot(c)) as MechanicalCommand;
        const r = await api.mechanical({ ...project, cad_objects: [] }, command, j.call(spans.generate[i]));
        if (t !== ticket) return null;
        const keep = new Set([...r.printable_ids, ...(r.reference_ids ?? [])]);
        // pieces of filament used as pins (role 'reference') are cut from the spool: never exported as STL
        out.push(markSpoolReferences(r.objects.filter((o) => keep.has(o.id))));
        notes.push(...(r.warnings ?? []));
      }
      const flat = out.flat();
      const m = await api.mesh(flat, false, j.call(spans.mesh));
      if (t !== ticket) return null;
      if (m.errors.length) throw Error(m.errors.join('; '));
      const ids = new Set(flat.map((o) => o.id));
      groups = out;
      meshes = m.meshes.filter((x) => ids.has(x.id));
      warnings = notes;
      builtKey = k;
      added = false;
      return out;
    } catch (e) {
      if (t === ticket) error = isCancelError(e) ? 'Calcolo annullato.' : formatMechanicalError(e);
      return null;
    } finally {
      if (t === ticket) setBusy(false);
    }
  }

  async function add() {
    if (!onAddToScene) return;
    const g = groups.length && !stale && !error ? groups : await build();
    if (!g) return;
    for (const parts of g) if (parts.length) onAddToScene($state.snapshot(parts) as CadObject[], null);
    added = true;
    onDone?.();
  }
</script>

<div class="gr">
  <TrackPreviewCard
    {meshes}
    partLabels={labels}
    {title}
    {busy}
    {error}
    {stale}
    hasResult={all.length > 0}
    partCount={all.length}
    {layout}
    live={false}
    showLive={false}
    refreshLabel="Genera anteprima 3D"
    {busyText}
    progressId={job?.id ?? null}
    onCancel={cancel}
    onLayout={(l) => onLayout(l)}
    onLive={() => void build()}
    onRefresh={() => void build()}
  />
  <div class="gr-actions">
    <button type="button" disabled={busy || !commands.length} onclick={() => void build()}>{all.length && !stale ? 'Rigenera anteprima' : 'Genera anteprima 3D'}</button>
    {#if onAddToScene}
      <button type="button" class="primary" disabled={busy || !commands.length} onclick={add}>{busy ? `Calcolo… ${seconds} s` : addLabel}{all.length && !stale ? ` (${all.length} pezzi)` : ''}</button>
    {/if}
  </div>
  {#if added}<p class="gr-ok" role="status">Fatto! I pezzi sono nella scena: li trovi nell’albero a sinistra e puoi modificarli con «Modifica…».</p>{/if}
  {#if all.length && !stale}
    <div class="gr-summary">
      <b>{summary.total} {summary.total === 1 ? 'pezzo da stampare' : 'pezzi da stampare'}</b>
      <ul>
        {#each summary.groups.slice(0, 10) as g (g.label)}<li>{g.count} × {g.label}</li>{/each}
        {#if summary.groups.length > 10}<li>… e altri {summary.groups.length - 10} tipi</li>{/if}
      </ul>
      {#if references}<small>+ {references} {references === 1 ? 'pezzo di riferimento' : 'pezzi di riferimento'} da non stampare (es. spezzoni di filamento usati come spine)</small>{/if}
    </div>
  {/if}
  {#if notes.bed.length}
    <div class="gr-notes gr-bed" role="status">
      <b>{bedNotesTitle}</b>
      <ul>{#each notes.bed as w, i (i)}<li class:warn={w.startsWith('⚠')}>{w}</li>{/each}</ul>
    </div>
  {/if}
  {#if notes.other.length}
    <div class="gr-notes" role="status">
      <b>Note dal generatore</b>
      <ul>{#each notes.other as w, i (i)}<li>{w}</li>{/each}</ul>
    </div>
  {/if}
</div>

<style>
  .gr {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .gr-actions {
    display: flex;
    gap: 6px;
  }
  .gr-actions .primary {
    flex: 1;
  }
  .gr-ok {
    margin: 0;
    font-size: 11px;
    color: #bff0dc;
    background: #173229;
    border: 1px solid #3f8f74;
    padding: 5px 8px;
    border-radius: 6px;
  }
  .gr-summary,
  .gr-notes {
    font-size: 10.5px;
    padding: 6px 9px;
    background: #131f2b;
    border: 1px solid #2a3e52;
    border-radius: 6px;
  }
  .gr-bed {
    border-color: #4fa991;
    color: #cfe9df;
  }
  .gr-bed li.warn {
    color: #f4d38d;
  }
  .gr-summary ul,
  .gr-notes ul {
    margin: 4px 0 0;
    padding-left: 16px;
  }
</style>
