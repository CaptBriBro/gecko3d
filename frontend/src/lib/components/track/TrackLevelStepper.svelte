<script lang="ts">
  import { formatMm, levelsFor } from '$lib/editor/trackPlan';

  // Height expressed in "levels" of the family height step (stackable supports).
  // `value` is in mm and always a multiple of `step`.
  let {
    label,
    value,
    step,
    min = 0,
    max = 800,
    signed = false,
    hint = '',
    unitOne = 'livello',
    unitMany = 'livelli',
    zeroLabel = '',
    onChange
  }: {
    label: string;
    value: number;
    step: number;
    min?: number;
    max?: number;
    signed?: boolean;
    hint?: string;
    /** Unit names (default: track levels); reused by the castle builder for modules/courses. */
    unitOne?: string;
    unitMany?: string;
    zeroLabel?: string;
    onChange: (mm: number) => void;
  } = $props();

  let safeStep = $derived(step > 0 ? step : 1);
  let levels = $derived(levelsFor(value, safeStep));
  let minLevels = $derived(Math.ceil(min / safeStep - 1e-6));
  let maxLevels = $derived(Math.floor(max / safeStep + 1e-6));

  function set(n: number) {
    const clamped = Math.max(minLevels, Math.min(maxLevels, Math.round(n)));
    onChange(Number((clamped * safeStep).toFixed(3)));
  }
</script>

<div class="tls">
  <div class="tls-head">
    <span class="tls-label">{label}</span>
    <span class="tls-mm">{formatMm(value)}</span>
  </div>
  <div class="tls-row">
    <button type="button" class="mini" aria-label="Un {unitOne} in meno" disabled={levels <= minLevels} onclick={() => set(levels - 1)}>−</button>
    <input
      type="number"
      aria-label="{label} in {unitMany}"
      min={minLevels}
      max={maxLevels}
      step="1"
      value={levels}
      onchange={(e) => {
        const n = e.currentTarget.valueAsNumber;
        if (Number.isFinite(n)) set(n);
        else e.currentTarget.value = String(levels);
      }}
    />
    <button type="button" class="mini" aria-label="Un {unitOne} in più" disabled={levels >= maxLevels} onclick={() => set(levels + 1)}>+</button>
    <span class="tls-unit">
      {#if levels === 0}
        {zeroLabel || (signed ? 'in piano' : 'a terra')}
      {:else}
        {signed && levels > 0 ? '+' : ''}{levels} {Math.abs(levels) === 1 ? unitOne : unitMany}
      {/if}
    </span>
  </div>
  {#if hint}<small class="tls-hint">{hint}</small>{/if}
</div>

<style>
  .tls {
    display: flex;
    flex-direction: column;
    gap: 3px;
    margin: 6px 0;
  }
  .tls-head {
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    color: #aab8ca;
  }
  .tls-mm {
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    color: #d7e6f3;
    font-size: 10.5px;
  }
  .tls-row {
    display: flex;
    align-items: center;
    gap: 4px;
  }
  .tls-row input {
    width: 56px;
    text-align: center;
    padding: 5px 4px;
  }
  .tls-row .mini {
    width: 28px;
    padding: 4px 0;
    font-weight: 700;
  }
  .tls-unit {
    font-size: 10.5px;
    color: #9fb8cf;
    margin-left: 4px;
  }
  .tls-hint {
    font-size: 10px;
    color: #8296ab;
    line-height: 1.35;
  }
</style>
