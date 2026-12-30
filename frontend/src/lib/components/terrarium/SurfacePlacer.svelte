<script lang="ts">
  import type { Mesh, Project, Vec3 } from '$lib/models/project';
  import type { Aabb3D } from '$lib/editor/snap3d';
  import { getGroupKey } from '$lib/editor/groupHelpers';
  import { dropOnGround, mainSurface, meshBoxes, moveTarget, sceneSurfaces, snapTargets, snapToSurface, unionBox, type SnapPlace } from '$lib/editor/surfaceSnap';
  import { glbBounds, type GlbPlacementView } from '../glbScene3d';
  import CastleSlider from '../castle/CastleSlider.svelte';

  // Lay your own parts and 3D models on a terrarium, a hill or a square: choose the piece, the surface and where on it.
  let {
    project,
    meshes,
    glbViews = [],
    selectedId = '',
    onUpdate,
    onSelect
  }: { project: Project; meshes: Mesh[]; glbViews?: GlbPlacementView[]; selectedId?: string; onUpdate: (p: Project) => void; onSelect?: (id: string) => void } = $props();

  let boxes = $derived(meshBoxes(meshes));
  let surfaces = $derived(sceneSurfaces(project.cad_objects, boxes));
  // surfaces need the computed solids: say so instead of «there is no terrarium»
  let waiting = $derived(!surfaces.length && project.cad_objects.some((o) => o.visible && o.snap_faces?.length && !boxes.has(o.id)));
  let targets = $derived(snapTargets(project));
  let targetId = $state('');
  let surfaceId = $state('');
  let offset = $state<[number, number]>([0, 0]);
  let gap = $state(0);
  let place = $state<[SnapPlace, SnapPlace]>(['center', 'center']);
  let message = $state('');
  let problem = $state('');

  // the piece selected in the scene is proposed first
  $effect(() => {
    const o = project.cad_objects.find((x) => x.id === selectedId);
    const key = o ? (getGroupKey(o) ?? o.id) : '';
    if (key && targets.some((t) => t.id === key)) targetId = key;
  });
  let target = $derived(targets.find((t) => t.id === targetId) ?? targets[0]);
  // a piece of scenery is not laid on itself
  let usable = $derived(surfaces.filter((s) => !target?.ids.includes(s.objectId)));
  let surface = $derived(usable.find((s) => s.id === surfaceId) ?? mainSurface(usable));
  let ground = $derived(new Set(project.cad_objects.filter((o) => o.visible && o.ground && !target?.ids.includes(o.id)).map((o) => o.id)));
  let wall = $derived(surface?.axis !== 2);
  // rows from the far / upper edge to the near / lower one, as seen in the scene
  const ROWS: SnapPlace[] = ['end', 'center', 'start'];
  const COLS: SnapPlace[] = ['start', 'center', 'end'];
  const NAME: Record<SnapPlace, string> = { start: 'inizio', center: 'centro', end: 'fine', keep: 'dove si trova' };

  async function targetBox(): Promise<Aabb3D | null> {
    if (!target) return null;
    const view = glbViews.find((v) => v.id === target.id);
    return view ? await glbBounds(view) : unionBox(target.ids.map((id) => boxes.get(id)));
  }

  /** Down (or up) to the ground right where the piece is: slopes included. */
  async function drop() {
    problem = message = '';
    const t = target;
    if (!t) return;
    const own = new Set(t.ids);
    let points = meshes.filter((m) => own.has(m.id.split('::')[0])).flatMap((m) => (m.vertices ?? []) as Vec3[]);
    if (!points.length) {
      const b = await targetBox();
      if (b) for (let i = 0; i <= 6; i++) for (let k = 0; k <= 6; k++) points.push([b.min[0] + ((b.max[0] - b.min[0]) * i) / 6, b.min[1] + ((b.max[1] - b.min[1]) * k) / 6, b.min[2]]);
    }
    const dz = dropOnGround(points, meshes.filter((m) => ground.has(m.id.split('::')[0])));
    if (dz === null) {
      problem = 'Sotto il pezzo non c’è una collina o una piazza: spostalo sopra e riprova.';
      return;
    }
    onUpdate(moveTarget(project, t, [0, 0, dz]));
    if (!t.id.startsWith('glb:')) onSelect?.(t.ids[0]);
    message = `«${t.label}» è appoggiato sul terreno.`;
  }

  async function apply(p: [SnapPlace, SnapPlace]) {
    problem = message = '';
    place = p;
    const t = target;
    const s = surface;
    if (!t || !s) return;
    const before = project;
    try {
      const box = await targetBox();
      if (!box) throw Error('Il pezzo non è ancora visibile nella scena: aspetta che finisca il calcolo e riprova.');
      if (project !== before) throw Error('La scena è cambiata nel frattempo: ripeti.');
      const fit = snapToSurface(box, s, p, [...offset], gap);
      onUpdate(moveTarget(project, t, fit.delta));
      if (!t.id.startsWith('glb:')) onSelect?.(t.ids[0]);
      const over = Math.max(...fit.excess);
      message = `«${t.label}» è a contatto con ${s.label}.${over > 0.01 ? ` Attenzione: è più grande dello spazio di ${over.toFixed(0)} mm.` : ''}`;
    } catch (e) {
      problem = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<div class="sp">
  {#if waiting}
    <p role="status">La scena è ancora in calcolo: le superfici compaiono appena è pronto.</p>
  {:else if !surfaces.length && !ground.size}
    <p>Nella scena non c’è ancora un terrario, una collina o una piazza (montati e non ruotati) su cui appoggiare i pezzi. Creane uno e aggiungilo alla scena, poi torna qui.</p>
  {:else if !targets.length}
    <p>Non ci sono altri pezzi nella scena. Crea o importa un pezzo (anche un modello 3D con Tripo) e poi appoggialo qui.</p>
  {:else}
    <label>Pezzo<select value={target?.id} onchange={(e) => (targetId = e.currentTarget.value)}>{#each targets as t (t.id)}<option value={t.id}>{t.label}</option>{/each}</select></label>
    {#if ground.size}<button type="button" onclick={() => void drop()}>Appoggia sul terreno, qui dove si trova</button>{/if}
    {#if usable.length}
    <label>Superficie<select value={surface?.id} onchange={(e) => (surfaceId = e.currentTarget.value)}>{#each usable as s (s.id)}<option value={s.id}>{s.label}</option>{/each}</select></label>
    <div class="sp-where">
      <div class="sp-grid" role="group" aria-label="Punto di aggancio">
        {#each ROWS as v (v)}{#each COLS as u (u)}
          <button type="button" class:active={place[0] === u && place[1] === v} title="{wall ? 'Orizzontale' : 'Larghezza'}: {NAME[u]} · {wall ? 'altezza' : 'profondità'}: {NAME[v]}" aria-label="Aggancia: {NAME[u]}, {NAME[v]}" onclick={() => void apply([u, v])}>●</button>
        {/each}{/each}
      </div>
      <div>
        <p>Premi un punto: il pezzo va a contatto con la superficie e si aggancia lì.</p>
        <button type="button" onclick={() => void apply(['keep', 'keep'])}>Solo contatto, senza spostarlo di lato</button>
      </div>
    </div>
    <CastleSlider label="Spostamento dal punto ↔" min={-500} max={500} value={offset[0]} display="{offset[0]} mm" onChange={(v) => (offset = [v, offset[1]])} />
    <CastleSlider label="Spostamento dal punto {wall ? '↕' : '(profondità)'}" min={-500} max={500} value={offset[1]} display="{offset[1]} mm" onChange={(v) => (offset = [offset[0], v])} />
    <CastleSlider label="Distanza dalla superficie" min={0} max={50} step={0.5} value={gap} display={gap ? `${gap} mm` : 'a contatto'} onChange={(v) => (gap = v)} />
    <button type="button" class="primary" onclick={() => void apply(place)}>Appoggia</button>
    {/if}
    {#if message}<p class="ok" role="status">{message}</p>{/if}
    {#if problem}<p class="mech-inline-error" role="alert">{problem}</p>{/if}
    <p>Puoi anche trascinare il pezzo nella scena con «Snap 3D» acceso: a meno di 12 mm da fondo, piani e pareti si aggancia da solo.</p>
  {/if}
</div>

<style>
  .sp {
    display: flex;
    flex-direction: column;
    gap: 7px;
    font-size: 11.5px;
    --c-gold: #7fd18c;
  }
  .sp label {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 6px;
  }
  .sp select {
    flex: 1;
    min-width: 0;
  }
  p {
    margin: 0;
    font-size: 11px;
    color: var(--muted);
  }
  .sp-where {
    display: flex;
    gap: 10px;
    align-items: center;
  }
  .sp-grid {
    display: grid;
    grid-template-columns: repeat(3, 34px);
    gap: 3px;
    padding: 4px;
    border: 2px solid #35503b;
    border-radius: 6px;
  }
  .sp-grid button {
    height: 28px;
    padding: 0;
    color: #6d8873;
  }
  .sp-grid .active {
    color: #7fd18c;
    border-color: #7fd18c;
  }
  .ok {
    color: #bff0dc;
  }
</style>
