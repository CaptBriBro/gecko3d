<script lang="ts">
  import { onDestroy, untrack } from 'svelte';
  import { api } from '$lib/services/api';
  import type { CastleBrickCommand } from '$lib/models/castle';
  import type { Mesh, Project } from '$lib/models/project';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import { formatMm } from '$lib/editor/castlePlan';
  import { isCancelError, startJob, type ProgressJob } from '$lib/workflow/progressLoader';
  import { brickPreviewCommand, brickPreviewKey, brickSketch, clampVariant, createDebouncer, createLatest, pickVariantObjects } from '$lib/workflow/brickPreview';
  import Viewport from '../Viewport.svelte';
  import ProgressLoader from '../ProgressLoader.svelte';

  // Pinned live 3D preview of ONE stone for the brick editors: recomputed
  // (debounced, previous job cancelled) on every change, last valid model kept
  // while the new one is computed, instant 2D plan/side sketch meanwhile.
  let {
    project,
    brick,
    blocked = '',
    height = 230,
    sticky = true,
    collapsible = true
  }: {
    project: Project;
    brick: CastleBrickCommand;
    /** reason the brick cannot be built yet (no request is sent) */
    blocked?: string;
    height?: number;
    sticky?: boolean;
    collapsible?: boolean;
  } = $props();

  type View = 'front' | 'iso' | 'top';

  let collapsed = $state(false);
  let variant = $state(0);
  let meshes = $state.raw<Mesh[]>([]);
  let builtKey = $state('');
  let error = $state('');
  let busy = $state(false);
  let job = $state<ProgressJob | null>(null);
  let camera = $state<{ view: View; nonce: number } | null>(null);
  let view = $state<View>('iso');
  let firstFit = true;

  const debounce = createDebouncer();
  const latest = createLatest<ProgressJob>((old) => {
    old.abort();
    void api.cancelProgress(old.id).catch(() => {});
  });
  onDestroy(() => {
    debounce.cancel();
    latest.cancel();
  });

  let available = $derived(Math.max(1, brick.variants));
  let shownVariant = $derived(clampVariant(variant, available));
  let key = $derived(brickPreviewKey(brick, shownVariant));
  let stale = $derived(!!builtKey && builtKey !== key);
  let sketch = $derived(brickSketch(brick));

  $effect(() => {
    const k = key;
    const off = collapsed || !!blocked;
    untrack(() => {
      if (off || k === builtKey) {
        debounce.cancel();
        return;
      }
      debounce.schedule(() => void compute());
    });
  });

  async function compute() {
    const command = brickPreviewCommand($state.snapshot(brick) as CastleBrickCommand, shownVariant);
    const k = brickPreviewKey(brick, shownVariant);
    const v = shownVariant;
    const j = startJob('brick-live');
    const t = latest.begin(j);
    job = j;
    busy = true;
    error = '';
    try {
      const r = await api.mechanical({ ...project, cad_objects: [] }, command, j.call([0, 0.8]));
      if (!latest.current(t)) return;
      const keep = new Set(r.printable_ids);
      const objs = pickVariantObjects(r.objects.filter((o) => keep.has(o.id)), v);
      const m = await api.mesh(objs, false, j.call([0.8, 1]));
      if (!latest.current(t)) return;
      if (m.errors.length) throw Error(m.errors.join('; '));
      const ids = new Set(objs.map((o) => o.id));
      meshes = m.meshes.filter((x) => ids.has(x.id));
      builtKey = k;
      if (firstFit) {
        firstFit = false;
        setView(view);
      }
    } catch (e) {
      if (latest.current(t) && !isCancelError(e)) error = formatMechanicalError(e);
    } finally {
      if (latest.current(t)) {
        busy = false;
        latest.finish(t);
      }
    }
  }

  function cancel() {
    debounce.cancel();
    latest.cancel();
    busy = false;
  }

  function setView(v: View) {
    view = v;
    camera = { view: v, nonce: (camera?.nonce ?? 0) + 1 };
  }

  function path(pts: [number, number][], w: number, h: number, box: number) {
    const s = Math.min((box - 8) / Math.max(w, 1), (box - 8) / Math.max(h, 1));
    const xs = pts.map((p) => p[0]);
    const ys = pts.map((p) => p[1]);
    const x0 = Math.min(...xs);
    const y0 = Math.min(...ys);
    const ox = (box - w * s) / 2;
    const oy = (box - h * s) / 2;
    return 'M' + pts.map((p) => `${(ox + (p[0] - x0) * s).toFixed(1)},${(box - oy - (p[1] - y0) * s).toFixed(1)}`).join('L') + 'Z';
  }
</script>

<section class="blp" class:sticky class:collapsed aria-label="Anteprima del mattone">
  <header class="blp-head">
    {#if collapsible}
      <button type="button" class="mini" aria-expanded={!collapsed} title={collapsed ? 'Mostra l’anteprima' : 'Riduci a una striscia'} onclick={() => (collapsed = !collapsed)}>{collapsed ? '▸' : '▾'}</button>
    {/if}
    <b>Anteprima</b>
    <span class="blp-dims">{formatMm(sketch.width, 0)} × {formatMm(sketch.depth, 0)} × {formatMm(sketch.height, 0)}</span>
    {#if available > 1}
      <label class="blp-var">Variante
        <select value={shownVariant} onchange={(e) => (variant = Number(e.currentTarget.value))}>
          {#each Array.from({ length: available }, (_, i) => i) as i (i)}<option value={i}>{i + 1}</option>{/each}
        </select>
      </label>
    {/if}
    {#if busy}<span class="blp-dot" title="Aggiornamento in corso"></span>{:else if stale}<span class="blp-stale">da aggiornare</span>{/if}
  </header>

  {#if !collapsed}
    <div class="blp-body" style="height:{height}px">
      {#if meshes.length}
        <Viewport {meshes} showGrid={false} cameraPreset={camera} />
      {:else}
        <div class="blp-empty">{blocked || (error ? '' : 'Calcolo del primo modello 3D…')}</div>
      {/if}
      <svg class="blp-sketch" class:big={!meshes.length} viewBox="0 0 120 64" aria-label="Pianta e fianco del mattone">
        <g>
          <path d={path(sketch.plan, sketch.width, sketch.depth, 56)} transform="translate(4 4)" />
          <text x="32" y="63">pianta</text>
        </g>
        <g>
          <path d={path(sketch.side, sketch.width, sketch.height, 56)} transform="translate(62 4)" />
          <text x="90" y="63">fianco</text>
        </g>
      </svg>
      <!-- points of view: the Viewport's own bar (Iso / Alto / Fronte / Destra / Inquadra) -->
      {#if busy}
        <div class="blp-progress"><ProgressLoader {busy} progressId={job?.id ?? null} text="Aggiorno il mattone…" compact onCancel={cancel} /></div>
      {/if}
    </div>
    {#if error}<p class="blp-error" role="alert">{error}</p>{/if}
  {/if}
</section>

<style>
  .blp {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 6px;
    border-radius: 8px;
    border: 1px solid var(--c-line, #4a3b2a);
    background: var(--c-panel, #1d160f);
    z-index: 5;
  }
  .blp.sticky {
    position: sticky;
    top: 0;
    box-shadow: 0 6px 14px #0007;
  }
  .blp-head {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
  }
  .blp-dims {
    color: var(--muted);
    font-size: 10.5px;
    font-variant-numeric: tabular-nums;
  }
  .blp-var {
    margin-left: auto;
    display: flex;
    flex-direction: row;
    gap: 4px;
    align-items: center;
    font-size: 10.5px;
  }
  .blp-var select {
    padding: 1px 4px;
    font-size: 10.5px;
  }
  .blp-dot {
    margin-left: auto;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: var(--c-gold, #e6b04f);
    animation: blp-pulse 1s ease-in-out infinite;
  }
  .blp-var + .blp-dot,
  .blp-var + .blp-stale {
    margin-left: 0;
  }
  .blp-stale {
    margin-left: auto;
    font-size: 10px;
    color: #f4d38d;
  }
  @keyframes blp-pulse {
    50% {
      opacity: 0.3;
    }
  }
  .blp-body {
    position: relative;
    border-radius: 6px;
    overflow: hidden;
    background: #120d08;
  }
  .blp-empty {
    position: absolute;
    inset: 0;
    display: grid;
    place-items: start center;
    padding-top: 10px;
    font-size: 11px;
    color: var(--muted);
    text-align: center;
  }
  .blp-sketch {
    position: absolute;
    left: 6px;
    bottom: 6px;
    width: 120px;
    height: 64px;
    pointer-events: none;
    opacity: 0.85;
  }
  .blp-sketch.big {
    left: 50%;
    top: 50%;
    bottom: auto;
    width: 240px;
    height: 128px;
    transform: translate(-50%, -45%);
  }
  .blp-sketch path {
    fill: #3b2c1c;
    stroke: var(--c-gold, #e6b04f);
    stroke-width: 1.2;
    stroke-linejoin: round;
  }
  .blp-sketch text {
    font-size: 6px;
    fill: #c9b48f;
    text-anchor: middle;
  }
  .blp-progress {
    position: absolute;
    left: 6px;
    right: 6px;
    top: 34px;
  }
  .blp-error {
    margin: 0;
    font-size: 10.5px;
    color: #ffb4ab;
  }
</style>
