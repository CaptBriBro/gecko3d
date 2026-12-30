<script lang="ts">
  import { effectiveFits } from '$lib/models/fits';
  import { onDestroy } from 'svelte';
  import { api } from '$lib/services/api';
  import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
  import ProgressLoader from '../ProgressLoader.svelte';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import { BRICK_LIMITS, type CastleBrickCommand } from '$lib/models/castle';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import PreviewInspector from '../PreviewInspector.svelte';
  import CastleIcon from './CastleIcon.svelte';

  // N random variants of the designed brick side by side on the print bed
  // (one mechanical call with variants=N, layout 'print'), plus a global "new seed" dice.
  let {
    project,
    brick,
    blocked = '',
    height = 200,
    onCount,
    onNewSeed,
    onAddToScene
  }: {
    project: Project;
    brick: CastleBrickCommand;
    blocked?: string;
    height?: number;
    onCount: (n: number) => void;
    onNewSeed: () => void;
    onAddToScene?: (parts: CadObject[]) => void;
  } = $props();

  const COUNTS = [1, 4, 6, 9, 12];

  let busy = $state(false);
  let error = $state('');
  let meshes = $state.raw<Mesh[]>([]);
  let objects = $state<CadObject[]>([]);
  let labels = $state<Record<string, string>>({});
  let builtKey = $state('');
  let ticket = 0;
  let job = $state<ProgressJob | null>(null);
  onDestroy(() => {
    if (job && busy) {
      job.abort();
      void api.cancelProgress(job.id).catch(() => {});
    }
    ticket++;
  });

  function cancel() {
    job?.abort();
    job = null;
    ticket++;
    busy = false;
    error = 'Calcolo annullato.';
  }

  let key = $derived(JSON.stringify(brick));
  let stale = $derived(!!builtKey && builtKey !== key);

  async function generate() {
    if (blocked) return;
    const t = ++ticket;
    const j = startJob('bricks');
    job = j;
    busy = true;
    error = '';
    const command = { ...structuredClone($state.snapshot(brick)), layout: 'print' } as CastleBrickCommand;
    delete command.replace_group;
    command.fits = effectiveFits(command.fits, project.fits);
    const k = key;
    try {
      const r = await api.mechanical({ ...project, cad_objects: [] }, command, j.call([0, 0.85]));
      if (t !== ticket) return;
      const keep = new Set(r.printable_ids);
      const objs = r.objects.filter((o) => keep.has(o.id));
      const m = await api.mesh(objs, false, j.call([0.85, 1]));
      if (t !== ticket) return;
      if (m.errors.length) throw Error(m.errors.join('; '));
      objects = objs;
      meshes = m.meshes.filter((x) => keep.has(x.id));
      labels = Object.fromEntries(objs.map((o, i) => [o.id, `Variante ${i + 1}`]));
      builtKey = k;
    } catch (e) {
      if (t === ticket) error = isCancelError(e) ? 'Calcolo annullato.' : formatMechanicalError(e);
    } finally {
      if (t === ticket) busy = false;
    }
  }
</script>

<div class="cvs">
  <div class="cvs-bar">
    <span class="cvs-label">Quante varianti</span>
    <div class="cvs-counts" role="radiogroup" aria-label="Numero di varianti">
      {#each COUNTS as n (n)}
        <button type="button" role="radio" aria-checked={brick.variants === n} class:active={brick.variants === n} onclick={() => onCount(n)}>{n}</button>
      {/each}
      <input
        type="number"
        min={BRICK_LIMITS.variants.min}
        max={BRICK_LIMITS.variants.max}
        value={brick.variants}
        aria-label="Numero di varianti (1–24)"
        onchange={(e) => {
          const n = Math.round(e.currentTarget.valueAsNumber);
          if (Number.isFinite(n)) onCount(Math.min(BRICK_LIMITS.variants.max, Math.max(BRICK_LIMITS.variants.min, n)));
        }}
      />
    </div>
  </div>
  <div class="cvs-actions">
    <button type="button" class="cvs-dice" onclick={onNewSeed} title="Nuovo seme: tutte le varianti cambiano">
      <CastleIcon name="dice" size={15} /> Nuovo seme · {brick.masonry.seed}
    </button>
    <button type="button" class="primary" disabled={busy || !!blocked} onclick={generate}>
      {busy ? 'Genero…' : meshes.length ? 'Rigenera varianti' : `Genera ${brick.variants} varianti`}
    </button>
  </div>
  {#if blocked}<small class="cvs-note">{blocked}</small>{/if}
  {#if error}<div class="mech-inline-error" role="alert">{error}</div>{/if}

  {#if meshes.length}
    {#if stale && !busy}
      <div class="mech-stale-banner"><span>Il mattone è cambiato: rigenera per vedere le nuove varianti.</span></div>
    {/if}
    <PreviewInspector {meshes} partLabels={labels} title="Varianti del mattone" {height} showExplodeSlider={false} />
    <div class="cvs-chips">
      {#each objects as o, i (o.id)}
        <span class="cvs-chip" title={o.name}>{i + 1}</span>
      {/each}
      {#if onAddToScene && !stale}
        <button type="button" class="mini" onclick={() => onAddToScene?.($state.snapshot(objects) as CadObject[])}>Aggiungi queste {objects.length} alla scena</button>
      {/if}
    </div>
  {:else if busy}
    <div class="mech-empty"><ProgressLoader {busy} progressId={job?.id ?? null} text={`Sto scolpendo ${brick.variants} pietre diverse…`} onCancel={cancel} /></div>
  {:else}
    <p class="cvs-note">Ogni variante usa la stessa sagoma e gli stessi effetti, ma con scheggiature, crepe e misure leggermente diverse: così un muro non sembra fatto con lo stampino.</p>
  {/if}
</div>

<style>
  .cvs {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .cvs-bar {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
  }
  .cvs-label {
    font-size: 11px;
    color: var(--c-text-dim, #c9b79a);
  }
  .cvs-counts {
    display: flex;
    gap: 3px;
    align-items: center;
  }
  .cvs-counts button {
    padding: 3px 8px;
    font-size: 10.5px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
  }
  .cvs-counts button.active {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 22%, #2a2119);
    color: #fff3dc;
  }
  .cvs-counts input {
    width: 52px;
    padding: 3px 5px;
  }
  .cvs-actions {
    display: flex;
    gap: 6px;
  }
  .cvs-actions .primary {
    flex: 1;
  }
  .cvs-dice {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    background: linear-gradient(180deg, #8a3a2a, #6a2a1f);
    border-color: #c46a4a;
    color: #fff1dc;
    font-size: 11px;
  }
  .cvs-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
    align-items: center;
  }
  .cvs-chip {
    display: inline-grid;
    place-items: center;
    min-width: 20px;
    height: 20px;
    border-radius: 5px;
    font-size: 10px;
    background: #3a2c1d;
    color: var(--c-gold, #e6b04f);
    border: 1px solid #6b4f2c;
  }
  .cvs-note {
    margin: 0;
    font-size: 10px;
    color: var(--c-muted, #a8957a);
    line-height: 1.4;
  }
</style>
