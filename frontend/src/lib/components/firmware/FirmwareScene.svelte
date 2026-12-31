<script lang="ts">
  /** Links the running program to the main 3D view and shows what is going on over it. */
  import { onMount, untrack } from 'svelte';
  import { onOverlayFrame, watchOverlayHost } from '../viewportOverlay';
  import { FirmwareLayer, type LayerDevice } from './firmwareLayer';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { clockText, firmwareOf, partSize, projectDevices } from '$lib/editor/firmwarePlan';
  import { RobotLayer } from './robotLayer';
  import RobotPad from './RobotPad.svelte';
  import { commandedRobot, readsCommands } from '$lib/editor/robotCommands';
  import { buildRobots, robotsKey } from '$lib/editor/robotMotion';
  import type { Project, Vec3 } from '$lib/models/project';

  let { project, onUpdate, onOpen }: { project: Project; onUpdate: (p: Project) => void; onOpen: () => void } = $props();

  let layer = $state.raw<FirmwareLayer | null>(null);
  // the library is only needed when the project has a program or placed parts
  let wanted = $derived(!!project.firmware && (firmwareOf(project).files.length > 0 || Object.keys(firmwareOf(project).devices).length > 0));
  $effect(() => { if (wanted) void run.load(); });

  // robots moved by the program; a new run or a moved robot starts again from the drawing
  const robots = new RobotLayer();
  let robotKey = $derived(wanted ? robotsKey(project) : '');
  let falling = $state(false);
  let walks = $state(false);
  let follow = $state(true);
  $effect(() => { robots.follow = follow; });
  $effect(() => {
    robotKey; run.started;
    untrack(() => { robots.set(robotKey ? buildRobots(project) : []); walks = robots.walks; });
  });

  let controls = $derived(project.firmware?.controls && commandedRobot(project) === project.firmware.controls.group && readsCommands(project) ? project.firmware.controls : null);

  let shown = $derived<LayerDevice[]>(
    !wanted ? [] : projectDevices(run.library, project).flatMap((d) => {
      if (!d.def || d.binding?.drives) return [];              // a motor of a robot is already drawn in it
      const inst = project.instances.find((i) => i.id === d.id)!;
      return [{ id: d.id, label: d.label, kind: d.def.visual.kind, model: d.def.model, params: d.binding?.params ?? {}, shape: d.def.visual.shape ?? null, color: d.def.visual.color, size: partSize(d.def, d.binding?.params), pose: d.binding?.pose ?? null, bench: [inst.x, inst.y, inst.elevation ?? 0] as Vec3 }];
    })
  );
  // rebuild models only when what they show has changed, not at each edit of the program
  let shownKey = $derived(JSON.stringify(shown));
  let pixelKey = $derived(Object.values(run.devices).map((s) => s.pixels?.length ?? 0).join());
  $effect(() => {
    shownKey; pixelKey;
    const l = layer;
    untrack(() => l?.sync(shown, run.devices));
  });
  $effect(() => { layer?.setDark(run.dark && run.active); });

  let pid = '';
  $effect(() => {
    if (project.id !== pid) {
      if (pid) { run.stop(); run.live = {}; run.placing = null; }
      pid = project.id;
    }
  });

  onMount(() => {
    const detach = run.attach({ project: () => project, update: (p) => onUpdate(p) });
    const unwatch = watchOverlayHost((h) => {
      layer?.dispose();
      layer = h ? new FirmwareLayer(h) : null;
      robots.host = h;
    });
    run.player.tap = (states, ms) => robots.step(states, ms);
    const unframe = onOverlayFrame((dt) => {
      if (run.phase === 'running') run.player.advance(dt, run.speed);
      layer?.frame(run.player.states, run.phase === 'running' ? dt : 0, run.active);
      robots.draw(run.active);
      if (falling !== (run.active && !robots.steady)) falling = !falling;
    });
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') run.cancelPlace(); };
    window.addEventListener('keydown', esc);
    return () => { detach(); run.player.tap = null; unframe(); unwatch(); robots.draw(false); layer?.dispose(); window.removeEventListener('keydown', esc); };
  });
</script>

{#if run.placing}
  <div class="bar pick" role="status">
    <span>{run.placing.mode === 'link' ? 'Clicca il pezzo della scena che deve accendersi' : 'Clicca la superficie su cui appoggiare'}: <b>{run.placing.label}</b></span>
    <button type="button" onclick={() => run.cancelPlace()}>Annulla</button>
  </div>
{:else if run.active}
  {#if controls}<RobotPad {controls} />{/if}
  <div class="bar" role="status">
    <span class="dot" class:on={run.phase === 'running'}></span>
    <button type="button" class="link" onclick={onOpen}>{run.phase === 'running' ? 'Programma in esecuzione' : run.phase === 'paused' ? 'Programma in pausa' : 'Programma fermo'} · {clockText(run.clock)}</button>
    {#if falling}<span class="fall" title="Il peso cade fuori dai piedi appoggiati: il robot vero si ribalterebbe">⚠ Perde l’equilibrio</span>{/if}
    {#if walks}<button type="button" class:active={follow} aria-pressed={follow} onclick={() => (follow = !follow)} title="La vista accompagna il robot mentre cammina">Segui</button>{/if}
    <button type="button" class:active={run.dark} aria-pressed={run.dark} onclick={() => (run.dark = !run.dark)} title="Abbassa la luce della scena per vedere meglio i LED">Buio</button>
    <button type="button" onclick={() => run.stop()}>Ferma</button>
  </div>
{/if}

<style>
  .bar{position:absolute;left:50%;bottom:14px;transform:translateX(-50%);z-index:3;display:flex;align-items:center;gap:8px;background:#16222ef0;border:1px solid #3c546c;border-radius:20px;padding:5px 8px 5px 14px;font-size:12px;white-space:nowrap}
  .bar.pick{background:#4a3818f2;border-color:#d9a441;color:#ffe6b0}
  .bar button{padding:3px 10px;font-size:11px;border-radius:12px}
  .bar button.active{background:#2c665c;border-color:#69c7b2}
  .fall{color:#ffb86b;font-weight:600}
  .bar .link{background:none;border:0;padding:0;font-size:12px;color:inherit}
  .bar .link:hover{text-decoration:underline}
  .dot{width:9px;height:9px;border-radius:50%;background:#7c8a98}
  .dot.on{background:#4fe08a;box-shadow:0 0 8px #4fe08a}
</style>
