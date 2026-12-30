<script lang="ts">
  import ParamControl from './ParamControl.svelte';
  import DisplayView from './DisplayView.svelte';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { glow, liveParams, paramValue, patchDevice, seen, turn, type ProjectDevice } from '$lib/editor/firmwarePlan';
  import type { ParamValue } from '$lib/models/firmware';
  import { sceneRobots } from '$lib/editor/robotMotion';
  import type { Project } from '$lib/models/project';

  let { device, project, problems = [], onUpdate, onRemove }: {
    device: ProjectDevice;
    project: Project;
    problems?: string[];
    onUpdate: (p: Project) => void;
    onRemove: (id: string) => void;
  } = $props();

  let removing = $state(false);
  let s = $derived(run.devices[device.id]);
  let def = $derived(device.def);
  let kind = $derived(def?.visual.kind ?? 'part');
  const current = (id: string): ParamValue => run.live[device.id]?.[id] ?? paramValue(device, id);
  let live = $derived(liveParams(def?.params ?? [], current));
  let fixed = $derived(def?.params.filter((p) => !p.live) ?? []);
  let pose = $derived(device.binding?.pose ?? null);
  let host = $derived(pose?.object_id ? project.cad_objects.find((o) => o.id === pose!.object_id) : null);
  let warnings = $derived(run.warnings.filter((w) => w.device === device.id));
  // motors can turn a joint of a robot of the scene
  const TURNS = ['servo', 'stepper', 'propeller', 'fan'];
  let robots = $derived(TURNS.includes(kind) ? sceneRobots(project) : []);
  let drives = $derived(device.binding?.drives ?? null);
  let lost = $derived(!!drives && !robots.some((r) => r.group === drives!.group && r.joints.includes(drives!.joint)));
  function setJoint(v: string) {
    const [group, joint] = v ? (JSON.parse(v) as [string, string]) : ['', ''];
    onUpdate(patchDevice(project, device.id, { drives: v ? { group, joint, reverse: drives?.reverse ?? false } : null }));
  }
  let light = $derived(seen(glow(s)));

  function setLive(id: string, v: ParamValue) { run.setLive(device.id, id, v); }
  const setFixed = (id: string, v: ParamValue) => onUpdate(patchDevice(project, device.id, { params: { ...device.binding?.params, [id]: v } }));
  const number = (v: number, digits = 1) => v.toLocaleString('it-IT', { maximumFractionDigits: digits });
</script>

<article class:bad={s?.damaged || warnings.some((w) => w.severity === 'error')}>
  <header>
    <span class="lamp" class:lit={light > 0} style:--c={s?.color ?? def?.visual.color ?? '#7c8a98'} style:--k={light}></span>
    <div class="name"><b>{device.label}</b>{#if def}{#if def.label !== device.label}<small>{def.label}</small>{/if}{:else}<small>Solo sullo schema: non reagisce al programma</small>{/if}</div>
    {#if s}<span class="value">{s.damaged ? 'Bruciato' : s.value}</span>{/if}
  </header>
  {#if s?.pixels?.length}<div class="pixels" aria-hidden="true">{#each s.pixels.slice(0, 120) as p, i (i)}<i style:background={'#' + p.replace('#', '')}></i>{/each}</div>{/if}
  {#if s?.display}<DisplayView display={s.display} />{/if}
  {#each live as p (p.id)}
    <ParamControl param={p} value={current(p.id)} hold={kind === 'button'} onChange={(v) => setLive(p.id, v)} />
  {/each}
  {#each [...problems, ...warnings.map((w) => w.message)] as m, i (i)}<p class="warning">{m}</p>{/each}
  {#if s && !s.damaged && s.current_ma > 0.05}<small>{number(s.current_ma)} mA · {number(s.volts, 2)} V</small>{/if}

  {#if robots.length || drives}
    <div class="place">
      <label class="joint">Muove<select value={drives && !lost ? JSON.stringify([drives.group, drives.joint]) : ''} onchange={(e) => setJoint(e.currentTarget.value)}>
        <option value="">{lost ? 'snodo che non c’è più' : 'nessuno snodo'}</option>
        {#each robots as r, i (r.group)}<optgroup label={robots.length > 1 ? `${r.name} ${i + 1}` : r.name}>{#each r.joints as j (j)}<option value={JSON.stringify([r.group, j])}>{j}</option>{/each}</optgroup>{/each}
      </select></label>
      {#if drives}<label class="rev"><input type="checkbox" checked={drives.reverse} onchange={(e) => onUpdate(patchDevice(project, device.id, { drives: { ...drives!, reverse: e.currentTarget.checked } }))} /> Al contrario</label>{/if}
    </div>
  {/if}
  {#if def && !drives}
    <div class="place">
      {#if pose}
        <small>{pose.object_id ? (host ? `Collegato a «${host.name}»` : 'Il pezzo collegato non c’è più') : 'Messo nella scena'}</small>
        <button type="button" class="mini" onclick={() => run.askPlace(device.id, device.label, 'place')}>Sposta</button>
        {#if !pose.object_id}<button type="button" class="mini" title="Gira di 45°" onclick={() => onUpdate(patchDevice(project, device.id, { pose: turn(pose!, 45) }))}>Gira</button>{/if}
        <button type="button" class="mini" onclick={() => onUpdate(patchDevice(project, device.id, { pose: null }))}>Togli dalla scena</button>
      {:else}
        <button type="button" class="mini" disabled={!project.cad_objects.length} title={project.cad_objects.length ? 'Poi clicca la superficie su cui appoggiarlo' : 'Prima aggiungi un pezzo alla scena'} onclick={() => run.askPlace(device.id, device.label, 'place')}>Metti nella scena</button>
      {/if}
      {#if !host && project.cad_objects.length}<button type="button" class="mini" title="Per esempio il neon di un terrario: si accenderà lui" onclick={() => run.askPlace(device.id, device.label, 'link')}>Collega a un pezzo della scena</button>{/if}
    </div>
  {/if}
  <details>
    <summary>Dettagli</summary>
    {#each fixed as p (p.id)}
      <ParamControl param={p} value={paramValue(device, p.id)} onChange={(v) => setFixed(p.id, v)} />
    {/each}
    {#if def?.notes}<p><small>{def.notes}</small></p>{/if}
    {#if def?.sources.length}<p class="sources"><small>Dati: {#each def.sources as src, i (i)}<a href={src.url} target="_blank" rel="noreferrer">{src.title}</a>{i < def.sources.length - 1 ? ', ' : ''}{/each}</small></p>{/if}
    {#if removing}
      <div class="row"><span>Togliere il componente e i suoi fili?</span><button type="button" class="mini" onclick={() => onRemove(device.id)}>Sì, togli</button><button type="button" class="mini" onclick={() => (removing = false)}>No</button></div>
    {:else}<button type="button" class="mini" onclick={() => (removing = true)}>Togli dal circuito</button>{/if}
  </details>
</article>

<style>
  article{border:1px solid #384959;border-radius:8px;padding:10px;background:#1b2530;min-width:0}
  article.bad{border-color:#b55259}
  header{display:flex;align-items:center;gap:9px}
  .name{min-width:0;flex:1}
  .name b,.name small{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .value{font-weight:600;color:#bfe9df;text-align:right}
  .lamp{flex:none;width:16px;height:16px;border-radius:50%;background:#39444f;border:1px solid #566675}
  .lamp.lit{background:color-mix(in srgb,var(--c) calc(25% + var(--k)*75%),#39444f);box-shadow:0 0 calc(4px + var(--k)*14px) var(--c)}
  .pixels{display:flex;flex-wrap:wrap;gap:2px;margin:8px 0 2px}
  .pixels i{width:10px;height:10px;border-radius:2px;border:1px solid #44525f}
  .place{display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin-top:8px}
  .place small{flex:1 1 100%}
  .joint,.rev{display:flex;flex-direction:row;align-items:center;gap:6px;font-size:11px}
  .joint{flex:1}
  .joint select{flex:1;min-width:0}
  .mini{padding:3px 8px;font-size:11px}
  .warning{margin:6px 0 0;padding:6px 8px;font-size:12px}
  details{margin-top:8px}
  summary{cursor:pointer;font-size:11px;color:#93a5b8}
  a{color:#8fd0ff}
</style>
