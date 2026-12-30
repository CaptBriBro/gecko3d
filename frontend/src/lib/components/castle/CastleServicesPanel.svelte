<script lang="ts">
  import {
    BATTERY_META,
    LIGHTS_META,
    SERVICES_LIMITS,
    STAIRS_META,
    type CastleBattery,
    type CastleLights,
    type CastleServices,
    type CastleStairs
  } from '$lib/models/castle';
  import { formatMm } from '$lib/editor/castlePlan';
  import CastleChoice from './CastleChoice.svelte';
  import CastleIcon, { type CastleIconName } from './CastleIcon.svelte';
  import CastleSlider from './CastleSlider.svelte';

  // "Interni e impianti": hollow interiors, floors and stairs, LED seats, cable
  // channels, water tubing and an electronics bay routed through the structures.
  let {
    services,
    scope = 'structure',
    onChange
  }: {
    services: CastleServices;
    /** 'layout' applies to every structure of the castle */
    scope?: 'structure' | 'layout';
    onChange: (patch: Partial<CastleServices>) => void;
  } = $props();

  type Section = 'interior' | 'lights' | 'cables' | 'water' | 'electronics';
  const SECTIONS: { id: Section; label: string; icon: CastleIconName }[] = [
    { id: 'interior', label: 'Interni', icon: 'home' },
    { id: 'lights', label: 'Luci', icon: 'lantern' },
    { id: 'cables', label: 'Cavi', icon: 'cable' },
    { id: 'water', label: 'Acqua', icon: 'water' },
    { id: 'electronics', label: 'Elettronica', icon: 'chip' }
  ];
  let section = $state<Section>('interior');

  let active = $derived<Record<Section, boolean>>({
    interior: services.interior || services.floors > 0 || services.stairs !== 'none' || services.roof_access,
    lights: services.lights !== 'none' || services.light_pipes,
    cables: services.cable_shaft || services.raceway,
    water: services.water,
    electronics: services.electronics_bay || services.battery !== 'none' || services.usb_port
  });
  let needsCables = $derived(services.lights !== 'none' && !services.cable_shaft && !services.raceway);
  const L = SERVICES_LIMITS;

  function setBay(i: 0 | 1 | 2, v: number) {
    const next = [...services.bay_size] as [number, number, number];
    next[i] = v;
    onChange({ bay_size: next });
  }
</script>

<div class="csv">
  <p class="csv-intro">
    {scope === 'layout' ? 'Valgono per tutte le strutture del castello.' : 'Valgono per questa struttura.'} I passaggi per cavi e tubi si trovano sempre negli stessi
    punti dei giunti, così proseguono da un muro alla torre successiva.
  </p>
  <div class="csv-tabs" role="tablist" aria-label="Impianti">
    {#each SECTIONS as s (s.id)}
      <button type="button" role="tab" aria-selected={section === s.id} class:active={section === s.id} onclick={() => (section = s.id)}>
        <CastleIcon name={s.icon} size={15} />
        <span>{s.label}</span>
        {#if active[s.id]}<i class="csv-dot" aria-label="attivo"></i>{/if}
      </button>
    {/each}
  </div>

  <div class="csv-body">
    {#if section === 'interior'}
      <label class="check"><input type="checkbox" checked={services.interior} onchange={(e) => onChange({ interior: e.currentTarget.checked })} /> Interno cavo (stanze vuote invece del pieno)</label>
      <small class="csv-hint">Serve per luci, piani e scale; usa meno filamento ma le pareti restano sottili quanto lo spessore del muro.</small>
      <CastleSlider label="Piani interni" value={services.floors} {...L.floors} disabled={!services.interior} display={services.floors ? `${services.floors} ${services.floors === 1 ? 'piano' : 'piani'}` : 'nessuno'} hint="Solai rimovibili appoggiati su piccole mensole" onChange={(v) => onChange({ floors: v })} />
      <CastleChoice label="Scale" value={services.stairs} options={STAIRS_META} onChange={(v: CastleStairs) => onChange({ stairs: v })} />
      <label class="check"><input type="checkbox" checked={services.roof_access} onchange={(e) => onChange({ roof_access: e.currentTarget.checked })} /> Tetto o botola rimovibile (per mettere le mani dentro)</label>
    {:else if section === 'lights'}
      <CastleChoice label="Dove mettere le luci" value={services.lights} options={LIGHTS_META} onChange={(v: CastleLights) => onChange({ lights: v })} />
      <CastleSlider label="Diametro dei LED" value={services.led_diameter} {...L.led_diameter} disabled={services.lights === 'none'} display={formatMm(services.led_diameter)} hint="I LED comuni sono da 3 o 5 mm: il gioco per infilarli viene aggiunto da solo" onChange={(v) => onChange({ led_diameter: v })} />
      <label class="check"><input type="checkbox" checked={services.light_pipes} onchange={(e) => onChange({ light_pipes: e.currentTarget.checked })} /> Canalini per fibra ottica (finestre luminose senza LED dentro)</label>
      {#if needsCables}
        <p class="csv-warn">Le luci hanno bisogno di fili: attiva anche il pozzo o la canalina nella scheda «Cavi».</p>
      {/if}
    {:else if section === 'cables'}
      <label class="check"><input type="checkbox" checked={services.cable_shaft} onchange={(e) => onChange({ cable_shaft: e.currentTarget.checked })} /> Pozzo verticale per cavi (nel cuore delle torri e dei muri)</label>
      <label class="check"><input type="checkbox" checked={services.raceway} onchange={(e) => onChange({ raceway: e.currentTarget.checked })} /> Canalina orizzontale attraverso i muri e i giunti</label>
      <CastleSlider label="Diametro del fascio di cavi" value={services.cable_diameter} {...L.cable_diameter} display={formatMm(services.cable_diameter, 1)} hint="Il diametro del fascio di cavi più grosso che deve passare: 3–4 mm per due fili di LED, 6 mm per un cavetto USB" onChange={(v) => onChange({ cable_diameter: v })} />
      <CastleSlider label="Raggio minimo di curvatura" value={services.min_bend_radius} {...L.min_bend_radius} display={formatMm(services.min_bend_radius)} hint="Quanto può piegarsi il cavo senza danneggiarsi: inserisci il valore del tuo cavo (non lo indoviniamo dal diametro)" onChange={(v) => onChange({ min_bend_radius: v })} />
    {:else if section === 'water'}
      <label class="check"><input type="checkbox" checked={services.water} onchange={(e) => onChange({ water: e.currentTarget.checked })} /> Passaggio per un tubo d’acqua (fontane, cascate, alimentazione del fossato)</label>
      <CastleSlider label="Diametro esterno del tubo" value={services.tube_diameter} {...L.tube_diameter} disabled={!services.water} display={formatMm(services.tube_diameter, 1)} hint="Misura il tubo in silicone della tua pompetta: di solito 6 o 8 mm" onChange={(v) => onChange({ tube_diameter: v })} />
      <small class="csv-hint">Il tubo passa dentro il muro; la tenuta va fatta con il tubo stesso, le pareti stampate non sono garantite impermeabili.</small>
    {:else}
      <label class="check"><input type="checkbox" checked={services.electronics_bay} onchange={(e) => onChange({ electronics_bay: e.currentTarget.checked })} /> Vano estraibile per una schedina (es. controllo luci)</label>
      {#if services.electronics_bay}
        <div class="csv-bay">
          <span>Ingombro della scheda (L × P × A)</span>
          <div>
            {#each ['Larghezza', 'Profondità', 'Altezza'] as lab, i (lab)}
              <label>
                {lab}
                <input type="number" min={L.bay.min} max={L.bay.max} step={L.bay.step} value={services.bay_size[i]} onchange={(e) => {
                  const n = e.currentTarget.valueAsNumber;
                  if (Number.isFinite(n) && n >= L.bay.min && n <= L.bay.max) setBay(i as 0 | 1 | 2, n);
                  else e.currentTarget.value = String(services.bay_size[i]);
                }} />
              </label>
            {/each}
          </div>
          <small class="csv-hint">Misura la tua scheda con un calibro, componenti compresi: non indoviniamo le misure di nessun modello.</small>
        </div>
      {/if}
      <CastleChoice label="Batteria" value={services.battery} options={BATTERY_META} onChange={(v: CastleBattery) => onChange({ battery: v })} />
      <label class="check"><input type="checkbox" checked={services.usb_port} onchange={(e) => onChange({ usb_port: e.currentTarget.checked })} /> Apertura per una presa USB alla base</label>
      <small class="csv-hint">Il castello prevede solo gli spazi: collegamenti elettrici, protezioni e ricarica restano da progettare e verificare.</small>
    {/if}
  </div>
</div>

<style>
  .csv {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .csv-intro {
    margin: 0;
    font-size: 10px;
    color: var(--c-muted, #a8957a);
    line-height: 1.4;
  }
  .csv-tabs {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 3px;
  }
  .csv-tabs button {
    position: relative;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 1px;
    padding: 5px 2px;
    font-size: 9.5px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: #e3d2b2;
  }
  .csv-tabs button.active {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 18%, #2a2119);
    color: #fff3dc;
  }
  .csv-dot {
    position: absolute;
    top: 3px;
    right: 4px;
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--c-glow, #ffc861);
    box-shadow: 0 0 6px var(--c-glow, #ffc861);
  }
  .csv-body {
    padding: 4px 8px 6px;
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 7px;
    background: var(--c-panel, #221b14);
  }
  .csv-body label.check {
    color: #f0e0c2;
  }
  .csv-hint {
    display: block;
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
    line-height: 1.35;
  }
  .csv-warn {
    margin: 4px 0;
    font-size: 10.5px;
    color: #ffd6a0;
    background: #3a2414;
    border: 1px solid #b0643a;
    padding: 5px 8px;
    border-radius: 6px;
  }
  .csv-bay > span {
    font-size: 11px;
    color: var(--c-text-dim, #c9b79a);
  }
  .csv-bay > div {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 5px;
  }
  .csv-bay label {
    margin: 3px 0;
  }
</style>
