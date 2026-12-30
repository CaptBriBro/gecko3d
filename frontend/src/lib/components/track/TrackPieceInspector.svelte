<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { TrackPath, TrackPieceDef } from '$lib/models/track';
  import { formatMm, levelsFor, normalizeYaw } from '$lib/editor/trackPlan';
  import TrackLevelStepper from './TrackLevelStepper.svelte';
  import TrackPathEditor from './TrackPathEditor.svelte';
  import TrackPieceGlyph from './TrackPieceGlyph.svelte';

  // Details of one catalogue piece + its editable parameters.
  let {
    piece,
    path,
    heightStep,
    color = '#69c7b2',
    elevation = null,
    title = '',
    onPathChange,
    onElevationChange,
    children
  }: {
    piece: TrackPieceDef;
    path: TrackPath | null | undefined;
    heightStep: number;
    color?: string;
    elevation?: number | null;
    title?: string;
    onPathChange: (path: TrackPath | null) => void;
    onElevationChange?: (mm: number) => void;
    children?: Snippet;
  } = $props();

  let rise = $derived(path ? path.rise : piece.end[2]);
  let endsText = $derived(
    piece.ends.length === 2
      ? `${piece.ends[0] === 'female' ? 'femmina' : piece.ends[0] === 'male' ? 'maschio' : 'chiuso'} → ${piece.ends[1] === 'female' ? 'femmina' : piece.ends[1] === 'male' ? 'maschio' : 'chiuso'}`
      : ''
  );
  let minStart = $derived(Math.max(0, -Math.min(0, rise)));
</script>

<div class="tpi" style="--accent:{color}">
  <div class="tpi-head">
    <div class="tpi-glyph">
      <TrackPieceGlyph points={piece.points} {color} width={116} planHeight={64} sideHeight={24} />
    </div>
    <div class="tpi-info">
      {#if title}<small class="tpi-eyebrow">{title}</small>{/if}
      <b>{piece.label}</b>
      {#if piece.description}<p>{piece.description}</p>{/if}
      <dl>
        <dt>Sviluppo</dt>
        <dd>{formatMm(piece.length)}</dd>
        {#if Math.abs(normalizeYaw(piece.end[3])) > 0.01}
          <dt>Curva</dt>
          <dd>{Math.round(normalizeYaw(piece.end[3]))}°</dd>
        {/if}
        {#if Math.abs(piece.end[2]) > 0.01}
          <dt>Dislivello</dt>
          <dd>{piece.end[2] > 0 ? '+' : ''}{levelsFor(piece.end[2], heightStep)} liv. ({formatMm(piece.end[2])})</dd>
        {/if}
        {#if endsText}
          <dt>Giunti</dt>
          <dd>{endsText}</dd>
        {/if}
      </dl>
    </div>
  </div>

  {#if elevation !== null && onElevationChange && heightStep > 0}
    <TrackLevelStepper
      label="Quota di partenza"
      value={elevation}
      step={heightStep}
      min={Math.ceil(minStart / heightStep - 1e-6) * heightStep}
      max={800}
      hint={`Ogni livello = ${heightStep} mm, l’altezza di una prolunga del sostegno. A quota 0 il pezzo appoggia a terra.`}
      onChange={onElevationChange}
    />
  {/if}

  <TrackPathEditor {path} base={piece.path} {heightStep} onChange={onPathChange} />
  {@render children?.()}
</div>

<style>
  .tpi {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .tpi-head {
    display: flex;
    gap: 10px;
    padding: 8px;
    background: color-mix(in srgb, var(--accent) 8%, #141d27);
    border: 1px solid #2a3b4e;
    border-left: 3px solid var(--accent);
    border-radius: 8px;
  }
  .tpi-glyph {
    flex-shrink: 0;
    background: #0f1720;
    border-radius: 6px;
    padding: 2px;
  }
  .tpi-info {
    display: flex;
    flex-direction: column;
    gap: 2px;
    min-width: 0;
  }
  .tpi-eyebrow {
    font-size: 9px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: #83b2ac;
  }
  .tpi-info b {
    font-size: 12.5px;
  }
  .tpi-info p {
    margin: 0;
    font-size: 10.5px;
    color: #9fb8cf;
    line-height: 1.35;
  }
  dl {
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 1px 8px;
    margin: 4px 0 0;
    font-size: 10px;
  }
  dt {
    color: #7f95ab;
  }
  dd {
    margin: 0;
    color: #d7e6f3;
  }
</style>
