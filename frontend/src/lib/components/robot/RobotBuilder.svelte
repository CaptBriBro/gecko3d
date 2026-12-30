<script lang="ts">
  import { onDestroy, untrack } from 'svelte';
  import type { MechanicalCommand } from '$lib/models/mechanical';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import { isRobotCommand, type RealPart, type RobotCommand, type RobotModel } from '$lib/models/robot';
  import { RobotDesign } from '$lib/editor/robotDesign.svelte';
  import { firstPreset, partOf, readField, ROBOT_FIELDS, writeField, type RobotField } from '$lib/editor/robotPlan';
  import CastleSlider from '../castle/CastleSlider.svelte';
  import ProgressLoader from '../ProgressLoader.svelte';
  import Viewport from '../Viewport.svelte';
  import RobotPartPicker from './RobotPartPicker.svelte';
  import RobotReport from './RobotReport.svelte';

  let { project, sceneMeshes = [], startWith, initialRecipe = null, editingGroupId = null, onAddToScene, onProgram }: {
    project: Project; sceneMeshes?: Mesh[]; startWith: RobotModel; initialRecipe?: MechanicalCommand | null; editingGroupId?: string | null;
    onAddToScene: (parts: CadObject[], replaceGroupId?: string | null) => void; onProgram?: () => void;
  } = $props();

  const design = new RobotDesign(() => project, untrack(() => (editingGroupId ? '' : `robot-${startWith}`)));
  onDestroy(() => design.dispose());
  void start();
  function start() {
    return design.load((catalog) => {
      const recipe = untrack(() => initialRecipe);
      return untrack(() => editingGroupId) && isRobotCommand(recipe) ? ($state.snapshot(recipe) as RobotCommand) : firstPreset(catalog, untrack(() => startWith));
    });
  }

  let c = $derived(design.command);
  let camera = $state<{ view: 'iso'; nonce: number } | null>(null);
  let fitted = '';
  $effect(() => {
    // frame again only when the kind of robot or its proportions change, not at every pose
    if (!design.meshes.length || !c || design.stale) return;
    const key = `${c.model}|${c.layout}|${c.walker.legs}|${JSON.stringify(c.parts)}`;
    if (key !== fitted) {
      fitted = key;
      camera = { view: 'iso', nonce: (untrack(() => camera)?.nonce ?? 0) + 1 };
    }
  });
  let fields = $derived(c ? ROBOT_FIELDS[c.model] : null);
  let poseFields = $derived(fields && c ? (c.model === 'walker' && c.walker.joints === 2 ? fields.pose.slice(0, 2) : fields.pose) : []);
  let boards = $derived<RealPart[]>(c && design.catalog ? (c.boards ?? design.catalog.boards[c.model].map((model) => ({ model, measures: {} }))) : []);
  let warnings = $derived((design.plan?.notes ?? []).filter((n) => n.startsWith('⚠')));

  function show(d: RobotField, v: number) {
    return v === 0 && d.zero ? d.zero : `${v}${d.unit === '°' ? '°' : d.unit ? ' ' + d.unit : ''}`;
  }
  let adding = $state(false);
  async function add() {
    adding = true;
    try {
      const parts = await design.parts(editingGroupId ? [] : sceneMeshes);
      if (!parts?.length) return;
      onAddToScene($state.snapshot(parts) as CadObject[], editingGroupId);
      if (!editingGroupId) design.finish();
    } finally {
      adding = false;
    }
  }
</script>

{#snippet slider(d: RobotField)}
  {#if c}<CastleSlider label={d.label} min={d.min} max={d.max} step={d.step ?? 1} hint={d.hint ?? ''} value={readField(c, d)} display={show(d, readField(c, d))} onChange={(v) => c && design.patch(writeField(c, d, v))} />{/if}
{/snippet}

{#if design.loadError}
  <div class="mech-inline-error" role="alert">Catalogo dei robot non disponibile: {design.loadError} <button type="button" class="mini" onclick={() => void start()}>Riprova</button></div>
{:else if !design.catalog || !c || !fields}
  <div class="mech-empty">Caricamento del catalogo…</div>
{:else}
  <div class="rb">
    <section class="view" aria-label="Anteprima del robot">
      {#if design.plan}<small>{design.plan.size.width} × {design.plan.size.depth} × {design.plan.size.height} mm · {design.plan.weight} g · {design.plan.part_count} pezzi</small>{/if}
      <div class="body">
        {#if design.meshes.length}<Viewport meshes={design.meshes} showGrid={false} cameraPreset={camera} onSelect={() => {}} />{/if}
        {#if design.busy}<div class="busy"><ProgressLoader busy progressId={design.job?.id ?? null} text="Aggiorno il 3D…" compact onCancel={() => design.cancel()} /></div>{/if}
      </div>
      {#if design.problem || design.error}<p class="err" role="alert">{design.problem || design.error}</p>{/if}
      {#each design.problem ? [] : warnings as n (n)}<p class="warn">{n}</p>{/each}
    </section>

    <div class="row">
      <div class="mech-seg" role="group" aria-label="Disposizione">
        <button type="button" class:active={c.layout === 'assembly'} onclick={() => design.patch({ layout: 'assembly' })}>Montato</button>
        <button type="button" class:active={c.layout === 'print'} title="Solo i pezzi da stampare, sdraiati e separati" onclick={() => design.patch({ layout: 'print' })}>Da stampare</button>
        <button type="button" class:active={c.layout === 'coupon'} title="Pezzetti piccoli per provare gli incastri prima della stampa lunga" onclick={() => design.patch({ layout: 'coupon' })}>Provino</button>
      </div>
      <button type="button" class="primary" disabled={adding || !!design.problem} onclick={() => void add()}>{adding ? 'Calcolo…' : editingGroupId ? 'Aggiorna nella scena' : 'Aggiungi alla scena'}</button>
    </div>

    {#if editingGroupId && onProgram}<button type="button" onclick={onProgram}>Programma i movimenti</button>
    {:else}<p class="muted">Dopo averlo aggiunto alla scena, apri «Programma i movimenti» dallo stesso menu.</p>{/if}

    {#if !editingGroupId}
      <div class="presets">
        {#each design.catalog.presets.filter((p) => p.settings.model === c.model) as p (p.id)}
          <button type="button" onclick={() => design.set(p.settings)}><strong>{p.label}</strong><small>{p.hint}</small></button>
        {/each}
      </div>
    {/if}

    <details open>
      <summary>Forma</summary>
      {#if c.model === 'walker'}
        <div class="row">
          <label>Zampe<select value={c.walker.legs} onchange={(e) => c && design.patch({ walker: { ...c.walker, legs: Number(e.currentTarget.value) as 4 | 6 | 8 } })}><option value={4}>4</option><option value={6}>6</option><option value={8}>8</option></select></label>
          <label>Servi per zampa<select value={c.walker.joints} onchange={(e) => c && design.patch({ walker: { ...c.walker, joints: Number(e.currentTarget.value) as 2 | 3 } })}><option value={2}>2, più semplice</option><option value={3}>3, cammina meglio</option></select></label>
        </div>
      {:else if c.model === 'drone'}
        <div class="row">
          <label>Motori<select value={c.drone.motors} onchange={(e) => c && design.patch({ drone: { ...c.drone, motors: Number(e.currentTarget.value) as 4 | 6 } })}><option value={4}>4</option><option value={6}>6</option></select></label>
          <label>Bracci<select value={c.drone.split_arms} onchange={(e) => c && design.patch({ drone: { ...c.drone, split_arms: e.currentTarget.value as 'auto' | 'yes' | 'no' } })}><option value="auto">Staccati se serve</option><option value="yes">Sempre staccati</option><option value="no">Telaio unico</option></select></label>
        </div>
      {/if}
      {#each fields.shape as d (d.key)}{@render slider(d)}{/each}
    </details>

    {#if poseFields.length}
      <details open><summary>Posa</summary>{#each poseFields as d (d.label)}{@render slider(d)}{/each}</details>
    {/if}

    <details open>
      <summary>Pezzi veri</summary>
      <div class="col">
        {#each design.catalog.slots[c.model] as s (c.model + s.id)}
          <RobotPartPicker catalog={design.catalog} label={s.label} kinds={s.kinds} part={partOf(design.catalog, c, s.id)} onChange={(p) => c && design.patch({ parts: { ...c.parts, [s.id]: p } })} />
        {/each}
        {#if c.model === 'walker'}
          {#each boards as b, i (i)}
            <RobotPartPicker catalog={design.catalog} label="Scheda {i + 1}" kinds={['board']} part={b} onChange={(p) => design.patch({ boards: boards.map((x, k) => (k === i ? p : x)) })} onRemove={() => design.patch({ boards: boards.filter((_, k) => k !== i) })} />
          {/each}
          {#if boards.length < 3}<button type="button" class="mini" onclick={() => design.patch({ boards: [...boards, { model: 'esp32_c3', measures: {} }] })}>+ Aggiungi una scheda</button>{/if}
        {/if}
      </div>
    </details>

    {#if design.plan?.checks.length}
      <details open><summary>Controlli</summary>
        <ul class="checks">{#each design.plan.checks as k (k.label)}<li class:bad={!k.ok}>{k.ok ? '✓' : '⚠'} {k.label}: <b>{k.value} {k.unit}</b> <small>(limite {k.limit})</small></li>{/each}</ul>
        <p class="muted">Stime sul peso dei pezzi: aiutano a scegliere il servo, non sostituiscono la prova.</p>
      </details>
    {/if}
    {#if design.plan}<details><summary>Come si monta</summary><ol class="steps">{#each design.plan.steps as s (s)}<li>{s}</li>{/each}</ol></details>{/if}
    <details><summary>Stampa e tolleranze</summary>
      <p class="muted">Stampa prima il provino: se il servo entra a fatica aumenta il gioco, se balla diminuiscilo.</p>
      <CastleSlider label="Gioco attorno ai pezzi" min={0} max={1} step={0.05} value={c.clearance} display="{c.clearance} mm" onChange={(clearance) => design.patch({ clearance })} />
      <CastleSlider label="Fori delle viti più larghi di" min={0} max={0.6} step={0.05} value={c.hole_extra} display="{c.hole_extra} mm" onChange={(hole_extra) => design.patch({ hole_extra })} />
      <CastleSlider label="Spessore pareti" min={2} max={8} step={0.5} value={c.wall} display="{c.wall} mm" onChange={(wall) => design.patch({ wall })} />
      <CastleSlider label="Lato del piano di stampa" min={80} max={500} step={5} value={c.bed} display="{c.bed} mm" onChange={(bed) => design.patch({ bed })} />
      <label class="check"><input type="checkbox" checked={c.split !== false} onchange={(e) => design.patch({ split: e.currentTarget.checked })} /> Dividi i pezzi più grandi del piano e uniscili con spine o chiavi</label>
      <label class="check"><input type="checkbox" checked={c.show_bought} onchange={(e) => design.patch({ show_bought: e.currentTarget.checked })} /> Mostra anche i pezzi da comprare</label>
    </details>
    {#if design.plan}<details><summary>Distinta e note</summary><RobotReport plan={design.plan} /></details>{/if}
  </div>
{/if}

<style>
  .rb, .col { display: flex; flex-direction: column; gap: 8px; }
  .view { position: sticky; top: -12px; z-index: 5; padding: 6px; border: 1px solid #3a4658; border-radius: 8px; background: #141a22; box-shadow: 0 6px 14px #0007; }
  .body { position: relative; height: 300px; overflow: hidden; }
  .body :global(.viewport) { min-height: 0; }
  .busy { position: absolute; left: 6px; right: 6px; bottom: 6px; }
  .row { display: flex; gap: 6px; }
  .row label { flex: 1; }
  .primary { flex: 1; }
  .presets { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 6px; }
  .presets button { display: flex; flex-direction: column; align-items: flex-start; text-align: left; gap: 2px; }
  summary { cursor: pointer; font-size: 12px; font-weight: 600; margin-bottom: 4px; }
  .checks { margin: 0; padding: 0; list-style: none; font-size: 11.5px; }
  .steps { margin: 0; padding-left: 18px; font-size: 11.5px; }
  .steps li { margin-bottom: 4px; }
  .bad, .warn, .err { color: #f4d38d; }
  .warn, .err { margin: 3px 0 0; font-size: 10.5px; }
  .check { display: flex; flex-direction: row; align-items: center; gap: 6px; font-size: 11.5px; }
</style>
