<script lang="ts">
  import type { TerrariumCatalog, TerrariumDrawers, TerrariumElectronics, TerrariumModule, TerrariumShelf, TerrariumTub } from '$lib/models/terrarium';
  import { moduleDef, withTub } from '$lib/editor/terrariumPlan';
  import CastleChoice from '../castle/CastleChoice.svelte';
  import CastleSlider from '../castle/CastleSlider.svelte';
  import { optionMap } from './options';

  // What a component has inside: drawers, front board and shelves, or the electronics plate.
  let { catalog, module, onChange }: { catalog: TerrariumCatalog; module: TerrariumModule; onChange: (p: Partial<TerrariumModule>) => void } = $props();

  let features = $derived(moduleDef(catalog, module.kind).features);
  let d = $derived(module.drawers);
  let el = $derived(module.electronics);
  const drawers = (p: Partial<TerrariumDrawers>) => onChange({ drawers: { ...d, ...p } });
  const electronics = (p: Partial<TerrariumElectronics>) => onChange({ electronics: { ...el, ...p } });
  const shelf = (i: number, p: Partial<TerrariumShelf>) => onChange({ shelves: module.shelves.map((s, k) => (k === i ? { ...s, ...p } : s)) });
  const addShelf = () => onChange({ shelves: [...module.shelves, { ...catalog.defaults.shelf, height: Math.round((module.height * (module.shelves.length + 1)) / (module.shelves.length + 2)) }] });
  let said = $state('');
  /** the side it leaves by is adapted, so the tub never ends in an error about the windows */
  function tub(p: Partial<TerrariumTub>) {
    const r = withTub(catalog, $state.snapshot(module) as TerrariumModule, p);
    if (r.said || p.pull) said = r.said;
    onChange(r.patch);
  }
  const PULLS = { front: { label: 'Davanti', hint: '' }, left: { label: 'Sinistra', hint: '' }, right: { label: 'Destra', hint: '' }, back: { label: 'Dietro', hint: '' } };
  const FANS = [40, 60, 80, 92, 120] as const;
</script>

{#if features.includes('drawers')}
  <CastleSlider label="Cassetti per fila" min={1} max={6} value={d.columns} onChange={(columns) => drawers({ columns })} />
  <CastleSlider label="File di cassetti" min={1} max={6} value={d.rows} onChange={(rows) => drawers({ rows })} />
  <CastleChoice label="Giunto dei cassetti" value={d.joint} options={optionMap(catalog.drawer_joints)} onChange={(joint) => drawers({ joint })} />
  {#if d.joint === 'finger' || d.joint === 'dovetail'}
    <CastleSlider label="Larghezza delle dita" min={5} max={60} value={d.finger_width} display="circa {d.finger_width} mm" onChange={(finger_width) => drawers({ finger_width })} />
  {/if}
  <CastleChoice label="Maniglia" value={d.handle} options={{ cutout: { label: 'Incavo', hint: 'Mezzaluna nel bordo del frontale' }, knob: { label: 'Pomello', hint: 'Foro Ø5 al centro del frontale' }, none: { label: 'Nessuna', hint: 'Frontale liscio' } }} onChange={(handle) => drawers({ handle })} />
  <details>
    <summary>Spessori e giochi</summary>
    <CastleSlider label="Frontale" min={9} max={30} value={d.front_thickness} display="{d.front_thickness} mm" onChange={(front_thickness) => drawers({ front_thickness })} />
    <CastleSlider label="Fianchi" min={9} max={25} value={d.side_thickness} display="{d.side_thickness} mm" onChange={(side_thickness) => drawers({ side_thickness })} />
    <CastleSlider label="Fondo" min={3} max={12} value={d.bottom_thickness} display="{d.bottom_thickness} mm" onChange={(bottom_thickness) => drawers({ bottom_thickness })} />
    <CastleSlider label="Aria per lato" min={0.5} max={6} step={0.5} value={d.side_gap} display="{d.side_gap} mm" onChange={(side_gap) => drawers({ side_gap })} />
    <CastleSlider label="Gioco del giunto" min={0} max={1} step={0.05} value={d.clearance} display="{d.clearance} mm" onChange={(clearance) => drawers({ clearance })} />
  </details>
{/if}

{#if features.includes('lip')}
  <CastleSlider label="Frontalino (trattiene la terra)" min={0} max={Math.min(400, module.height)} value={module.lip_height} display={module.lip_height ? `${module.lip_height} mm` : 'nessuno'} onChange={(lip_height) => onChange({ lip_height })} />
  {#if module.lip_height}
    <label class="check"><input type="checkbox" checked={module.lip_vents} onchange={(e) => onChange({ lip_vents: e.currentTarget.checked })} /> Fori di aerazione nel frontalino</label>
  {/if}
{/if}

{#if features.includes('tub')}
  <label class="check"><input type="checkbox" checked={!!module.tub} onchange={(e) => (e.currentTarget.checked ? tub({}) : onChange({ tub: null }))} /> Vaschetta o ciotola estraibile, su guide</label>
  {#if module.tub}
    {@const t = module.tub}
    <div class="ti-shelf">
      <CastleChoice label="Si estrae da" value={t.pull} options={PULLS} showHint={false} onChange={(pull) => tub({ pull })} />
      {#if said}<p class="ti-note" role="status">{said}</p>{/if}
      <CastleChoice label="Guide" value={t.guides ?? 'rim'} options={{ rim: { label: 'Sotto il bordo', hint: 'La vaschetta resta appesa per il bordo: per quelle larghe quasi quanto il vano' }, floor: { label: 'Sul fondo', hint: 'Scorre su due pattini con le sponde: per ciotole piccole, anche senza bordo largo' } }} onChange={(guides) => tub(guides === 'floor' && !t.width && !t.depth ? { guides, width: Math.min(300, Math.round(module.width / 2)), depth: Math.min(200, Math.round(module.depth / 2)), height: Math.min(t.height, 100) } : { guides })} />
      <p class="ti-note">Per vederla uscire usa «Apri cassetti e finestre» sotto l’anteprima.</p>
      <CastleSlider label="Larghezza, bordo compreso" min={0} max={module.width} value={t.width} display={t.width ? `${t.width} mm` : 'la più grande'} onChange={(width) => tub({ width })} />
      <CastleSlider label="Profondità, bordo compreso" min={0} max={module.depth} value={t.depth} display={t.depth ? `${t.depth} mm` : 'la più grande'} onChange={(depth) => tub({ depth })} />
      <CastleSlider label="Altezza" min={40} max={Math.min(800, module.height)} value={t.height} display="{t.height} mm" onChange={(height) => tub({ height })} />
      <details>
        <summary>Bordo e giochi</summary>
        <CastleSlider label="Sporgenza del bordo" min={6} max={60} value={t.rim} display="{t.rim} mm per lato" onChange={(rim) => tub({ rim })} />
        <CastleSlider label="Spessore della plastica" min={1} max={10} step={0.5} value={t.wall} display="{t.wall} mm" onChange={(wall) => tub({ wall })} />
        <CastleSlider label="Aria sotto" min={2} max={200} value={t.lift} display="{t.lift} mm" onChange={(lift) => tub({ lift })} />
        <CastleSlider label="Gioco per lato" min={0.5} max={10} step={0.5} value={t.play} display="{t.play} mm" onChange={(play) => tub({ play })} />
      </details>
    </div>
  {/if}
{/if}

{#if features.includes('low_shelf')}
  <label class="check"><input type="checkbox" checked={module.low_shelf > 0} onchange={(e) => onChange({ low_shelf: e.currentTarget.checked ? Math.min(130, Math.max(60, Math.round(module.height / 3))) : 0 })} /> Ripiano basso fra le gambe</label>
  {#if module.low_shelf}<CastleSlider label="Altezza del ripiano" min={45} max={Math.max(60, module.height - 80)} step={5} value={module.low_shelf} display="{module.low_shelf} mm da terra" onChange={(low_shelf) => onChange({ low_shelf })} />{/if}
{/if}

{#if features.includes('shelves')}
  <div class="ti-head"><b>Piani interni</b><button type="button" class="mini" disabled={module.shelves.length >= 6} onclick={addShelf}>+ Piano</button></div>
  {#each module.shelves as s, i (i)}
    <div class="ti-shelf">
      <div class="ti-head"><b>Piano {i + 1}</b><button type="button" class="mini" aria-label="Togli piano {i + 1}" onclick={() => onChange({ shelves: module.shelves.filter((_, k) => k !== i) })}>✕</button></div>
      <CastleSlider label="Altezza" min={20} max={module.height} value={s.height} display="{s.height} mm" onChange={(height) => shelf(i, { height })} />
      <CastleSlider label="Larghezza" min={0} max={module.width} step={5} value={s.width} display={s.width ? `${s.width} mm` : 'intera'} onChange={(width) => shelf(i, { width })} />
      <CastleSlider label="Profondità" min={0} max={module.depth} step={5} value={s.depth} display={s.depth ? `${s.depth} mm` : 'intera'} onChange={(depth) => shelf(i, { depth })} />
      {#if s.width}<CastleChoice value={s.side} options={{ left: { label: 'A sinistra', hint: '' }, right: { label: 'A destra', hint: '' } }} showHint={false} onChange={(side) => shelf(i, { side })} />{/if}
    </div>
  {/each}
{/if}

{#if features.includes('electronics')}
  <label class="check"><input type="checkbox" checked={el.plate} onchange={(e) => electronics({ plate: e.currentTarget.checked })} /> Piastra forata per le schede</label>
  {#if el.plate}<CastleSlider label="Distanza della piastra dal telaio basso" min={3} max={60} value={el.standoff} display="{el.standoff} mm" onChange={(standoff) => electronics({ standoff })} />{/if}
  <CastleSlider label="Ventole dietro" min={0} max={4} value={el.fans} onChange={(fans) => electronics({ fans })} />
  {#if el.fans}
    <label class="ti-row">Misura ventole<select value={el.fan_size} onchange={(e) => electronics({ fan_size: Number(e.currentTarget.value) as TerrariumElectronics['fan_size'] })}>{#each FANS as f (f)}<option value={f}>{f} mm</option>{/each}</select></label>
  {/if}
  <CastleSlider label="Fori per i cavi dietro" min={0} max={8} value={el.cable_holes} onChange={(cable_holes) => electronics({ cable_holes })} />
  {#if el.cable_holes}<CastleSlider label="Diametro dei fori" min={5} max={60} value={el.cable_diameter} display="{el.cable_diameter} mm" onChange={(cable_diameter) => electronics({ cable_diameter })} />{/if}
  <label class="check"><input type="checkbox" checked={el.vents} onchange={(e) => electronics({ vents: e.currentTarget.checked })} /> Feritoie di aerazione sui fianchi</label>
{/if}

<style>
  .check,
  .ti-row {
    display: flex;
    flex-direction: row;
    gap: 6px;
    align-items: center;
    font-size: 11px;
  }
  .ti-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 11.5px;
  }
  .ti-shelf {
    border: 1px solid #2f4035;
    border-radius: 6px;
    padding: 4px 6px;
  }
  .ti-note {
    margin: 0;
    font-size: 10px;
    color: var(--muted);
  }
  summary {
    font-size: 11px;
    cursor: pointer;
  }
</style>
