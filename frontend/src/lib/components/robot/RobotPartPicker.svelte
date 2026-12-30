<script lang="ts">
  import type { RealPart, RobotCatalog } from '$lib/models/robot';
  import { findPart, withMeasure } from '$lib/editor/robotPlan';

  // One real part: which model, and the measures taken with a caliper.
  let { catalog, label, kinds, part, onChange, onRemove }: {
    catalog: RobotCatalog; label: string; kinds: string[]; part: RealPart; onChange: (p: RealPart) => void; onRemove?: () => void;
  } = $props();
  let real = $derived(findPart(catalog, part.model));
  let changed = $derived(Object.keys(part.measures).length);
</script>

<div class="rp">
  <div class="row">
    <label>{label}
      <select value={part.model} onchange={(e) => onChange({ model: e.currentTarget.value, measures: {} })}>
        {#each catalog.parts.filter((p) => kinds.includes(p.kind)) as p (p.id)}<option value={p.id}>{p.label}</option>{/each}
      </select>
    </label>
    {#if onRemove}<button type="button" class="mini" aria-label="Togli {real?.label}" onclick={onRemove}>✕</button>{/if}
  </div>
  {#if real}
    {#if real.hint}<small>{real.hint}</small>{/if}
    <details>
      <summary>Misure{changed ? ` (${changed} tue)` : ''}</summary>
      <p class="muted">Il pezzo stampato si adatta a questi numeri. Con <b>*</b> le misure usuali, non lette da una scheda tecnica: controllale con il calibro.</p>
      <div class="grid">
        {#each Object.entries(real.measures) as [key, base] (key)}
          <label class:mine={key in part.measures}>{catalog.fields[key] ?? key}{real.nominal.includes(key) ? ' *' : ''}
            <input type="number" min="0" max="400" step="0.1" value={part.measures[key] ?? base} onchange={(e) => onChange(withMeasure(catalog, part, key, e.currentTarget.valueAsNumber))} />
          </label>
        {/each}
      </div>
      {#if changed}<button type="button" class="mini" onclick={() => onChange({ model: part.model, measures: {} })}>Torna alle misure del catalogo</button>{/if}
      {#each real.sources as s, i (s)}<a href={s} target="_blank" rel="noreferrer">Fonte {i + 1}</a>{' '}{/each}
    </details>
  {/if}
</div>

<style>
  .rp { border: 1px solid #3a4658; border-radius: 8px; padding: 7px; display: flex; flex-direction: column; gap: 4px; }
  .row { display: flex; gap: 6px; align-items: end; }
  .row label { flex: 1; }
  .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; align-items: end; margin: 6px 0; }
  .grid label { font-size: 11px; }
  .mine { color: #ffd08a; }
  summary { cursor: pointer; font-size: 11.5px; }
  a { font-size: 11px; }
  p { margin: 4px 0; font-size: 11px; }
</style>
