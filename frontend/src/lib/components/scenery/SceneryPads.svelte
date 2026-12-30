<script lang="ts">
  import type { SceneryCommand, SceneryPad } from '$lib/models/scenery';
  import { newPad } from '$lib/editor/sceneryFields';
  import CastleSlider from '../castle/CastleSlider.svelte';

  // Flat places on the hill, each with its position, size and height.
  let { command, onChange }: { command: SceneryCommand; onChange: (pads: SceneryPad[]) => void } = $props();
  let pads = $derived(command.hill.pads);
  let w = $derived(Math.round(Number(command.hill.width) / 2));
  let d = $derived(Math.round(Number(command.hill.depth) / 2));
  const put = (i: number, p: Partial<SceneryPad>) => onChange(pads.map((x, k) => (k === i ? { ...x, ...p } : x)));
</script>

{#each pads as p, i (i)}
  <fieldset>
    <legend>Piazzola {i + 1}</legend>
    <div class="row">
      <select aria-label="Forma della piazzola {i + 1}" value={p.shape} onchange={(e) => put(i, { shape: e.currentTarget.value as SceneryPad['shape'] })}><option value="round">Tonda</option><option value="rect">Rettangolare</option></select>
      <button type="button" class="mini" onclick={() => onChange(pads.filter((_, k) => k !== i))}>Togli</button>
    </div>
    <CastleSlider label="Sinistra ↔ destra" min={-w} max={w} value={p.x} display="{p.x} mm" onChange={(x) => put(i, { x })} />
    <CastleSlider label="Davanti ↔ dietro" min={-d} max={d} value={p.y} display="{p.y} mm" onChange={(y) => put(i, { y })} />
    <CastleSlider label={p.shape === 'round' ? 'Diametro' : 'Larghezza'} min={8} max={400} value={p.width} display="{p.width} mm" onChange={(width) => put(i, { width })} />
    {#if p.shape === 'rect'}
      <CastleSlider label="Profondità" min={8} max={400} value={p.depth} display="{p.depth} mm" onChange={(depth) => put(i, { depth })} />
      <CastleSlider label="Rotazione" min={-180} max={180} step={5} value={p.turn} display="{p.turn}°" onChange={(turn) => put(i, { turn })} />
    {/if}
    <CastleSlider label="Altezza" min={0} max={300} value={p.height} display={p.height ? `${p.height} mm` : 'come il terreno'} onChange={(height) => put(i, { height })} />
  </fieldset>
{/each}
{#if pads.length < 6}<button type="button" class="mini" onclick={() => onChange([...pads, newPad(command)])}>+ Aggiungi una piazzola piana</button>{/if}

<style>
  fieldset { border: 1px solid var(--c-border); border-radius: 6px; margin: 6px 0; padding: 4px 8px; }
  legend { font-size: 11px; }
  .row { display: flex; gap: 6px; }
  .row select { flex: 1; }
</style>
