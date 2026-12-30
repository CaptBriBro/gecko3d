<script lang="ts">
  import type { TerrariumDesign } from '$lib/editor/terrariumDesign.svelte';
  import CastleSlider from '../castle/CastleSlider.svelte';
  import ProgressLoader from '../ProgressLoader.svelte';
  import Viewport from '../Viewport.svelte';
  import TerrariumElevation from './TerrariumElevation.svelte';

  // Always-visible preview: front view at once, exact 3D right after.
  let { design, height = 300, sticky = true }: { design: TerrariumDesign; height?: number; sticky?: boolean } = $props();

  let view = $state<'3d' | 'front'>('3d');
  let camera = $state<{ view: 'iso'; nonce: number } | null>(null);
  let shape = $derived(design.plan ? `${design.plan.size.width}|${design.plan.size.height}|${design.plan.size.depth}|${design.command?.layout}` : '');
  let fitted = '';
  $effect(() => {
    // frame the model again only when its overall size changes, not at every edit
    if (design.meshes.length && !design.stale && shape !== fitted) {
      fitted = shape;
      camera = { view: 'iso', nonce: (camera?.nonce ?? 0) + 1 };
    }
  });
  let hasOpenable = $derived(
    !!design.command?.modules.some((m) => m.kind === 'drawers' || (['habitat', 'electronics'].includes(m.kind) && Object.values(m.sides).some((s) => ['door', 'double_door', 'sliding'].includes(s.fill))))
  );

  function pick(id: string) {
    const part = design.objects.find((o) => o.id === id.split('::')[0]);
    if (part?.terrarium_module) design.selectedId = part.terrarium_module;
  }
</script>

<section class="tp" class:sticky aria-label="Anteprima del terrario">
  <header>
    <div class="mech-seg" role="group" aria-label="Vista">
      <button type="button" class:active={view === '3d'} onclick={() => (view = '3d')}>3D</button>
      <button type="button" class:active={view === 'front'} onclick={() => (view = 'front')}>Fronte</button>
    </div>
    {#if design.plan}
      <span class="tp-size">{design.plan.size.width} × {design.plan.size.depth} × {design.plan.size.height} mm · {design.plan.weight.toLocaleString('it-IT')} kg · {design.plan.part_count} / {design.catalog?.limits.parts} pezzi</span>
    {/if}
    <button type="button" class="mini" title="Annulla l’ultima modifica" aria-label="Annulla l’ultima modifica" disabled={!design.canUndo} onclick={() => design.undo()}>↶</button>
    <button type="button" class="mini" title="Ricomincia dal modello iniziale" aria-label="Ricomincia" onclick={() => design.restart()}>⟲</button>
    <label title="Ricalcola il 3D a ogni modifica"><input type="checkbox" checked={design.live} onchange={(e) => design.setLive(e.currentTarget.checked)} /> Live</label>
  </header>

  <div class="tp-body" style="height:{height}px">
    {#if view === '3d' && design.meshes.length}
      <Viewport meshes={design.meshes} showGrid={false} cameraPreset={camera} onSelect={pick} />
    {:else if design.plan}
      <TerrariumElevation plan={design.plan} {height} selectedId={design.selected?.id} onSelect={(id) => (design.selectedId = id)} />
    {:else if !design.problem}
      <div class="tp-empty">Preparo l’anteprima…</div>
    {/if}
    {#if design.busy}
      <div class="tp-busy"><ProgressLoader busy progressId={design.job?.id ?? null} text="Aggiorno il 3D…" compact onCancel={() => design.cancel()} /></div>
    {/if}
  </div>

  {#if hasOpenable && design.command}
    <CastleSlider label="Apri cassetti e finestre" min={0} max={100} value={Math.round(design.command.opening * 100)} display="{Math.round(design.command.opening * 100)}%" onChange={(v) => design.patch({ opening: v / 100 })} />
  {/if}
  {#if design.problem || design.error}
    <p class="tp-err" role="alert">{design.problem || design.error}</p>
  {/if}
  {#each design.problem ? [] : (design.plan?.notes ?? []).filter((n) => n.startsWith('⚠')).slice(0, 3) as n (n)}<p class="tp-warn">{n}</p>{/each}
  {#if design.stale && !design.busy && !design.problem}
    <button type="button" class="mini" onclick={() => void design.build()}>Aggiorna 3D</button>
  {/if}
</section>

<style>
  .tp {
    display: flex;
    flex-direction: column;
    gap: 4px;
    padding: 6px;
    border: 1px solid #35503b;
    border-radius: 8px;
    background: #141c17;
    z-index: 5;
  }
  .sticky {
    position: sticky;
    top: -12px;
    box-shadow: 0 6px 14px #0007;
  }
  header {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 11px;
  }
  header label {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 4px;
    margin-left: auto;
    font-size: 10.5px;
  }
  .tp-size {
    font-size: 10.5px;
    color: var(--muted);
    font-variant-numeric: tabular-nums;
  }
  .tp-body {
    position: relative;
    overflow: hidden;
  }
  /* the shared viewport is taller by default: here it fits the preview box */
  .tp-body :global(.viewport) {
    min-height: 0;
  }
  .tp-empty {
    display: grid;
    place-items: center;
    height: 100%;
    color: var(--muted);
    font-size: 11px;
  }
  .tp-busy {
    position: absolute;
    left: 6px;
    right: 6px;
    bottom: 6px;
  }
  .tp-warn {
    margin: 0;
    font-size: 10.5px;
    color: #f4d38d;
  }
  .tp-err {
    margin: 0;
    padding: 5px 8px;
    font-size: 11px;
    color: #f4d38d;
    background: #2f2516;
    border: 1px solid #d6a04488;
    border-radius: 6px;
  }
</style>
