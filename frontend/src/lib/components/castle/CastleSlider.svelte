<script lang="ts">
  // Range + number input with a readable value text (e.g. "16 corsi · 96 mm").
  let {
    label,
    value,
    min,
    max,
    step = 1,
    display = '',
    hint = '',
    disabled = false,
    onChange
  }: {
    label: string;
    value: number;
    min: number;
    max: number;
    step?: number;
    /** Text shown at the right of the label (default: the value). */
    display?: string;
    hint?: string;
    disabled?: boolean;
    onChange: (v: number) => void;
  } = $props();

  function commit(raw: number) {
    if (!Number.isFinite(raw)) return;
    const clamped = Math.min(max, Math.max(min, raw));
    const decimals = String(step).split('.')[1]?.length ?? 0;
    onChange(Number((Math.round(clamped / step) * step).toFixed(decimals)));
  }
</script>

<div class="cs" class:disabled>
  <div class="cs-head">
    <span class="cs-label">{label}</span>
    <span class="cs-value">{display || value}</span>
  </div>
  <div class="cs-row">
    <input type="range" aria-label={label} {min} {max} {step} {value} {disabled} oninput={(e) => commit(e.currentTarget.valueAsNumber)} />
    <input
      type="number"
      aria-label="{label} (valore)"
      {min}
      {max}
      {step}
      {value}
      {disabled}
      onchange={(e) => {
        const n = e.currentTarget.valueAsNumber;
        if (Number.isFinite(n)) commit(n);
        else e.currentTarget.value = String(value);
      }}
    />
  </div>
  {#if hint}<small class="cs-hint">{hint}</small>{/if}
</div>

<style>
  .cs {
    display: flex;
    flex-direction: column;
    gap: 2px;
    margin: 5px 0;
  }
  .cs.disabled {
    opacity: 0.5;
  }
  .cs-head {
    display: flex;
    justify-content: space-between;
    gap: 6px;
    font-size: 11px;
    color: var(--c-text-dim, #c9b79a);
  }
  .cs-value {
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 10.5px;
    color: var(--c-stone, #e8d3ac);
    white-space: nowrap;
  }
  .cs-row {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .cs-row input[type='range'] {
    flex: 1;
    padding: 0;
    accent-color: var(--c-gold, #e6b04f);
    background: transparent;
    border: 0;
  }
  .cs-row input[type='number'] {
    width: 64px;
    padding: 4px 5px;
    text-align: right;
  }
  .cs-hint {
    font-size: 10px;
    color: var(--c-muted, #a8957a);
    line-height: 1.35;
  }
</style>
