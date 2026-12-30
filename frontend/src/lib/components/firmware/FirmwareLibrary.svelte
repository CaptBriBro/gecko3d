<script lang="ts">
  import { onMount } from 'svelte';
  import ParamControl from './ParamControl.svelte';
  import { api } from '$lib/services/api';
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { gpioChoices, libraryGroups, signalPins } from '$lib/editor/firmwarePlan';
  import type { DeviceDef, ParamValue } from '$lib/models/firmware';
  import type { Project } from '$lib/models/project';

  let { project, onUpdate, onOpenProgram, onFit }: { project: Project; onUpdate: (p: Project) => void; onOpenProgram: () => void; onFit?: () => void } = $props();
  let query = $state('');
  let open = $state('');
  let params = $state<Record<string, ParamValue>>({});
  let gpio = $state<Record<string, string>>({});
  let manual = $state(false);
  let busy = $state(false);
  let error = $state('');
  let done = $state<{ id: string; label: string; notes: string[] } | null>(null);
  onMount(() => void run.load());

  let groups = $derived(libraryGroups(run.library?.devices ?? [], query));
  let choices = $derived(gpioChoices(project, run.library));

  function show(d: DeviceDef) {
    open = open === d.model ? '' : d.model;
    params = Object.fromEntries(d.params.filter((p) => !p.live).map((p) => [p.id, p.default]));
    gpio = {};
    manual = false;
    error = '';
  }
  async function add(d: DeviceDef) {
    busy = true;
    error = '';
    const before = project;
    try {
      const wanted = manual ? Object.fromEntries(Object.entries(gpio).filter(([, v]) => v)) : {};
      const r = await api.firmwareAdd({ project, model: d.model, params, ...(Object.keys(wanted).length ? { gpio: wanted } : {}), auto_wire: true });
      if (project !== before) throw Error('Il progetto è cambiato nel frattempo: riprova.');
      onUpdate(r.project);
      onFit?.();
      done = { id: r.instance_id, label: r.project.instances.find((i) => i.id === r.instance_id)?.label ?? d.label, notes: r.notes };
      open = '';
    } catch (e) { error = e instanceof Error ? e.message : String(e); }
    finally { busy = false; }
  }
</script>

<div class="row top">
  <input type="search" placeholder="Cerca: led, temperatura, motore…" aria-label="Cerca un componente" bind:value={query} />
  <button type="button" onclick={onOpenProgram}>Vai al programma</button>
</div>
{#if run.error && !run.library}<p class="error">{run.error}</p>{/if}
{#if done}
  <div class="done" role="status">
    <div><b>{done.label}</b> aggiunto.{#each done.notes as n, i (i)}<br /><small>{n}</small>{/each}</div>
    <button type="button" onclick={() => run.askPlace(done!.id, done!.label, 'place')} disabled={!project.cad_objects.length} title={project.cad_objects.length ? '' : 'Prima aggiungi un pezzo alla scena'}>Metti nella scena</button>
  </div>
{/if}

{#if !run.library && !run.error}<p class="muted">Carico i componenti…</p>{/if}
{#each groups as g (g.category)}
  <h3>{g.category}</h3>
  <div class="grid">
    {#each g.devices as d (d.model)}
      <article class:open={open === d.model}>
        <button type="button" class="head" aria-expanded={open === d.model} onclick={() => show(d)}>
          <i style:background={d.visual.color}></i><span><b>{d.label}</b><small>{d.hint}</small></span>
        </button>
        {#if open === d.model}
          {@const pins = signalPins(d.pins)}
          <div class="body">
            {#each d.params.filter((p) => !p.live) as p (p.id)}
              <ParamControl param={p} value={params[p.id]} onChange={(v) => (params = { ...params, [p.id]: v })} />
            {/each}
            {#if pins.length && choices.length && d.visual.kind !== 'board'}
              <fieldset>
                <legend>Contatto sull’ESP32</legend>
                <label class="check"><input type="radio" checked={!manual} onchange={() => (manual = false)} />Automatico (consigliato)</label>
                <label class="check"><input type="radio" checked={manual} onchange={() => (manual = true)} />Lo scelgo io</label>
                {#if manual}
                  {#each pins as p (p.number)}
                    <label>{p.name}<select value={gpio[p.number] ?? ''} onchange={(e) => (gpio = { ...gpio, [p.number]: e.currentTarget.value })}>
                      <option value="">Automatico</option>
                      {#each choices as c (c.value)}<option value={c.value} disabled={c.used}>{c.label}{c.used ? ' (già usato)' : ''}</option>{/each}
                    </select></label>
                  {/each}
                {/if}
              </fieldset>
            {/if}
            {#if d.notes}<p><small>{d.notes}</small></p>{/if}
            {#if d.sources.length}<p><small>Dati presi da: {#each d.sources as s, i (i)}<a href={s.url} target="_blank" rel="noreferrer">{s.title}</a>{i < d.sources.length - 1 ? ', ' : ''}{/each}</small></p>
            {:else}<p><small>Senza foglio dati: valori tipici da confrontare con il componente vero.</small></p>{/if}
            {#if error}<p class="error">{error}</p>{/if}
            <button type="button" class="primary" disabled={busy} onclick={() => void add(d)}>{busy ? 'Aggiungo…' : d.visual.kind === 'board' ? 'Aggiungi' : 'Aggiungi e collega'}</button>
          </div>
        {/if}
      </article>
    {/each}
  </div>
{:else}
  {#if run.library}<p class="muted">Nessun componente con questo nome.</p>{/if}
{/each}

<style>
  .top input{flex:1}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px;align-items:start}
  article{border:1px solid #384959;border-radius:8px;background:#1b2530;overflow:hidden}
  article.open{border-color:#69c7b2}
  .head{width:100%;display:flex;gap:10px;align-items:center;text-align:left;background:none;border:0;border-radius:0;padding:10px}
  .head span{min-width:0}
  .head b,.head small{display:block}
  .head i{flex:none;width:18px;height:18px;border-radius:50%;border:2px solid #ffffff30}
  .body{padding:0 10px 10px}
  fieldset{border:1px solid #384959;border-radius:6px;margin:8px 0;padding:6px 10px}
  legend{font-size:11px;color:#aab8ca}
  .done{display:flex;gap:10px;align-items:center;justify-content:space-between;background:#29463f;border:1px solid #45796b;border-radius:7px;padding:8px 10px;margin:8px 0}
  a{color:#8fd0ff}
</style>
