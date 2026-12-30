<script lang="ts">
  import { onDestroy, untrack } from 'svelte';
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import { isSceneryCommand, type SceneryCommand, type SceneryElement } from '$lib/models/scenery';
  import { SceneryDesign } from '$lib/editor/sceneryDesign.svelte';
  import { firstDesign, pickPiece, sceneryPalette, sceneryPanel, SEEDS, toggleKind } from '$lib/editor/sceneryFields';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import { mousePlacing } from '$lib/editor/mousePlacing.svelte';
  import { meshBoxes, unionBox } from '$lib/editor/surfaceSnap';
  import ProgressLoader from '../ProgressLoader.svelte';
  import Viewport from '../Viewport.svelte';
  import PiecePicker from './PiecePicker.svelte';
  import SceneryField from './SceneryField.svelte';
  import SceneryMap from './SceneryMap.svelte';
  import SceneryPads from './SceneryPads.svelte';

  // Hills, caves, trees and village pieces: preview, ready models, options and assembly steps.
  let { project, sceneMeshes = [], startWith, initialRecipe = null, editingGroupId = null, onAddToScene, onPlace }: {
    project: Project; sceneMeshes?: Mesh[]; startWith: SceneryElement; initialRecipe?: MechanicalCommand | null; editingGroupId?: string | null;
    onAddToScene: (parts: CadObject[], replaceGroupId?: string | null) => void; onPlace?: () => void;
  } = $props();

  const design = new SceneryDesign(() => project, untrack(() => (editingGroupId ? '' : `scenery-${startWith}`)));
  onDestroy(() => design.dispose());
  void start();
  function start() {
    return design.load((catalog) => {
      const recipe = untrack(() => initialRecipe);
      return untrack(() => editingGroupId) && isSceneryCommand(recipe) ? ($state.snapshot(recipe) as SceneryCommand) : firstDesign(catalog, untrack(() => startWith));
    });
  }

  let c = $derived(design.command);
  // rebuilt only when the element changes: open sections stay open while editing
  let element = $derived(c?.element);
  let piece = $derived(c?.element === 'prop' ? c.prop.piece : '');
  let sections = $derived(design.catalog && element ? sceneryPanel(design.catalog, element, piece) : []);
  let themed = $derived(design.catalog && element === 'prop' ? sceneryPalette(design.catalog).filter((g) => design.catalog?.props.themes.some((t) => t.id === g.id)) : []);
  // some pieces know their size only when the 3D is ready
  let size = $derived.by(() => {
    if (design.plan?.size) return design.plan.size;
    const b = unionBox([...meshBoxes(design.meshes).values()]);
    return b && { width: Math.round(b.max[0] - b.min[0]), depth: Math.round(b.max[1] - b.min[1]), height: Math.round(b.max[2] - b.min[2]) };
  });
  let seedless = $derived(!!piece && design.catalog?.props.pieces.find((p) => p.id === piece)?.seeded === false);
  let presets = $derived(design.catalog && c ? design.catalog.presets.filter((p) => p.command.element === c.element) : []);
  let warnings = $derived((design.plan?.notes ?? []).filter((n) => n.startsWith('⚠')));
  let info = $derived((design.plan?.notes ?? []).filter((n) => !n.startsWith('⚠')));
  let view = $state<'3d' | 'top'>('3d');
  let camera = $state<{ view: 'iso'; nonce: number } | null>(null);
  let fitted = '';
  $effect(() => {
    // frame again only when the overall size changes, not at every edit
    if (!design.meshes.length || !c || design.stale || !size) return;
    const s = size;
    const key = `${c.element}|${piece}|${c.layout}|${Math.round(s.width / 20)}|${Math.round(s.depth / 20)}|${Math.round(s.height / 20)}`;
    if (key !== fitted) {
      fitted = key;
      camera = { view: 'iso', nonce: (untrack(() => camera)?.nonce ?? 0) + 1 };
    }
  });

  let working = $state('');
  let failed = $state('');
  async function add() {
    working = 'add';
    try {
      const parts = await design.parts(editingGroupId ? [] : sceneMeshes);
      if (!parts?.length) return;
      onAddToScene($state.snapshot(parts) as CadObject[], editingGroupId);
      if (!editingGroupId) design.finish();
    } finally {
      working = '';
    }
  }
  async function addSample() {
    working = 'sample';
    failed = '';
    try {
      const parts = await design.sample(sceneMeshes);
      if (parts.length) onAddToScene(parts, null);
    } catch (e) {
      failed = formatMechanicalError(e);
    } finally {
      working = '';
    }
  }
</script>

{#if design.loadError}
  <div class="mech-inline-error" role="alert">Catalogo del paesaggio non disponibile: {design.loadError} <button type="button" class="mini" onclick={() => void start()}>Riprova</button></div>
{:else if !design.catalog || !c}
  <div class="mech-empty">Caricamento del catalogo…</div>
{:else}
  {@const catalog = design.catalog}
  <div class="sb">
    <section class="view" aria-label="Anteprima">
      <header>
        {#if design.plan?.map}
          <div class="mech-seg" role="group" aria-label="Vista">
            <button type="button" class:active={view === '3d'} onclick={() => (view = '3d')}>3D</button>
            <button type="button" class:active={view === 'top'} onclick={() => (view = 'top')}>Dall’alto</button>
          </div>
        {/if}
        {#if size}<small>{size.width} × {size.depth} × {size.height} mm</small>{/if}
        <button type="button" class="mini" title="Annulla l’ultima modifica" aria-label="Annulla l’ultima modifica" disabled={!design.canUndo} onclick={() => design.undo()}>↶</button>
      </header>
      <div class="body">
        {#if design.plan?.map && (view === 'top' || !design.meshes.length)}<SceneryMap map={design.plan.map} />
        {:else if design.meshes.length}<Viewport meshes={design.meshes} showGrid={false} cameraPreset={camera} onSelect={() => {}} />{/if}
        {#if design.busy}<div class="busy"><ProgressLoader busy progressId={design.job?.id ?? null} text="Aggiorno il 3D…" compact onCancel={() => design.cancel()} /></div>{/if}
      </div>
      {#if design.problem || design.error}<p class="err" role="alert">{design.problem || design.error}</p>{/if}
      {#each design.problem ? [] : warnings as n (n)}<p class="warn">{n}</p>{/each}
    </section>

    <div class="row">
      <div class="mech-seg" role="group" aria-label="Disposizione">
        <button type="button" class:active={c.layout === 'assembly'} onclick={() => design.write('layout', 'assembly')}>Montato</button>
        <button type="button" class:active={c.layout === 'print'} title="Ogni pezzo appoggiato al piatto come va stampato" onclick={() => design.write('layout', 'print')}>Da stampare</button>
      </div>
      <button type="button" class="primary" disabled={!!working || !!design.problem} onclick={() => void add()}>{working === 'add' ? 'Calcolo…' : editingGroupId ? 'Aggiorna nella scena' : 'Aggiungi alla scena'}</button>
    </div>
    {#if design.divided.length && !design.problem}
      <details class="cut"><summary>{design.divided.length === 1 ? 'Un pezzo è diviso' : `${design.divided.length} pezzi sono divisi`} per la stampante, con i connettori</summary><ul>{#each design.divided as n, i (i)}<li>{n}</li>{/each}</ul></details>
    {/if}
    {#if !editingGroupId}
      <button type="button" class="mouse" disabled={!!design.problem} onclick={() => c && void mousePlacing.take(design.catalog?.props.pieces.find((p) => p.id === piece)?.label ?? sections[0]?.title ?? 'Pezzo', $state.snapshot(c) as SceneryCommand)}>🖱 Posa con il mouse nella scena</button>
    {/if}
    {#if SEEDS[c.element] && !seedless}
      <button type="button" onclick={() => c && design.write(SEEDS[c.element] as string, 1 + Math.floor(Math.random() * 99998))}>🎲 Un’altra forma</button>
    {/if}

    {#if !editingGroupId && presets.length > 1}
      <div class="presets">{#each presets as p (p.id)}<button type="button" onclick={() => design.set(p.command)}><strong>{p.label}</strong><small>{p.hint}</small></button>{/each}</div>
    {/if}

    {#if themed.length && !editingGroupId}
      <details open><summary>Scegli il pezzo</summary><PiecePicker groups={themed} chosen={piece} onPick={(i) => c && design.set(pickPiece(catalog, $state.snapshot(c) as SceneryCommand, i.id))} /></details>
    {/if}
    {#each sections.filter((s) => c && (!s.when || s.when(c))) as s (c.element + piece + s.title)}
      <details open={s.open}>
        <summary>{s.title}</summary>
        {#each s.fields.filter((f) => c && (!f.when || f.when(c))) as f (f.path)}<SceneryField field={f} command={c} onWrite={(p, v) => design.write(p, v)} />{/each}
        {#if s.pads}<SceneryPads command={c} onChange={(pads) => design.write('hill.pads', $state.snapshot(pads))} />{/if}
        {#if s.kinds && c.grove.count}
          <div class="kinds" role="group" aria-label="Tipi di albero">
            {#each catalog.trees as t (t.id)}<button type="button" class="mini" class:active={c.grove.kinds.includes(t.id)} aria-pressed={c.grove.kinds.includes(t.id)} title={t.hint} onclick={() => c && design.write('grove.kinds', toggleKind($state.snapshot(c.grove.kinds), t.id))}>{t.label}</button>{/each}
          </div>
        {/if}
        {#if s.title === 'Incastri e stampa'}
          <p class="muted">Non sai che gioco usare? Stampa prima il provino: cinque fori con giochi diversi, una spina e una chiave.</p>
          {#if c.element !== 'sample'}<button type="button" class="mini" disabled={!!working} onclick={() => void addSample()}>{working === 'sample' ? 'Calcolo…' : 'Aggiungi il provino alla scena'}</button>{/if}
          {#if failed}<p class="err" role="alert">{failed}</p>{/if}
        {/if}
      </details>
    {/each}

    {#if design.plan}
      <details open><summary>Come si monta</summary><ol>{#each design.plan.steps as s (s)}<li>{s}</li>{/each}</ol></details>
      <details><summary>Note di stampa</summary><ul>{#each info as n (n)}<li>{n}</li>{/each}</ul></details>
    {/if}
    {#if onPlace}<button type="button" class="mini" onclick={onPlace}>Appoggia altri pezzi su colline e piazze…</button>{/if}
  </div>
{/if}

<style>
  .sb { display: flex; flex-direction: column; gap: 8px; --c-gold: #a9cf6d; --c-border: #44543a; --c-text-dim: #cfd9c2; --c-muted: #9dab8e; --c-stone: #e6eedb; }
  .view { position: sticky; top: -12px; z-index: 5; padding: 6px; border: 1px solid var(--c-border); border-radius: 8px; background: #171c13; box-shadow: 0 6px 14px #0007; }
  header { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
  header .mini { margin-left: auto; }
  .body { position: relative; height: 300px; overflow: hidden; }
  .body :global(.viewport) { min-height: 0; }
  .busy { position: absolute; left: 6px; right: 6px; bottom: 6px; }
  .row { display: flex; gap: 6px; }
  .primary { flex: 1; }
  .presets { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 6px; }
  .presets button { display: flex; flex-direction: column; align-items: flex-start; text-align: left; gap: 2px; }
  .kinds { display: flex; flex-wrap: wrap; gap: 4px; }
  .kinds .active { border-color: var(--c-gold); background: #2b3820; }
  summary { cursor: pointer; font-size: 12px; font-weight: 600; margin-bottom: 4px; }
  ol, ul { margin: 0; padding-left: 18px; font-size: 11.5px; }
  li { margin-bottom: 4px; }
  .cut { margin-top: 4px; }
  .cut summary { color: var(--c-gold); }
  .cut ul { max-height: 130px; overflow: auto; }
  .warn, .err { margin: 3px 0 0; font-size: 10.5px; color: #f4d38d; }
</style>
