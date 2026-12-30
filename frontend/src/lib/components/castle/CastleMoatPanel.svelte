<script lang="ts">
  import { MOAT_BANK_META, MOAT_FLOW_META, MOAT_LIMITS, MOAT_SEAL_META, type Moat, type MoatBank, type MoatFlow, type MoatSeal } from '$lib/models/castle';
  import { formatMm } from '$lib/editor/castlePlan';
  import CastleChoice from './CastleChoice.svelte';
  import CastleSlider from './CastleSlider.svelte';

  // Water moat: channel size, banks, joint sealing and pump plumbing.
  // `enabled` (optional) shows the layout toggle "Fossato tutto intorno".
  let {
    moat,
    enabled = undefined,
    onToggle,
    onChange
  }: {
    moat: Moat;
    enabled?: boolean;
    onToggle?: (on: boolean) => void;
    onChange: (patch: Partial<Moat>) => void;
  } = $props();

  let show = $derived(enabled === undefined || enabled);
</script>

<div class="cmo">
  {#if enabled !== undefined}
    <label class="check cmo-toggle">
      <input type="checkbox" checked={enabled} onchange={(e) => onToggle?.(e.currentTarget.checked)} />
      <span><b>Fossato con l’acqua tutto intorno</b><small>Un canale a tenuta che circonda il castello, con il ponte levatoio davanti alla porta.</small></span>
    </label>
  {/if}
  {#if show}
    <div class="cmo-section">
      <svg class="cmo-section-svg" viewBox="0 0 120 44" aria-hidden="true">
        <path d="M4 10h22v30h68V10h22" fill="none" stroke="#a98a58" stroke-width={Math.max(1.5, moat.floor)} />
        <path d="M{26 + moat.floor / 2} {40 - Math.min(26, moat.depth)}h{68 - moat.floor}v{Math.min(26, moat.depth) - moat.floor / 2}h-{68 - moat.floor}z" fill="#5fb3c9" opacity=".8" />
        <text x="60" y="8" text-anchor="middle" font-size="7" fill="#e8d3ac">{formatMm(moat.width)}</text>
      </svg>
      <div class="cmo-dims">
        <CastleSlider label="Larghezza dell’acqua" value={moat.width} {...MOAT_LIMITS.width} display={formatMm(moat.width)} onChange={(v) => onChange({ width: v })} />
        <CastleSlider label="Profondità dell’acqua" value={moat.depth} {...MOAT_LIMITS.depth} display={formatMm(moat.depth)} onChange={(v) => onChange({ depth: v })} />
      </div>
    </div>
    <CastleChoice label="Sponde" value={moat.bank} options={MOAT_BANK_META} onChange={(v: MoatBank) => onChange({ bank: v })} />
    <CastleChoice label="Movimento dell’acqua" value={moat.flow} options={MOAT_FLOW_META} onChange={(v: MoatFlow) => onChange({ flow: v })} />
    {#if moat.flow !== 'still'}
      <CastleSlider label="Diametro esterno del tubo della pompa" value={moat.tube_diameter} {...MOAT_LIMITS.tube_diameter} display={formatMm(moat.tube_diameter, 1)} hint="Misura il tubo in silicone della pompetta (di solito 6 o 8 mm)" onChange={(v) => onChange({ tube_diameter: v })} />
    {/if}
    <details class="cmo-adv">
      <summary>Tenuta dei pezzi</summary>
      <CastleChoice label="Giunte fra i tratti" value={moat.seal} options={MOAT_SEAL_META} onChange={(v: MoatSeal) => onChange({ seal: v })} />
      <CastleSlider label="Spessore di fondo e pareti" value={moat.floor} {...MOAT_LIMITS.floor} display={formatMm(moat.floor, 1)} hint="Almeno 2,4 mm (6 linee da 0,4) per sperare che l’acqua non trasudi; prova sempre con poca acqua prima" onChange={(v) => onChange({ floor: v })} />
      <small class="cmo-note">La tenuta dipende da stampa, materiale e sigillante: la geometria da sola non la garantisce.</small>
    </details>
  {/if}
</div>

<style>
  .cmo {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .cmo-toggle {
    align-items: flex-start;
    padding: 6px 8px;
    border-radius: 8px;
    background: #1d2a2e;
    border: 1px solid #3f7582;
  }
  .cmo-toggle input {
    margin-top: 2px;
    accent-color: #5fb3c9;
  }
  .cmo-toggle span {
    display: flex;
    flex-direction: column;
    gap: 1px;
    color: #e2f3f7;
  }
  .cmo-toggle small {
    font-size: 9.5px;
    color: #9cc3cc;
  }
  .cmo-section {
    display: grid;
    grid-template-columns: 110px 1fr;
    gap: 8px;
    align-items: center;
  }
  .cmo-section-svg {
    width: 110px;
    height: 44px;
  }
  .cmo-adv {
    padding: 4px 8px;
    background: var(--c-panel, #221b14);
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 6px;
    font-size: 11px;
  }
  .cmo-adv summary {
    cursor: pointer;
    color: #e9cf9c;
    font-weight: 600;
  }
  .cmo-note {
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
  }
</style>
