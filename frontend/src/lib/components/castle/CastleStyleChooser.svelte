<script lang="ts">
  // Castle style cards (preview colours) and, for bricks, the plain modifier presets.
  // Pure chooser: the caller decides what picking means (draft, restyle, guided path).
  import type { CastleStyle, StoneModifierPreset } from '$lib/models/castle';

  let {
    styles,
    value = null,
    presets = [],
    presetValue = null,
    disabled = false,
    compact = false,
    label = 'Stile',
    onPick,
    onPickPreset
  }: {
    styles: CastleStyle[];
    value?: string | null;
    presets?: StoneModifierPreset[];
    presetValue?: string | null;
    disabled?: boolean;
    compact?: boolean;
    label?: string;
    onPick: (style: CastleStyle) => void;
    onPickPreset?: (presetId: string) => void;
  } = $props();
</script>

<div class="csc" class:compact role="group" aria-label={label}>
  <span class="csc-h">{label}</span>
  {#if !styles.length}
    <p class="csc-empty">Gli stili non sono ancora disponibili sul server.</p>
  {/if}
  <div class="csc-grid">
    {#each styles as s (s.id)}
      <button type="button" class="csc-card" class:on={value === s.id} {disabled} title={s.description} aria-pressed={value === s.id} onclick={() => onPick(s)}>
        <span class="csc-swatch" aria-hidden="true">
          {#each s.preview as c, i (i)}<i style={`background:${c}`}></i>{/each}
        </span>
        <b>{s.label}</b>
        {#if !compact}<small>{s.description}</small>{/if}
      </button>
    {/each}
  </div>
  {#if presets.length && onPickPreset}
    <span class="csc-h">Solo l'effetto delle pietre</span>
    <div class="csc-chips">
      {#each presets as p (p.id)}
        <button type="button" class="mini" class:on={presetValue === p.id} {disabled} title={p.description} aria-pressed={presetValue === p.id} onclick={() => onPickPreset?.(p.id)}>{p.label}</button>
      {/each}
    </div>
  {/if}
</div>

<style>
  .csc {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .csc-h {
    font-size: 11px;
    letter-spacing: 0.5px;
    text-transform: uppercase;
    opacity: 0.8;
  }
  .csc-empty {
    margin: 0;
    font-size: 12px;
    opacity: 0.8;
  }
  .csc-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(130px, 1fr));
    gap: 6px;
  }
  .compact .csc-grid {
    grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
  }
  .csc-card {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 3px;
    text-align: left;
    padding: 6px 8px;
    border-radius: 8px;
    border: 1px solid #8886;
    background: transparent;
    color: inherit;
    cursor: pointer;
  }
  .csc-card.on {
    outline: 2px solid #e6b04f;
    border-color: #e6b04f;
  }
  .csc-card small {
    font-size: 11px;
    opacity: 0.8;
    line-height: 1.25;
  }
  .csc-swatch {
    display: flex;
    width: 100%;
    height: 12px;
    border-radius: 4px;
    overflow: hidden;
  }
  .csc-swatch i {
    flex: 1;
  }
  .csc-chips {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .csc-chips .on {
    outline: 2px solid #e6b04f;
  }
</style>
