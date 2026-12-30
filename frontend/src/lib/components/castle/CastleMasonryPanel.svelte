<script lang="ts">
  import { INSERT_META, MASONRY_LIMITS, MASONRY_STYLE_META, type Masonry, type MasonryStyle } from '$lib/models/castle';
  import { formatMm } from '$lib/editor/castlePlan';
  import CastleChoice from './CastleChoice.svelte';
  import CastleIcon from './CastleIcon.svelte';
  import CastleSlider from './CastleSlider.svelte';

  // Stone look shared by bricks and structures: style, grid, joints, edges, weathering, seed.
  // `finishes` = walls only: scattered bricks and plaster mean nothing on a single brick.
  let { masonry, finishes = true, onChange }: { masonry: Masonry; finishes?: boolean; onChange: (patch: Partial<Masonry>) => void } = $props();

  const STYLES = Object.keys(MASONRY_STYLE_META) as MasonryStyle[];
  const L = MASONRY_LIMITS;

  function newVariant() {
    let seed = masonry.seed;
    while (seed === masonry.seed) seed = Math.floor(Math.random() * 99_999) + 1;
    onChange({ seed });
  }
</script>

<div class="cmp-panel">
  <div class="cmp-styles" role="radiogroup" aria-label="Stile della muratura">
    {#each STYLES as s (s)}
      <button type="button" role="radio" aria-checked={masonry.style === s} class:active={masonry.style === s} title={MASONRY_STYLE_META[s].hint} onclick={() => onChange({ style: s })}>
        <svg width="40" height="24" viewBox="0 0 40 24" aria-hidden="true">
          <rect width="40" height="24" rx="3" fill="#3a2c1e" />
          {#if s === 'ashlar'}
            <path d="M1 1h18v7H1zM21 1h18v7H21zM1 9h10v7H1zM13 9h18v7H13zM33 9h6v7h-6zM1 17h18v6H1zM21 17h18v6H21z" fill="#d8b77f" />
          {:else if s === 'rubble'}
            <path d="M2 2l9 1 2 7-8 2-3-5zM15 2h9l2 6-6 3-5-4zM28 2l10 1v8l-8-1zM3 14l8-1 4 7-10 2zM17 13l8 1 1 8-9-1zM28 13l9 0 1 9-9-1z" fill="#cfae76" />
          {:else if s === 'brick'}
            <path d="M1 1h12v4H1zM14 1h12v4H14zM27 1h12v4H27zM1 6h5v4H1zM7 6h12v4H7zM20 6h12v4H20zM33 6h6v4h-6zM1 11h12v4H1zM14 11h12v4H14zM27 11h12v4H27zM1 16h5v4H1zM7 16h12v4H7zM20 16h12v4H20zM33 16h6v4h-6z" fill="#c9805a" />
          {:else if s === 'rusticated'}
            <rect x="2" y="2" width="17" height="9" rx="3" fill="#e0c28d" stroke="#8a6a3a" />
            <rect x="21" y="2" width="17" height="9" rx="3" fill="#d8b77f" stroke="#8a6a3a" />
            <rect x="2" y="13" width="10" height="9" rx="3" fill="#d8b77f" stroke="#8a6a3a" />
            <rect x="14" y="13" width="17" height="9" rx="3" fill="#e0c28d" stroke="#8a6a3a" />
            <rect x="33" y="13" width="5" height="9" rx="2" fill="#d8b77f" stroke="#8a6a3a" />
          {:else if s === 'fieldstone'}
            <path d="M3 5q1-4 6-3t4 5-5 4-5-6zM15 4q4-4 8-1t0 6-7 0-1-5zM27 2q6-2 10 1t0 6-8 0-2-7zM2 16q2-4 7-2t2 7-8 1-1-6zM13 13q5-3 9 0t1 7-8 2-2-9zM26 13q4-3 8-1t4 6-6 4-7-3 1-6z" fill="#cdb288" />
          {:else if s === 'worn'}
            <path d="M1 2l11-1 1 6-6 2-6-1zM15 1l12 1 1 6-7 1-7-2zM30 2l9 0v7l-8-1zM1 11l7 0 2 5-3 2-6-1zM11 10l12 1 1 6-8 1-6-2zM26 11l13 0v6l-12 1zM1 20l11-1 2 4H1zM16 20l10-1 2 4H15zM30 20l9-1v4h-9z" fill="#d9cfb8" />
          {:else if s === 'drystone'}
            <path d="M1 1h15l2 3-3 1H1zM20 1h19v3l-17 1zM1 7l10-1 3 3-2 1H1zM16 6l14 1 1 3H17zM33 7h6v3h-5zM1 12h17l1 3H1zM22 12l17 0v3l-15 1zM1 18l8-1 2 3-2 2H1zM13 18h13l2 4H14zM30 18l9-1v5h-8z" fill="#bfae90" />
          {:else}
            <rect x="1" y="1" width="38" height="22" rx="2" fill="#dcc496" />
            <path d="M1 12h38M20 1v11M10 12v11M30 12v11" stroke="#b39461" stroke-width=".6" />
          {/if}
        </svg>
        <span>{MASONRY_STYLE_META[s].label}</span>
      </button>
    {/each}
  </div>
  <small class="cmp-hint">{MASONRY_STYLE_META[masonry.style].hint}</small>

  <div class="cmp-seed">
    <div>
      <b>Variante n° {masonry.seed}</b>
      <small>Stesso numero = stesse pietre. Cambialo per una disposizione diversa.</small>
    </div>
    <button type="button" class="cmp-dice" onclick={newVariant} title="Genera una nuova disposizione casuale delle pietre">
      <CastleIcon name="dice" size={18} />
      Nuova variante
    </button>
  </div>

  <CastleSlider label="Irregolarità della pietra" value={masonry.roughness} {...L.roughness} display={masonry.roughness < 0.2 ? 'tagliata pulita' : masonry.roughness > 0.7 ? 'molto consumata' : 'naturale'} hint="0 = pietra appena tagliata, 1 = pietra antica e consumata" onChange={(v) => onChange({ roughness: v })} />
  <CastleSlider label="Varietà di lunghezza" value={masonry.size_variation} {...L.size_variation} display={`${Math.round(masonry.size_variation * 100)}%`} hint="Quanto cambiano le lunghezze delle pietre lungo un corso" onChange={(v) => onChange({ size_variation: v })} />

  {#if finishes}
    {#if masonry.style !== 'smooth'}
      <CastleSlider label="Mattoni e pietre sparse" value={masonry.inserts} {...L.inserts} display={masonry.inserts ? `${Math.round(masonry.inserts * 100)}% delle pietre` : 'nessuna'} hint="Quante pietre del muro sono sostituite" onChange={(v) => onChange({ inserts: v })} />
      {#if masonry.inserts > 0}
        <CastleChoice value={masonry.insert_kind} options={INSERT_META} onChange={(v: Masonry['insert_kind']) => onChange({ insert_kind: v })} />
      {/if}
    {/if}
    {#if masonry.style !== 'smooth'}
      <label class="cmp-check"><input type="checkbox" checked={!!masonry.two_tone} onchange={(e) => onChange({ two_tone: e.currentTarget.checked })} /> Malta e pietre di toni diversi</label>
      {#if masonry.two_tone}<small class="cmp-hint">Malta, pietre e pietre scure diventano pezzi separati: per stamparli a colori serve una stampante a più colori.</small>{/if}
    {/if}
    <CastleSlider label="Intonaco rimasto" value={masonry.plaster} {...L.plaster} display={masonry.plaster <= 0 ? 'senza intonaco' : masonry.plaster >= 1 ? 'intero' : `${Math.round(masonry.plaster * 100)}% del muro`} hint="Dove l’intonaco è caduto si vedono le pietre" onChange={(v) => onChange({ plaster: v })} />
    {#if masonry.plaster > 0}
      <CastleSlider label="Spessore dell’intonaco" value={masonry.plaster_depth} {...L.plaster_depth} display={formatMm(masonry.plaster_depth, 1)} onChange={(v) => onChange({ plaster_depth: v })} />
    {/if}
  {/if}

  <details class="cmp-adv">
    <summary>Griglia, fughe e spigoli</summary>
    <CastleSlider label="Modulo (passo in pianta)" value={masonry.module} {...L.module} display={formatMm(masonry.module, 1)} hint="Lunghezza base di un mattone e passo della griglia: tutte le misure in pianta ne sono multipli" onChange={(v) => onChange({ module: v })} />
    <CastleSlider label="Corso (altezza di una fila)" value={masonry.course} {...L.course} display={formatMm(masonry.course, 1)} hint="Altezza di una fila di pietre: le altezze sono multipli del corso" onChange={(v) => onChange({ course: v })} />
    <CastleSlider label="Larghezza della fuga" value={masonry.joint} {...L.joint} display={formatMm(masonry.joint, 1)} hint="Lo spazio della malta fra le pietre (0 = nessuna fuga)" onChange={(v) => onChange({ joint: v })} />
    <CastleSlider label="Profondità della fuga" value={masonry.joint_depth} {...L.joint_depth} display={formatMm(masonry.joint_depth, 1)} hint="Con l’ugello da 0,4 mm sotto 0,4 mm le fughe si vedono poco" onChange={(v) => onChange({ joint_depth: v })} />
    <CastleSlider label="Smusso degli spigoli" value={masonry.bevel} {...L.bevel} display={formatMm(masonry.bevel, 1)} onChange={(v) => onChange({ bevel: v })} />
    <label class="cmp-seedfield">
      Numero variante (seme)
      <input type="number" min={L.seed.min} max={L.seed.max} step="1" value={masonry.seed} onchange={(e) => {
        const n = Math.round(e.currentTarget.valueAsNumber);
        if (Number.isFinite(n) && n >= L.seed.min && n <= L.seed.max) onChange({ seed: n });
        else e.currentTarget.value = String(masonry.seed);
      }} />
    </label>
  </details>
</div>

<style>
  .cmp-panel {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .cmp-styles {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 4px;
  }
  .cmp-styles button {
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 2px;
    padding: 4px 2px;
    font-size: 9.5px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: #e9d9bc;
    border-radius: 7px;
  }
  .cmp-styles button.active {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 16%, #2a2119);
  }
  .cmp-check {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    color: #e9d9bc;
  }
  .cmp-hint {
    font-size: 10px;
    color: var(--c-muted, #a8957a);
  }
  .cmp-seed {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 8px;
    border-radius: 8px;
    background: #2a1f15;
    border: 1px solid #6b4f2c;
    margin: 3px 0;
  }
  .cmp-seed div {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 1px;
    font-size: 11px;
    color: #f5e5c6;
  }
  .cmp-seed small {
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
  }
  .cmp-dice {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 5px 9px;
    font-size: 11px;
    background: linear-gradient(180deg, #8a3a2a, #6a2a1f);
    border-color: #c46a4a;
    color: #fff1dc;
    white-space: nowrap;
  }
  .cmp-dice:hover {
    background: linear-gradient(180deg, #9c4532, #7a3022);
  }
  .cmp-adv {
    padding: 4px 8px;
    background: var(--c-panel, #221b14);
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 6px;
    font-size: 11px;
  }
  .cmp-adv summary {
    cursor: pointer;
    color: #e9cf9c;
    font-weight: 600;
  }
  .cmp-seedfield input {
    width: 110px;
  }
</style>
