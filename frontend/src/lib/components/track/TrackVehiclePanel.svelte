<script lang="ts">
  import type { TrackFamilyCatalog, TrackVehicleCommand, TrackVehicleDef } from '$lib/models/track';
  import TrackIcon from './TrackIcon.svelte';

  // Lead vehicle + N trailing modules picker, with a schematic of the convoy.
  let {
    family,
    command,
    color,
    onChange
  }: {
    family: TrackFamilyCatalog;
    command: TrackVehicleCommand;
    color: string;
    onChange: (patch: Partial<TrackVehicleCommand>) => void;
  } = $props();

  let leads = $derived(family.vehicles.filter((v) => v.role === 'lead'));
  let modules = $derived(family.vehicles.filter((v) => v.role === 'module'));
  let leadId = $derived(command.style === 'auto' ? (leads[0]?.id ?? '') : command.style);
  let moduleId = $derived(command.module_style === 'auto' ? (modules[0]?.id ?? '') : command.module_style);
  let lead = $derived(leads.find((v) => v.id === leadId));
  let mod = $derived(modules.find((v) => v.id === moduleId));
  let count = $derived(modules.length ? command.modules : 0);

  $effect(() => {
    if (!modules.length && command.modules !== 0) onChange({ modules: 0 });
  });

  function card(v: TrackVehicleDef, active: boolean, pick: () => void) {
    return { v, active, pick };
  }
</script>

<div class="tvp" style="--accent:{color}">
  <svg class="tvp-train" viewBox="0 0 {Math.max(1, count + 1) * 58 + 10} 44" preserveAspectRatio="xMinYMid meet" aria-label="Schema del convoglio">
    <line x1="0" x2="2000" y1="38" y2="38" stroke="#3a4d61" stroke-width="2" />
    <g transform="translate({count * 58 + 6} 0)">
      <path d="M2 12 q0 -6 6 -6 h30 q10 0 14 8 l2 16 h-52 z" fill={color} stroke="#0f1720" />
      <rect x="10" y="10" width="14" height="8" rx="2" fill="#0f1720" fill-opacity=".55" />
      <circle cx="14" cy="33" r="5" fill="#1b2734" stroke="#9fb8cf" />
      <circle cx="42" cy="33" r="5" fill="#1b2734" stroke="#9fb8cf" />
    </g>
    {#each Array(count) as _, i (i)}
      <g transform="translate({(count - 1 - i) * 58 + 6} 0)">
        <rect x="2" y="10" width="50" height="20" rx="4" fill={color} fill-opacity=".55" stroke="#0f1720" />
        <line x1="52" x2="58" y1="24" y2="24" stroke="#9fb8cf" stroke-width="2" />
        <circle cx="13" cy="33" r="5" fill="#1b2734" stroke="#9fb8cf" />
        <circle cx="41" cy="33" r="5" fill="#1b2734" stroke="#9fb8cf" />
      </g>
    {/each}
  </svg>
  <p class="tvp-summary">
    {lead?.label ?? 'Veicolo di testa'}{count ? ` + ${count} × ${mod?.label ?? 'modulo'}` : ''}. Ruote e perni sono pezzi separati da stampare.
  </p>

  <h4>Veicolo di testa</h4>
  {#if leads.length}
    <div class="tvp-grid" role="radiogroup" aria-label="Veicolo di testa">
      {#each leads.map((v) => card(v, v.id === leadId, () => onChange({ style: v.id }))) as c (c.v.id)}
        <button type="button" role="radio" aria-checked={c.active} class="tvp-card" class:active={c.active} onclick={c.pick} title={c.v.description}>
          <TrackIcon name="vehicle" size={18} />
          <b>{c.v.label}</b>
          {#if c.v.description}<small>{c.v.description}</small>{/if}
        </button>
      {/each}
    </div>
  {:else}
    <p class="tvp-empty">Questa famiglia non ha ancora veicoli nel catalogo.</p>
  {/if}

  <h4>Moduli trainati</h4>
  {#if modules.length}
    <div class="tvp-count">
      <button type="button" class="mini" aria-label="Un modulo in meno" disabled={command.modules <= 0} onclick={() => onChange({ modules: command.modules - 1 })}>−</button>
      <b>{command.modules}</b>
      <button type="button" class="mini" aria-label="Un modulo in più" disabled={command.modules >= 8} onclick={() => onChange({ modules: command.modules + 1 })}>+</button>
      <span>{command.modules === 1 ? 'modulo agganciato' : 'moduli agganciati'} (max 8)</span>
    </div>
    {#if command.modules > 0}
      <div class="tvp-grid" role="radiogroup" aria-label="Tipo di modulo">
        {#each modules.map((v) => card(v, v.id === moduleId, () => onChange({ module_style: v.id }))) as c (c.v.id)}
          <button type="button" role="radio" aria-checked={c.active} class="tvp-card" class:active={c.active} onclick={c.pick} title={c.v.description}>
            <b>{c.v.label}</b>
            {#if c.v.description}<small>{c.v.description}</small>{/if}
          </button>
        {/each}
      </div>
    {/if}
  {:else}
    <p class="tvp-empty">Nessun modulo trainato disponibile per questa famiglia.</p>
  {/if}

  <p class="tvp-empty">Assi, ruote, ganci e magneti usano le «Tolleranze» qui sotto (gioco rotante, a pressione, a scatto, sedi).</p>
</div>

<style>
  .tvp {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .tvp-train {
    width: 100%;
    height: 54px;
    background: #0f1720;
    border: 1px solid #2c3e52;
    border-radius: 8px;
    padding: 4px;
  }
  .tvp-summary {
    margin: 0;
    font-size: 10.5px;
    color: #9fb8cf;
  }
  h4 {
    margin: 4px 0 0;
    font-size: 10px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: #83b2ac;
  }
  .tvp-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
    gap: 5px;
  }
  .tvp-card {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    gap: 2px;
    text-align: left;
    padding: 6px 8px;
    background: #141d27;
    border-color: #2a3b4e;
    border-radius: 8px;
  }
  .tvp-card :global(svg) {
    color: var(--accent);
  }
  .tvp-card.active {
    border-color: var(--accent);
    background: color-mix(in srgb, var(--accent) 14%, #141d27);
  }
  .tvp-card b {
    font-size: 11px;
  }
  .tvp-card small {
    font-size: 9.5px;
    line-height: 1.3;
  }
  .tvp-count {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
  }
  .tvp-count .mini {
    width: 28px;
    padding: 4px 0;
    font-weight: 700;
  }
  .tvp-count b {
    min-width: 18px;
    text-align: center;
    font-size: 13px;
  }
  .tvp-count span {
    color: #9fb8cf;
    font-size: 10.5px;
  }
  .tvp-empty {
    margin: 0;
    font-size: 10.5px;
    color: #8296ab;
  }
</style>
