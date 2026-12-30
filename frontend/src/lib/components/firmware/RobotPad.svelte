<script lang="ts">
  /** Remote control over the scene. It never moves the robot itself: it types, presses or asks, and the program answers. */
  import { onMount } from 'svelte';
  import { api } from '$lib/services/api';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { MOVES, WAYS, commandOfKey, reaches, sign, waysOf, type Way } from '$lib/editor/robotCommands';
  import type { RobotCommand, RobotControls } from '$lib/models/firmware';

  let { controls }: { controls: RobotControls } = $props();
  let ways = $derived(waysOf(controls));
  let picked = $state<Way | null>(null);
  let way = $derived(picked && ways.includes(picked) ? picked : ways[0]);
  let keys = $state(false);
  let error = $state('');
  let down = $state<string | null>(null);
  let held: { c: RobotCommand; way: Way; timer?: ReturnType<typeof setInterval> } | null = null;

  const ask = (action: string) => {
    if (!run.sessionId) return;
    api.firmwareHttp(run.sessionId, { method: 'GET', path: `/comando?nome=${action}`, body: '' }).then(
      (a) => { error = a.status === 200 ? '' : a.body.slice(0, 80); }, (e) => { error = e instanceof Error ? e.message : String(e); });
  };
  function press(c: RobotCommand) {
    if (!way || !reaches(c, way) || run.phase !== 'running') return;
    release();
    held = { c, way };
    down = c.action;
    if (way === 'serial') run.send(c.word + '\n');
    else if (way === 'button') run.setLive(c.button!, 'pressed', true);
    else {
      ask(c.action);
      if (controls.hold && MOVES.has(c.action)) held.timer = setInterval(() => ask(c.action), 300);     // like the page on the phone
    }
  }
  function release() {
    const h = held;
    held = null;
    down = null;
    if (!h) return;
    if (h.way === 'button') run.setLive(h.c.button!, 'pressed', false);
    if (h.timer) { clearInterval(h.timer); ask('fermo'); }
  }
  onMount(() => {
    // before the shortcuts of the editor, which use some of the same letters
    const typing = (e: KeyboardEvent) => e.target instanceof HTMLElement && (/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || e.target.isContentEditable);
    const on = (e: KeyboardEvent) => {
      if (!keys || typing(e) || e.metaKey || e.ctrlKey || e.altKey) return;
      const c = commandOfKey(controls, e.key);
      if (!c) return;
      e.preventDefault();
      e.stopImmediatePropagation();
      if (!e.repeat) press(c);
    };
    const off = (e: KeyboardEvent) => { if (held && commandOfKey(controls, e.key)?.action === held.c.action) release(); };
    window.addEventListener('keydown', on, true);
    window.addEventListener('keyup', off, true);
    window.addEventListener('blur', release);
    return () => { release(); window.removeEventListener('keydown', on, true); window.removeEventListener('keyup', off, true); window.removeEventListener('blur', release); };
  });
</script>

{#if way}
  <div class="pad" role="group" aria-label="Comanda il robot">
    <div class="top">
      {#if ways.length > 1}<select aria-label="Da dove arriva il comando" value={way} onchange={(e) => { release(); picked = e.currentTarget.value as Way; }}>{#each ways as w (w)}<option value={w}>{WAYS[w]}</option>{/each}</select>{:else}<span>{WAYS[way]}</span>{/if}
      <button type="button" class:active={keys} aria-pressed={keys} onclick={() => (keys = !keys)} title="Usa le frecce della tastiera, la barra spaziatrice per fermarlo e le lettere dei comandi">Tastiera</button>
    </div>
    <div class="keys">
      {#each controls.commands as c (c.action)}
        <button type="button" class="k {c.action}" class:own={!sign(c)} class:down={down === c.action} disabled={!reaches(c, way) || run.phase !== 'running'} title={c.label + (way === 'serial' && c.word ? ` · scrive «${c.word}»` : '')} aria-label={c.label}
          onpointerdown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); press(c); }} onpointerup={release} onpointercancel={release}
          onkeydown={(e) => { if ((e.key === 'Enter' || e.key === ' ') && !e.repeat) { e.preventDefault(); press(c); } }} onkeyup={release}>{sign(c) || c.label}</button>
      {/each}
    </div>
    {#if error}<small class="bad">{error}</small>{/if}
  </div>
{/if}

<style>
  .pad{position:absolute;right:12px;bottom:58px;z-index:3;width:156px;background:#16222ef0;border:1px solid #3c546c;border-radius:12px;padding:8px;font-size:11px}
  .top{display:flex;justify-content:space-between;align-items:center;gap:6px;margin-bottom:6px}
  .top select{width:auto;min-width:0;margin:0;padding:2px 4px;font-size:11px}
  .top button{padding:3px 8px;font-size:11px;border-radius:12px}
  .active{background:#2c665c;border-color:#69c7b2}
  .keys{display:grid;grid-template-columns:repeat(3,1fr);grid-template-areas:'slow up fast' 'left stop right' '. back .';gap:4px}
  .k{padding:9px 0;font-size:15px;touch-action:none;user-select:none}
  .down{background:#3f8f80;border-color:#9be5d5}
  .avanti{grid-area:up}.indietro{grid-area:back}.sinistra{grid-area:left}.destra{grid-area:right}.fermo{grid-area:stop}.veloce{grid-area:fast}.lento{grid-area:slow}
  .own{grid-column:1/-1;font-size:12px;padding:6px 4px;overflow:hidden;text-overflow:ellipsis}
  .bad{color:#ffb86b}
</style>
