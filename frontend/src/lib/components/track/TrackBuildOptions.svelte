<script lang="ts">
  import { TRACK_CONNECTOR_LABELS, type TrackConnector, type TrackSupportMode } from '$lib/models/track';

  type Patch = Partial<{
    connector: TrackConnector;
    clearance: number;
    ties: boolean;
    supports: boolean;
    support_mode: TrackSupportMode;
    support_span: number | null;
    support_base: number;
  }>;

  // Shared printing options of pieces and circuits: joint style, clearance,
  // sleepers and automatic supports.
  let {
    connector,
    clearance,
    ties,
    supports,
    showSupports = true,
    supportMode = 'full',
    supportSpan = null,
    supportBase = 0,
    heightStep = 0,
    raised = false,
    onChange
  }: {
    connector: TrackConnector;
    clearance: number;
    ties: boolean;
    supports: boolean;
    showSupports?: boolean;
    supportMode?: TrackSupportMode;
    /** max distance between mid-span supports (null = family default) */
    supportSpan?: number | null;
    /** common plinth height of every foot, mm */
    supportBase?: number;
    heightStep?: number;
    /** some of the track is above the floor: warn when supports are off */
    raised?: boolean;
    onChange: (patch: Patch) => void;
  } = $props();

  const CONNECTORS = Object.keys(TRACK_CONNECTOR_LABELS) as TrackConnector[];
</script>

<div class="tbo">
  <div class="tbo-head">Giunto fra i pezzi</div>
  <div class="tbo-connectors" role="radiogroup" aria-label="Tipo di giunto">
    {#each CONNECTORS as c (c)}
      <button type="button" role="radio" aria-checked={connector === c} class:active={connector === c} title={TRACK_CONNECTOR_LABELS[c].hint} onclick={() => onChange({ connector: c })}>
        <svg width="34" height="16" viewBox="0 0 34 16" aria-hidden="true">
          <rect x="1" y="3" width="15" height="10" rx="1.5" fill="#2a3a4c" stroke="#5f7a95" />
          <rect x="18" y="3" width="15" height="10" rx="1.5" fill="#2a3a4c" stroke="#5f7a95" />
          {#if c === 'puzzle'}
            <path d="M16 6.5h1.2a2 2 0 1 1 0 3H16z" fill="#9fd9c8" />
          {:else if c === 'dovetail'}
            <path d="M16 6.5l4-1.8v6.6l-4-1.8z" fill="#9fd9c8" />
          {:else if c === 'peg'}
            <rect x="14" y="5" width="6" height="1.8" rx=".9" fill="#9fd9c8" />
            <rect x="14" y="9.2" width="6" height="1.8" rx=".9" fill="#9fd9c8" />
          {:else}
            <text x="17" y="10.5" text-anchor="middle" font-size="7" fill="#9fd9c8" font-weight="700">A</text>
          {/if}
        </svg>
        <span>{TRACK_CONNECTOR_LABELS[c].label}</span>
      </button>
    {/each}
  </div>
  <p class="tbo-hint">{TRACK_CONNECTOR_LABELS[connector].hint}. Ogni pezzo ha la femmina all’inizio e il maschio alla fine.</p>
  <p class="tbo-hint">I giochi degli incastri (giunti, sostegni, assi…) si impostano nel pannello «Tolleranze».</p>
  <label class="check"><input type="checkbox" checked={ties} onchange={(e) => onChange({ ties: e.currentTarget.checked })} /> Traversine / costole (dove previste)</label>
  {#if showSupports}
    <label class="check"><input type="checkbox" checked={supports} onchange={(e) => onChange({ supports: e.currentTarget.checked })} /> Aggiungi i sostegni sotto le giunzioni sollevate</label>
    {#if !supports && raised}
      <p class="tbo-warn" role="alert">Pista sospesa: attiva i sostegni, altrimenti i tratti sollevati non toccano terra.</p>
    {/if}
    {#if supports}
      <label class="check"><input type="checkbox" checked={supportMode === 'full'} onchange={(e) => onChange({ support_mode: e.currentTarget.checked ? 'full' : 'joints' })} /> Sostegni anche lungo i pezzi inclinati</label>
      {#if supportMode === 'full'}
        <label class="tbo-range">
          <span>Distanza massima fra i sostegni: {supportSpan ? `${supportSpan} mm` : 'automatica'}</span>
          <input type="range" min="0" max="400" step="20" value={supportSpan ?? 0} oninput={(e) => { const v = +e.currentTarget.value; onChange({ support_span: v >= 60 ? v : null }); }} />
        </label>
      {/if}
      <label class="tbo-range">
        <span>Soglia comune dei piedi (base rialzata): {supportBase} mm{heightStep > 0 && supportBase ? ` · ${(supportBase / heightStep).toFixed(1)} livelli` : ''}</span>
        <input type="range" min="0" max="200" step={heightStep > 0 ? heightStep / 2 : 5} value={supportBase} oninput={(e) => onChange({ support_base: +e.currentTarget.value })} />
      </label>
      <p class="tbo-hint">I piedi poggiano sempre a terra (o sulla soglia comune): le quote fuori passo ricevono uno spessore di compensazione esatto.</p>
    {/if}
  {/if}
</div>

<style>
  .tbo {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .tbo-head {
    font-size: 11px;
    color: #aab8ca;
  }
  .tbo-connectors {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 4px;
  }
  .tbo-connectors button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 5px 2px;
    font-size: 10px;
    background: #16202b;
    border-color: #2c3e52;
  }
  .tbo-connectors button.active {
    background: #1f3d37;
    border-color: #4fa991;
    color: #eefbf7;
  }
  .tbo-hint {
    margin: 0;
    font-size: 10px;
    color: #8296ab;
    line-height: 1.35;
  }
  .tbo-warn {
    margin: 0;
    font-size: 10.5px;
    color: #f2c46d;
  }
  .tbo-range {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 10.5px;
    color: #aab8ca;
  }
  .tbo .check {
    font-size: 11px;
    margin: 2px 0;
  }
  .tbo .check input {
    width: auto;
  }
</style>
