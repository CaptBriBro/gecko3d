<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import type { CadObject, Mesh, Project } from '$lib/models/project';
  import { mousePlacing as mouse, sceneTracks, type Desk } from '$lib/editor/mousePlacing.svelte';
  import { busyPlots, targetAt, type Busy, type Target, type TrackRun } from '$lib/editor/scenePlacing';
  import { getGroupKey } from '$lib/editor/groupHelpers';
  import { onOverlayFrame, watchOverlayHost, type OverlayHost } from '../viewportOverlay';
  import { MouseGhost } from './mouseGhost';

  // Lays pieces in the main 3D view with the mouse: the piece follows the pointer, a click leaves it there.
  let { project, meshes, add, swap }: { project: Project; meshes: Mesh[]; add: Desk['add']; swap: Desk['swap'] } = $props();

  let ghost = $state.raw<MouseGhost | null>(null);
  let target = $state.raw<Target | null>(null);
  let runs: TrackRun[] = [], busy: Busy[] = [], byId = new Map<string, CadObject>();
  let pointer: [number, number] | null = null, dirty = false, down: [number, number] | null = null, wheelAt = 0;

  $effect(() => { const h = mouse.hand, g = ghost; untrack(() => { g?.set(h?.built.meshes ?? [], h?.from ?? [0, 0, 0]); if (!h) target = null; dirty = true; }); });
  $effect(() => { mouse.turn; mouse.step; dirty = true; });
  // what is in the scene, only while something is held
  let on = $derived(mouse.active);
  $effect(() => {
    if (!on) return;
    const p = project, m = meshes, moving = mouse.hand?.moving;
    let old = false;
    byId = new Map(p.cad_objects.map((o) => [o.id, o]));
    void sceneTracks(p).then((r) => {
      if (old) return;
      const own = new Set(p.cad_objects.filter((o) => moving?.has(o.id)).map((o) => getGroupKey(o) ?? o.id));
      runs = r.filter((x) => !own.has(x.group));
      busy = busyPlots(p.cad_objects, m, new Set([...own, ...r.map((x) => x.group)]));
      dirty = true;
    }).catch(() => {});                          // without the catalogue only the check on the tracks is missing
    return () => { old = true; };
  });

  function aim() {
    dirty = false;
    const h = mouse.hand;
    const hit = h && pointer && ghost ? ghost.pointed(...pointer, h.moving) : null;
    if (!h || !hit) { target = null; ghost?.show(null); return; }
    const under = byId.get(hit.id);
    target = targetAt(h, hit.point, mouse.turn, { runs, busy, base: under, support: under && (getGroupKey(under) ?? under.id), step: mouse.step });
    ghost?.show(target);
    mouse.fit(target.run);
  }

  onMount(() => {
    const detach = mouse.attach({ project: () => project, meshes: () => meshes, add, swap });
    let host: OverlayHost | null = null;
    const move = (e: PointerEvent) => { pointer = [e.clientX, e.clientY]; dirty = true; };
    const press = (e: PointerEvent) => { down = e.button === 0 ? [e.clientX, e.clientY] : null; };
    const release = (e: PointerEvent) => {
      const from = down;
      down = null;
      if (!mouse.hand || !from || Math.hypot(e.clientX - from[0], e.clientY - from[1]) > 5) return;    // a drag turns the view
      pointer = [e.clientX, e.clientY];
      aim();
      if (target) mouse.place(target);
    };
    const wheel = (e: WheelEvent) => {
      if (!mouse.hand || !e.shiftKey) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (e.timeStamp - wheelAt < 90) return;
      wheelAt = e.timeStamp;
      mouse.rotate((e.deltaY || e.deltaX) > 0 ? -15 : 15);
    };
    const leave = () => { pointer = null; dirty = true; };
    const listen = (h: OverlayHost, on: boolean) => {
      const f = on ? 'addEventListener' : 'removeEventListener';
      h.dom[f]('pointermove', move as EventListener);
      h.dom[f]('pointerdown', press as EventListener);
      h.dom[f]('pointerup', release as EventListener);
      h.dom[f]('pointerleave', leave);
      h.dom[f]('wheel', wheel as EventListener, { capture: true, passive: false } as AddEventListenerOptions);
    };
    const unwatch = watchOverlayHost((h) => {
      if (host) listen(host, false);
      ghost?.dispose();
      host = h;
      ghost = h ? new MouseGhost(h) : null;
      if (h) listen(h, true);
    });
    const unframe = onOverlayFrame(() => { if (dirty && mouse.active) aim(); });
    const keys = (e: KeyboardEvent) => {
      if (!mouse.active || e.metaKey || e.ctrlKey || e.altKey) return;
      const t = e.target as HTMLElement | null;
      if (t && ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName) && e.key !== 'Escape') return;
      const act = ({ Escape: () => mouse.stop(), ArrowLeft: () => mouse.rotate(15), ArrowRight: () => mouse.rotate(-15), r: () => mouse.rotate(e.shiftKey ? -90 : 90), v: () => mouse.another() } as Record<string, () => void>)[e.key.length === 1 ? e.key.toLowerCase() : e.key];
      if (!act) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      act();
    };
    window.addEventListener('keydown', keys, { capture: true });
    return () => { detach(); unframe(); unwatch(); if (host) listen(host, false); ghost?.dispose(); window.removeEventListener('keydown', keys, { capture: true }); };
  });
</script>

{#if mouse.active}
  <div class="bar" role="status">
    <span class="say" class:bad={target?.state === 'bad' || !!mouse.error} class:near={target?.state === 'near'}>
      {#if mouse.error}{mouse.error}
      {:else if !mouse.hand}Preparo «{mouse.label}»…
      {:else if target?.note}{target.note}
      {:else}<b>{mouse.label}</b> · {target?.run ? 'agganciato alla pista, clicca' : 'clicca dove lo vuoi'}{#if mouse.placed} · posati {mouse.placed}{/if}{#if mouse.busy} · preparo il prossimo…{/if}{/if}
    </span>
    <button type="button" title="Gira di 15° (freccia sinistra, oppure Maiusc e rotella)" aria-label="Gira a sinistra" onclick={() => mouse.rotate(15)}>⟲</button>
    <button type="button" title="Gira di 15° (freccia destra). R: 90°" aria-label="Gira a destra" onclick={() => mouse.rotate(-15)}>⟳</button>
    {#if mouse.seeded}
      <button type="button" title="Un’altra forma (V)" aria-label="Un’altra forma" disabled={mouse.busy} onclick={() => mouse.another()}>🎲</button>
      <label title="Dopo ogni clic arriva una forma nuova"><input type="checkbox" bind:checked={mouse.vary} /> sempre diversi</label>
    {/if}
    <label>Griglia <select bind:value={mouse.step}><option value={0}>libera</option><option value={5}>5 mm</option><option value={10}>10 mm</option><option value={20}>20 mm</option></select></label>
    <button type="button" class="end" title="Esc" onclick={() => mouse.stop()}>Fine</button>
  </div>
{/if}

<style>
  .bar { position: absolute; left: 50%; bottom: 14px; transform: translateX(-50%); z-index: 4; display: flex; flex-wrap: wrap; justify-content: center; align-items: center; gap: 6px 8px; max-width: calc(100% - 24px); padding: 6px 10px 6px 14px; border: 1px solid #6f9440; border-radius: 16px; background: #1d2616f2; font-size: 12px; }
  .bar button { padding: 3px 9px; font-size: 12px; border-radius: 12px; }
  .bar label { display: flex; flex-direction: row; align-items: center; gap: 4px; margin: 0; font-size: 11px; white-space: nowrap; }
  .bar select { width: auto; padding: 2px 4px; font-size: 11px; }
  .bar input { width: auto; margin: 0; }
  .say.near { color: #ffd08a; }
  .say.bad { color: #ff9d8f; }
  .end { background: #3b5a22; }
</style>
