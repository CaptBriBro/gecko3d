<script lang="ts">
  import type { TrackFamilyCatalog, TrackSupportCommand } from '$lib/models/track';
  import TrackLevelStepper from './TrackLevelStepper.svelte';

  const STYLE_LABELS: Record<string, string> = {
    lattice: 'traliccio',
    trestle: 'cavalletto',
    tower: 'torre',
    pillar: 'pilastro'
  };

  // Free-standing stackable support: foot + (levels−1) risers + head with cradle.
  let {
    family,
    command,
    color,
    onChange
  }: {
    family: TrackFamilyCatalog;
    command: TrackSupportCommand;
    color: string;
    onChange: (patch: Partial<TrackSupportCommand>) => void;
  } = $props();

  let step = $derived(family.height_step);
  let styleName = $derived(STYLE_LABELS[family.support_style] ?? family.support_style);
  let total = $derived(command.levels * step);

  // drawing: one block per stacked element, scaled to fit 150 px
  let blocks = $derived.by(() => {
    const n = command.levels;
    const out: { label: string; h: number; kind: 'foot' | 'riser' | 'head' }[] = [];
    out.push({ label: 'testa con culla', h: step / 2, kind: 'head' });
    for (let i = 0; i < n - 1; i++) out.push({ label: `prolunga ${n - 1 - i}`, h: step, kind: 'riser' });
    out.push({ label: 'piede', h: step / 2, kind: 'foot' });
    return out;
  });
  let scale = $derived(Math.min(6, 150 / Math.max(total, 1)));
  let svgH = $derived(total * scale + 30);
</script>

<div class="tsp">
  <p class="tsp-intro">
    I sostegni {styleName ? `a ${styleName}` : ''} si impilano a livelli: <b>ogni livello = {step} mm</b>. Un sostegno da
    <b>{command.levels}</b> livelli è alto {command.levels} × {step} = <b>{total} mm</b> fino al piano del binario.
  </p>
  <div class="tsp-body">
    <svg class="tsp-draw" width="210" height={svgH} viewBox="0 0 210 {svgH}" aria-label="Schema del sostegno impilato">
      <g transform="translate(0 14)">
        {#each blocks as b, i (i)}
          {@const y = blocks.slice(0, i).reduce((s, x) => s + x.h, 0) * scale}
          {@const h = b.h * scale}
          {#if b.kind === 'head'}
            <path d="M28 {y} h10 v{Math.max(2, h * 0.35)} h22 v-{Math.max(2, h * 0.35)} h10 v{h} h-42 z" fill={color} fill-opacity=".75" stroke="#0f1720" stroke-width="1" />
          {:else if b.kind === 'foot'}
            <rect x="20" y={y} width="58" height={h} rx="2" fill={color} fill-opacity=".55" stroke="#0f1720" stroke-width="1" />
          {:else}
            <rect x="32" y={y} width="34" height={h} rx="1.5" fill={color} fill-opacity={0.35 + (i % 2) * 0.1} stroke="#0f1720" stroke-width="1" />
          {/if}
          {#if h >= 9}
            <text x="84" y={y + h / 2 + 3} class="tsp-lbl">{b.label} · {b.h} mm</text>
          {/if}
        {/each}
        <line x1="10" x2="10" y1="0" y2={total * scale} stroke="#9fb8cf" stroke-width="1" />
        <line x1="6" x2="14" y1="0" y2="0" stroke="#9fb8cf" />
        <line x1="6" x2="14" y1={total * scale} y2={total * scale} stroke="#9fb8cf" />
        <line x1="0" x2="210" y1={total * scale} y2={total * scale} stroke="#3a4d61" stroke-dasharray="3 3" />
        <text x="12" y="-4" class="tsp-lbl strong">{total} mm</text>
      </g>
    </svg>
    <div class="tsp-controls">
      <TrackLevelStepper
        label="Altezza del sostegno"
        value={total}
        {step}
        min={step}
        max={30 * step}
        hint="Scegli quanti livelli: il pezzo di binario appoggia nella culla in cima."
        onChange={(mm) => onChange({ levels: Math.max(1, Math.min(30, Math.round(mm / step))) })}
      />
      <p class="tsp-note">Stile: {styleName || 'predefinito della famiglia'}. Ogni elemento ha un tenone sopra e una sede sotto: si stampano separati e si incastrano (gioco: «Impilamento» nelle Tolleranze).</p>
    </div>
  </div>
</div>

<style>
  .tsp {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .tsp-intro {
    margin: 0;
    font-size: 11px;
    line-height: 1.45;
    color: #c4d4e3;
    padding: 7px 9px;
    background: #16202b;
    border: 1px solid #2c3e52;
    border-radius: 7px;
  }
  .tsp-body {
    display: flex;
    gap: 10px;
    align-items: flex-start;
    flex-wrap: wrap;
  }
  .tsp-draw {
    flex-shrink: 0;
    background: #0f1720;
    border: 1px solid #2c3e52;
    border-radius: 8px;
    max-height: 220px;
  }
  .tsp-controls {
    flex: 1;
    min-width: 180px;
  }
  .tsp-lbl {
    font-size: 8.5px;
    fill: #9fb8cf;
  }
  .tsp-lbl.strong {
    font-size: 10px;
    font-weight: 700;
    fill: #e4eef7;
  }
  .tsp-note {
    margin: 4px 0 0;
    font-size: 10px;
    color: #8296ab;
    line-height: 1.35;
  }
</style>
