<script lang="ts">
  import type { TerrariumDesign } from '$lib/editor/terrariumDesign.svelte';
  import { workshop } from '$lib/editor/workshop.svelte';
  import type { TerrariumCommand } from '$lib/models/terrarium';

  // Cut list, shopping list and notes; a click on a piece opens its drawing with the joints.
  let { design }: { design: TerrariumDesign } = $props();

  let plan = $derived(design.plan!);
  const onOpen = (row: number) => void workshop.show($state.snapshot(design.command) as TerrariumCommand, 'Terrario in costruzione', { row });

  let rows = $derived(plan.cut_list.map((r, index) => ({ ...r, index })));
  let stocks = $derived([...new Set(rows.map((r) => r.stock_label))].map((label) => ({ label, rows: rows.filter((r) => r.stock_label === label) })));
</script>

<div class="tr">
  <div class="tr-head"><b>Distinta di taglio</b><button type="button" class="mini primary" onclick={() => onOpen(0)}>Disegni e giunti…</button></div>
  <p class="tr-hint">Clicca un pezzo per vederne la forma con tutte le misure, giunti compresi.</p>
  {#each stocks as s (s.label)}
    <table>
      <caption>{s.label}</caption>
      <thead><tr><th>N.</th><th>Pezzo</th><th>Materiale</th><th>Misure (mm)</th></tr></thead>
      <tbody>
        {#each s.rows as r (r.index)}<tr onclick={() => onOpen(r.index)}><td>{r.count}</td><td><button type="button" class="tr-piece">{r.name}</button></td><td>{r.material}</td><td>{r.length} × {r.width} × {r.thickness}</td></tr>{/each}
      </tbody>
    </table>
  {/each}
  <p class="tr-hint">Misure del pezzo da cui partire, tenoni compresi.</p>
  {#if plan.hardware.length}
    <b>Da comprare</b>
    <ul>{#each plan.hardware as h (h.name)}<li>{h.count} × {h.name}</li>{/each}</ul>
  {/if}
  {#if plan.notes.length}
    <b>Note</b>
    <ul>{#each plan.notes as n (n)}<li class:warn={n.startsWith('⚠')}>{n}</li>{/each}</ul>
  {/if}
</div>

<style>
  .tr {
    font-size: 11px;
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .tr-head {
    display: flex;
    justify-content: space-between;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-variant-numeric: tabular-nums;
  }
  caption {
    text-align: left;
    color: #9fd8a8;
    padding: 3px 0;
  }
  th,
  td {
    text-align: left;
    padding: 2px 5px;
    border-bottom: 1px solid #2a382e;
  }
  ul {
    margin: 0;
    padding-left: 16px;
  }
  tbody tr {
    cursor: pointer;
  }
  tbody tr:hover {
    background: #26392c;
  }
  .tr-piece {
    padding: 0;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
    text-decoration: underline dotted;
  }
  .warn {
    color: #f4d38d;
  }
  .tr-hint {
    margin: 0;
    color: var(--muted);
    font-size: 10px;
  }
</style>
