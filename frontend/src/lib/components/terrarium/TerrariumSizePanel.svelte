<script lang="ts">
  import type { TerrariumDesign } from '$lib/editor/terrariumDesign.svelte';
  import type { TerrariumFrame, TerrariumModule } from '$lib/models/terrarium';
  import { alignSizes, moduleName, possibleSupports, setSupport } from '$lib/editor/terrariumPlan';
  import CastleChoice from '../castle/CastleChoice.svelte';
  import CastleSlider from '../castle/CastleSlider.svelte';
  import TerrariumFramePanel from './TerrariumFramePanel.svelte';

  // Name, size and place of the chosen module.
  let { design, module }: { design: TerrariumDesign; module: TerrariumModule } = $props();

  const set = (p: Partial<TerrariumModule>) => design.patchModule(p, module.id);
  let several = $derived((design.command?.modules.length ?? 0) > 1);
</script>

{#if design.catalog && design.command}
  <label class="tz-name">Nome<input maxlength="60" value={module.label} placeholder={moduleName(design.catalog, { ...module, label: '' })} onchange={(e) => set({ label: e.currentTarget.value.trim() })} /></label>
  <CastleSlider label="Larghezza" min={120} max={2500} step={5} value={module.width} display="{module.width} mm" onChange={(width) => set({ width })} />
  <CastleSlider label="Profondità" min={120} max={1500} step={5} value={module.depth} display="{module.depth} mm" onChange={(depth) => set({ depth })} />
  <CastleSlider label="Altezza" min={20} max={2500} step={5} value={module.height} display="{module.height} mm" onChange={(height) => set({ height })} />
  {#if several}
    <button type="button" class="mini" onclick={() => design.setModules(alignSizes(design.modulesSnapshot(), module.id))}>Usa questa larghezza e profondità per tutti</button>
    <label class="tz-name">Appoggia su
      <select value={module.on ?? ''} onchange={(e) => design.setModules(setSupport(design.modulesSnapshot(), module.id, e.currentTarget.value || null))}>
        <option value="">Terra (di fianco agli altri)</option>
        {#each possibleSupports(design.command.modules, module.id) as m (m.id)}<option value={m.id}>{moduleName(design.catalog, m)} ({m.id})</option>{/each}
      </select>
    </label>
  {/if}
  {#if !module.on}
    <CastleChoice label="Piedini" value={module.feet} options={{ none: { label: 'Nessuno', hint: 'I montanti toccano terra' }, levelling: { label: 'Regolabili', hint: 'Compensano un pavimento storto' }, rubber: { label: 'Gomma', hint: 'Non scivolano e non segnano' }, caster: { label: 'Ruote', hint: 'Per spostarlo: scegli quelle con freno' } }} onChange={(feet) => set({ feet, feet_height: 0 })} />
    {#if module.feet !== 'none'}<CastleSlider label="Altezza dei piedini" min={0} max={150} value={module.feet_height} display={module.feet_height ? `${module.feet_height} mm` : 'usuale'} onChange={(feet_height) => set({ feet_height })} />{/if}
  {/if}
  {#if module.on}
    <CastleChoice label="Allineamento" value={module.align_x} options={{ left: { label: 'Sinistra', hint: '' }, center: { label: 'Centro', hint: '' }, right: { label: 'Destra', hint: '' } }} showHint={false} onChange={(align_x) => set({ align_x })} />
    <CastleChoice value={module.align_y} options={{ front: { label: 'Davanti', hint: '' }, center: { label: 'Centro', hint: '' }, back: { label: 'Dietro', hint: '' } }} showHint={false} onChange={(align_y) => set({ align_y })} />
  {/if}
  {#if several}
    <CastleSlider label="Sposta a destra / sinistra" min={-1000} max={1000} step={5} value={module.offset_x} display="{module.offset_x} mm" onChange={(offset_x) => set({ offset_x })} />
    <CastleSlider label="Sposta avanti / indietro" min={-500} max={500} step={5} value={module.offset_y} display="{module.offset_y} mm" onChange={(offset_y) => set({ offset_y })} />
  {/if}
  <label class="check"><input type="checkbox" checked={!!module.frame} onchange={(e) => set({ frame: e.currentTarget.checked ? ($state.snapshot(design.command!.frame) as TerrariumFrame) : null })} /> Telaio diverso per questo pezzo</label>
  {#if module.frame}<TerrariumFramePanel catalog={design.catalog} frame={module.frame} onChange={(frame) => set({ frame })} />{/if}
{/if}

<style>
  .tz-name,
  .check {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 6px;
    font-size: 11px;
  }
  .tz-name input,
  .tz-name select {
    flex: 1;
    min-width: 0;
  }
</style>
