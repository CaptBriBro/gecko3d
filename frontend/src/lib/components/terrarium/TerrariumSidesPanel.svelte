<script lang="ts">
  import { TERRARIUM_SIDES, type TerrariumCatalog, type TerrariumHole, type TerrariumModule, type TerrariumPane, type TerrariumSide, type TerrariumSideId } from '$lib/models/terrarium';
  import { editableSides, moduleDef } from '$lib/editor/terrariumPlan';
  import CastleChoice from '../castle/CastleChoice.svelte';
  import CastleSlider from '../castle/CastleSlider.svelte';
  import { optionMap } from './options';

  // Window, door or panel of every side of a module.
  let { catalog, module, onChange }: { catalog: TerrariumCatalog; module: TerrariumModule; onChange: (p: Partial<TerrariumModule>) => void } = $props();

  let sides = $derived(editableSides(catalog, module.kind));
  let picked = $state<TerrariumSideId>('front');
  let side = $derived(sides.includes(picked) ? picked : sides[0]);
  let s = $derived(module.sides[side]);
  let horizontal = $derived(side === 'top' || side === 'bottom');
  let fills = $derived(catalog.fills.filter((f) => !horizontal || f.horizontal));
  let fill = $derived(catalog.fills.find((f) => f.id === s?.fill));
  const has = (f: string) => !!fill?.fields.includes(f);
  let bands = $derived(!horizontal && moduleDef(catalog, module.kind).features.includes('bands'));
  const DOORS = ['door', 'double_door'];

  const PANES: Record<TerrariumPane, { label: string; hint: string }> = {
    glass: { label: 'Vetro', hint: 'Rigido e trasparente, più pesante' },
    acrylic: { label: 'Plexiglas', hint: 'Leggero, si graffia più facilmente' },
    wood: { label: 'Legno', hint: 'Cieca, trattiene meglio il calore' },
    mesh: { label: 'Rete', hint: 'Lascia passare l’aria, solo in ante con telaio' }
  };
  /** sliding panes and frameless leaves cannot be a net */
  let panes = $derived<typeof PANES>(s.fill === 'sliding' || !s.framed ? (Object.fromEntries(Object.entries(PANES).filter(([k]) => k !== 'mesh')) as typeof PANES) : PANES);

  function pickFill(fill: TerrariumSide['fill']) {
    const door = DOORS.includes(fill);
    patch({ fill, ...(door && !DOORS.includes(s.fill) ? { fittings: true } : {}), ...(fill === 'sliding' && s.pane === 'mesh' ? { pane: 'glass' as const } : {}) });
  }

  function patch(p: Partial<TerrariumSide>) {
    onChange({ sides: { ...module.sides, [side]: { ...s, ...p } } });
  }
  const setHole = (i: number, p: Partial<TerrariumHole>) => patch({ holes: s.holes.map((h, k) => (k === i ? { ...h, ...p } : h)) });
  const fillLabel = (id: TerrariumSideId) => catalog.fills.find((f) => f.id === module.sides[id].fill)?.label ?? '';
</script>

{#if s}
  <div class="tw-sides" role="tablist" aria-label="Lato">
    {#each sides as id (id)}
      <button type="button" role="tab" aria-selected={id === side} class:active={id === side} onclick={() => (picked = id)}><b>{TERRARIUM_SIDES[id]}</b><small>{fillLabel(id)}</small></button>
    {/each}
  </div>
  <CastleChoice value={s.fill} options={optionMap(fills)} onChange={(v) => pickFill(v as TerrariumSide['fill'])} />
  {#if has('pane')}
    <CastleChoice label="Lastra" value={s.pane} options={panes} onChange={(pane) => patch({ pane })} />
  {/if}
  {#if has('hinge')}
    <CastleChoice label="Cerniere (guardando da fuori)" value={s.hinge} options={{ left: { label: 'A sinistra', hint: '' }, right: { label: 'A destra', hint: '' } }} showHint={false} onChange={(hinge) => patch({ hinge })} />
  {/if}
  {#if has('framed')}
    <label class="check"><input type="checkbox" checked={s.framed} onchange={(e) => patch({ framed: e.currentTarget.checked, ...(!e.currentTarget.checked && s.pane === 'mesh' ? { pane: 'glass' as const } : {}) })} /> Anta con telaio (senza spunta: solo lastra)</label>
    {#if s.framed}<CastleSlider label="Larghezza telaio anta" min={15} max={80} value={s.leaf_width} display="{s.leaf_width} mm" onChange={(leaf_width) => patch({ leaf_width })} />{/if}
    <CastleSlider label="Aria intorno all’anta" min={0.5} max={8} step={0.5} value={s.gap} display="{s.gap} mm" onChange={(gap) => patch({ gap })} />
    {#if s.framed && has('leaf_panel')}
      <CastleChoice label="Parte bassa dell’anta" value={s.leaf_panel} options={{ none: { label: 'Uguale', hint: 'Una lastra sola' }, ...PANES }} onChange={(leaf_panel) => patch({ leaf_panel })} />
      {#if s.leaf_panel !== 'none'}
        <CastleSlider label="Altezza della parte bassa" min={0} max={Math.max(20, module.height - 150)} step={5} value={s.leaf_panel_height} display={s.leaf_panel_height ? `${s.leaf_panel_height} mm` : 'un terzo'} onChange={(leaf_panel_height) => patch({ leaf_panel_height })} />
      {/if}
    {/if}
    <label class="check"><input type="checkbox" checked={s.fittings} onchange={(e) => patch({ fittings: e.currentTarget.checked })} /> Mostra cerniere e pomello</label>
  {/if}
  {#if has('slats')}
    <CastleSlider label="Larghezza delle doghe" min={15} max={150} value={s.slat_width} display="{s.slat_width} mm" onChange={(slat_width) => patch({ slat_width })} />
    <CastleSlider label="Spazio minimo fra le doghe" min={3} max={100} value={s.slat_gap} display="{s.slat_gap} mm" onChange={(slat_gap) => patch({ slat_gap })} />
  {/if}
  {#if has('thickness')}
    <CastleSlider label="Spessore" min={0} max={25} step={0.5} value={s.thickness} display={s.thickness ? `${s.thickness} mm` : 'automatico'} onChange={(thickness) => patch({ thickness })} />
  {/if}
  {#if has('holes')}
    <div class="tw-holes">
      <span>Fori nel pannello</span>
      <button type="button" class="mini" disabled={s.holes.length >= 8} onclick={() => patch({ holes: [...s.holes, { shape: 'round', x: 0, y: 0, width: 30, height: 30 }] })}>+ Foro</button>
    </div>
    {#each s.holes as h, i (i)}
      <div class="tw-hole">
        <label>Forma<select value={h.shape} onchange={(e) => setHole(i, { shape: e.currentTarget.value as TerrariumHole['shape'] })}><option value="round">Tondo</option><option value="rect">Rettangolo</option></select></label>
        {#each [['x', 'Da centro ↔'], ['y', horizontal ? 'Da centro ↕ (prof.)' : 'Da centro ↕'], ['width', h.shape === 'round' ? 'Diametro' : 'Larghezza'], ...(h.shape === 'rect' ? [['height', 'Altezza']] : [])] as [k, label] (k)}
          <label>{label}<input type="number" value={h[k as 'x']} onchange={(e) => Number.isFinite(e.currentTarget.valueAsNumber) && setHole(i, { [k]: e.currentTarget.valueAsNumber })} /></label>
        {/each}
        <button type="button" class="mini" aria-label="Togli foro" onclick={() => patch({ holes: s.holes.filter((_, k) => k !== i) })}>✕</button>
      </div>
    {/each}
  {/if}
  {#if bands}
    <CastleChoice label="Fascia fissa su questo lato" value={s.band} options={{ none: { label: 'Nessuna', hint: '' }, above: { label: 'Sopra', hint: '' }, below: { label: 'Sotto', hint: '' } }} showHint={false} onChange={(band) => patch({ band })} />
    {#if s.band !== 'none'}
      <CastleChoice label="Fascia in" value={s.band_fill} options={{ ...PANES, mesh: { label: 'Rete', hint: 'Lascia passare l’aria' }, wood: { label: 'Legno', hint: 'Cieca' }, open: { label: 'Vuota', hint: 'Passaggio libero' } }} onChange={(band_fill) => patch({ band_fill })} />
      <CastleSlider label="Altezza della fascia" min={20} max={Math.max(40, Math.round(module.height / 2))} step={5} value={s.band_height} display="{s.band_height} mm" onChange={(band_height) => patch({ band_height })} />
    {/if}
  {/if}
{/if}

<style>
  .tw-sides {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 3px;
  }
  .tw-sides button {
    display: flex;
    flex-direction: column;
    align-items: center;
    font-size: 11px;
    padding: 4px;
  }
  .tw-sides small {
    font-size: 9.5px;
    color: var(--muted);
  }
  .tw-sides .active {
    border-color: #7fd18c;
    background: #203526;
  }
  .tw-holes,
  .tw-hole {
    display: flex;
    flex-wrap: wrap;
    gap: 5px;
    align-items: end;
    font-size: 11px;
  }
  .tw-hole label {
    font-size: 10px;
  }
  .tw-hole input {
    width: 70px;
  }
  .check {
    display: flex;
    flex-direction: row;
    gap: 6px;
    align-items: center;
    font-size: 11px;
  }
</style>
