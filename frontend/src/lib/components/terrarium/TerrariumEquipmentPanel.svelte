<script lang="ts">
  import { TERRARIUM_MOUNTS, type TerrariumCatalog, type TerrariumDevice, type TerrariumEquipment, type TerrariumModule, type TerrariumMount } from '$lib/models/terrarium';
  import { availableMounts, deviceGroups, freeSpot, newDevice } from '$lib/editor/terrariumPlan';
  import CastleSlider from '../castle/CastleSlider.svelte';

  // Lights, sensors and boards of a module.
  let { catalog, module, post, onChange }: { catalog: TerrariumCatalog; module: TerrariumModule; post: number; onChange: (p: Partial<TerrariumModule>) => void } = $props();

  let open = $state(-1);
  let refused = $state('');
  const device = (id: string) => catalog.devices.find((d) => d.id === id);
  const set = (i: number, p: Partial<TerrariumEquipment>) => onChange({ equipment: module.equipment.map((e, k) => (k === i ? { ...e, ...p } : e)) });

  function add(d: TerrariumDevice) {
    const item = newDevice(catalog, module, d, post);
    refused = item ? '' : `«${d.label}» ha bisogno di un pannello fisso o di un fondo a cui fissarlo.`;
    if (!item) return;
    onChange({ equipment: [...module.equipment, item] });
    open = module.equipment.length;
  }
  /** half-size of the mounting surface along its two directions */
  function reach(e: TerrariumEquipment): [number, number] {
    const wall = e.mount === 'left' || e.mount === 'right';
    return [Math.round((wall ? module.depth : module.width) / 2), Math.round((wall || e.mount === 'back' ? module.height : module.depth) / 2)];
  }
</script>

{#each deviceGroups(catalog) as g (g.group)}
  <div class="tq-group">
    <span>{g.group}</span>
    {#each g.devices as d (d.id)}
      <button type="button" title={d.hint} disabled={module.equipment.length >= 16} onclick={() => add(d)}><i style="background:{d.color}"></i>{d.label}</button>
    {/each}
  </div>
{/each}
{#if refused}<p class="tq-note" role="status">{refused}</p>{/if}

{#each module.equipment as e, i (i)}
  {@const d = device(e.type)}
  {#if d}
    {@const [ru, rv] = reach(e)}
    <div class="tq-item">
      <div class="tq-head">
        <button type="button" class="tq-name" aria-expanded={open === i} onclick={() => (open = open === i ? -1 : i)}>{open === i ? '▾' : '▸'} {e.label || d.label} <small>{TERRARIUM_MOUNTS[e.mount]}</small></button>
        <button type="button" class="mini" title="Duplica" aria-label="Duplica" disabled={module.equipment.length >= 16} onclick={() => { onChange({ equipment: [...module.equipment, freeSpot(catalog, module, $state.snapshot(e) as TerrariumEquipment, post)] }); open = module.equipment.length; }}>⧉</button>
        <button type="button" class="mini" title="Togli" aria-label="Togli" onclick={() => { onChange({ equipment: module.equipment.filter((_, k) => k !== i) }); open = -1; }}>✕</button>
      </div>
      {#if open === i}
        <label>Dove
          <select value={e.mount} onchange={(ev) => set(i, { mount: ev.currentTarget.value as TerrariumMount, x: 0, y: 0 })}>
            {#each new Set([e.mount, ...availableMounts(module, d)]) as m (m)}<option value={m}>{TERRARIUM_MOUNTS[m]}</option>{/each}
          </select>
        </label>
        {#if e.mount === 'shelf' && module.shelves.length > 1}
          <CastleSlider label="Quale piano" min={1} max={module.shelves.length} value={e.shelf} onChange={(shelf) => set(i, { shelf })} />
        {/if}
        <CastleSlider label="Spostamento orizzontale" min={-ru} max={ru} value={e.x} display="{e.x} mm dal centro" onChange={(x) => set(i, { x })} />
        <CastleSlider label={rv === Math.round(module.height / 2) && ['back', 'left', 'right'].includes(e.mount) ? 'Altezza sulla parete' : 'Profondità'} min={-rv} max={rv} value={e.y} display="{e.y} mm dal centro" onChange={(y) => set(i, { y })} />
        {#if !d.spot}
          <CastleSlider label="Lunghezza" min={5} max={Math.max(d.size[0], module.width)} value={e.length || d.size[0]} display="{e.length || d.size[0]} mm" onChange={(length) => set(i, { length })} />
        {/if}
        <CastleSlider label={d.port ? 'Diametro interno' : d.tube || d.spot ? 'Diametro' : 'Larghezza'} min={3} max={Math.max(150, d.size[1])} value={e.width || d.size[1]} display="{e.width || d.size[1]} mm" onChange={(width) => set(i, { width })} />
        {#if !d.tube}
          <CastleSlider label={d.port ? 'Sporgenza fuori' : 'Spessore'} min={1} max={Math.max(80, d.size[2])} value={e.height || d.size[2]} display="{e.height || d.size[2]} mm" onChange={(height) => set(i, { height })} />
        {/if}
        <label class="check"><input type="checkbox" checked={e.turned} onchange={(ev) => set(i, { turned: ev.currentTarget.checked })} /> Ruota di 90°</label>
        <label class="check"><input type="checkbox" checked={e.cable_hole} onchange={(ev) => set(i, { cable_hole: ev.currentTarget.checked })} /> Foro per il cavo nel legno</label>
      {/if}
    </div>
  {/if}
{/each}
<p class="tq-note">Le misure degli accessori sono indicative: controllale sul pezzo che compri.</p>

<style>
  .tq-group {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
    align-items: center;
  }
  .tq-group span {
    width: 100%;
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    color: var(--muted);
  }
  .tq-group button {
    font-size: 10.5px;
    padding: 3px 7px;
    display: flex;
    align-items: center;
    gap: 5px;
  }
  .tq-group i {
    width: 9px;
    height: 9px;
    border-radius: 50%;
  }
  .tq-item {
    border: 1px solid #2f4035;
    border-radius: 6px;
    padding: 4px 6px;
    background: #17211b;
    font-size: 11px;
  }
  .tq-head {
    display: flex;
    gap: 3px;
  }
  .tq-name {
    flex: 1;
    text-align: left;
    background: none;
    border: 0;
    font-size: 11.5px;
  }
  .tq-name small,
  .tq-note {
    color: var(--muted);
    font-size: 10px;
  }
  .tq-note {
    margin: 0;
  }
  .check {
    display: flex;
    flex-direction: row;
    gap: 6px;
    align-items: center;
  }
</style>
