<script lang="ts" generics="T extends string">
  // Segmented choice from a {value: {label, hint}} map; the hint of the active option is shown below.
  let {
    label = '',
    value,
    options,
    showHint = true,
    onChange
  }: {
    label?: string;
    value: T;
    options: Record<T, { label: string; hint: string }>;
    showHint?: boolean;
    onChange: (v: T) => void;
  } = $props();

  let keys = $derived(Object.keys(options) as T[]);
</script>

<div class="cc">
  {#if label}<div class="cc-label">{label}</div>{/if}
  <div class="cc-seg" role="radiogroup" aria-label={label || undefined}>
    {#each keys as k (k)}
      <button type="button" role="radio" aria-checked={value === k} class:active={value === k} title={options[k].hint} onclick={() => onChange(k)}>
        {options[k].label}
      </button>
    {/each}
  </div>
  {#if showHint && options[value]}<small class="cc-hint">{options[value].hint}</small>{/if}
</div>

<style>
  .cc {
    display: flex;
    flex-direction: column;
    gap: 3px;
    margin: 5px 0;
  }
  .cc-label {
    font-size: 11px;
    color: var(--c-text-dim, #c9b79a);
  }
  .cc-seg {
    display: flex;
    flex-wrap: wrap;
    gap: 3px;
  }
  .cc-seg button {
    flex: 1 1 auto;
    padding: 4px 7px;
    font-size: 10.5px;
    border-radius: 5px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: var(--c-text-dim, #d9c7a8);
  }
  .cc-seg button.active {
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 26%, #2a2119);
    border-color: var(--c-gold, #e6b04f);
    color: #fff6e3;
    font-weight: 600;
  }
  .cc-hint {
    font-size: 10px;
    color: var(--c-muted, #a8957a);
    line-height: 1.35;
  }
</style>
