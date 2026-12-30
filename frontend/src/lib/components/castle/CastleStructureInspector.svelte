<script lang="ts">
  import {
    BUILD_META,
    LOOSE_MASONRY,
    CONNECTOR_META,
    ROOF_META,
    STRUCTURE_LIMITS,
    type CastleBuild,
    type CastleCatalogEntry,
    type CastleConnector,
    type CastleRoof,
    type CastleStructureCommand,
    type Masonry
  } from '$lib/models/castle';
  import { formatMm, isDecorEntry, snap, structureDims } from '$lib/editor/castlePlan';
  import TrackLevelStepper from '../track/TrackLevelStepper.svelte';
  import CastleBrickSelector from './CastleBrickSelector.svelte';
  import CastleChoice from './CastleChoice.svelte';
  import CastleFinishPanel from './CastleFinishPanel.svelte';
  import CastleMoatPanel from './CastleMoatPanel.svelte';
  import CastleServicesPanel from './CastleServicesPanel.svelte';
  import CastleSlider from './CastleSlider.svelte';
  import CastleStructureGlyph from './CastleStructureGlyph.svelte';

  // Parameters of one castle structure in grid units (modules / courses) with mm shown.
  // `compact` (inside the castle plan) hides build, services and brick options shared by the layout.
  let {
    command,
    entry,
    masonry,
    compact = false,
    title = '',
    onChange,
    onOpenBrickEditor
  }: {
    command: CastleStructureCommand;
    entry?: CastleCatalogEntry;
    masonry: Masonry;
    compact?: boolean;
    title?: string;
    onChange: (patch: Partial<CastleStructureCommand>) => void;
    onOpenBrickEditor?: () => void;
  } = $props();

  let m = $derived(masonry.module);
  let c = $derived(masonry.course);
  let dims = $derived(structureDims(command.structure, entry));
  let decor = $derived(entry ? isDecorEntry(entry) : /^(decor|habitat)_/.test(command.structure));
  const S = STRUCTURE_LIMITS;

  /** mm limits rounded to the module grid */
  function lim(l: { min: number; max: number }, step: number) {
    return { min: Math.ceil(l.min / step - 1e-6) * step, max: Math.floor(l.max / step + 1e-6) * step };
  }
</script>

<div class="csi">
  <div class="csi-head">
    <CastleStructureGlyph id={command.structure} group={entry?.group ?? ''} size={52} />
    <div>
      <b>{title || entry?.label || command.structure}</b>
      {#if entry?.description}<small>{entry.description}</small>{/if}
    </div>
  </div>

  <h5 class="csi-h">Misure</h5>
  {#if dims.length}
    <TrackLevelStepper label={dims.moat ? 'Lunghezza del tratto' : dims.flat ? 'Lunghezza (campata)' : 'Lunghezza del muro'} value={snap(command.length, m)} step={m} {...lim(S.length, m)} unitOne="modulo" unitMany="moduli" onChange={(v) => onChange({ length: v })} />
  {/if}
  {#if dims.width}
    <TrackLevelStepper label={dims.flat ? 'Larghezza' : 'Lato'} value={snap(command.width, m)} step={m} {...lim(S.width, m)} unitOne="modulo" unitMany="moduli" onChange={(v) => onChange({ width: v })} />
  {/if}
  {#if dims.radius}
    <TrackLevelStepper label="Raggio della torre" value={snap(command.radius, m)} step={m} {...lim(S.radius, m)} unitOne="modulo" unitMany="moduli" hint="Diametro {formatMm(2 * snap(command.radius, m))}" onChange={(v) => onChange({ radius: v })} />
  {/if}
  {#if !dims.moat}
    <TrackLevelStepper label="Altezza" value={command.height * c} step={c} min={S.height.min * c} max={S.height.max * c} unitOne="corso" unitMany="corsi" onChange={(v) => onChange({ height: Math.max(S.height.min, Math.round(v / c)) })} />
  {/if}
  {#if dims.thickness && !decor}
    <TrackLevelStepper label="Spessore del muro" value={command.thickness * m} step={m} min={S.thickness.min * m} max={S.thickness.max * m} unitOne="modulo" unitMany="moduli" onChange={(v) => onChange({ thickness: Math.max(S.thickness.min, Math.round(v / m)) })} />
  {/if}

  {#if dims.moat}
    <h5 class="csi-h">Fossato</h5>
    <CastleMoatPanel moat={command.moat} onChange={(p) => onChange({ moat: { ...command.moat, ...p } })} />
  {:else if dims.kind === 'rock'}
    <small class="hint">Alza il corso o il modulo in «Aspetto della pietra» per strati più grandi.</small>
  {:else if dims.kind === 'low_wall'}
    <h5 class="csi-h">Finiture</h5>
    <CastleFinishPanel {command} kind={dims.kind} tower={false} {onChange} />
  {:else if !decor}
    <h5 class="csi-h">Difese e aperture</h5>
    <div class="csi-checks">
      <label class="check"><input type="checkbox" checked={command.crenellations} onchange={(e) => onChange({ crenellations: e.currentTarget.checked })} /> Merli in cima</label>
      <label class="check"><input type="checkbox" checked={command.walkway} onchange={(e) => onChange({ walkway: e.currentTarget.checked })} /> Camminamento di ronda</label>
      <label class="check"><input type="checkbox" checked={command.machicolations} onchange={(e) => onChange({ machicolations: e.currentTarget.checked })} /> Caditoie (beccatelli sporgenti)</label>
      {#if dims.kind !== 'arch_wall'}
        <label class="check"><input type="checkbox" checked={command.door} onchange={(e) => onChange({ door: e.currentTarget.checked })} /> Porta</label>
      {/if}
    </div>
    {#if dims.kind !== 'arch_wall'}
      <CastleSlider label={dims.tower ? 'Feritoie per torre' : 'Feritoie per lato'} value={command.arrow_slits} {...S.arrow_slits} display={command.arrow_slits ? String(command.arrow_slits) : 'nessuna'} hint="Le strette aperture per gli arcieri" onChange={(v) => onChange({ arrow_slits: v })} />
      <CastleSlider label="Finestre" value={command.windows} {...S.windows} display={command.windows ? String(command.windows) : 'nessuna'} hint="Finestre ad arco: con le luci attive ognuna può avere il suo LED" onChange={(v) => onChange({ windows: v })} />
    {/if}
    {#if dims.tower}
      <CastleChoice label="Tetto" value={command.roof} options={ROOF_META} onChange={(v: CastleRoof) => onChange({ roof: v })} />
    {/if}
    <h5 class="csi-h">Finiture</h5>
    <CastleFinishPanel {command} kind={dims.kind} tower={dims.tower} {onChange} />
  {/if}

  {#if !compact}
    <details class="csi-adv">
      <summary>Interni e impianti</summary>
      <CastleServicesPanel services={command.services} onChange={(p) => onChange({ services: { ...command.services, ...p } })} />
    </details>
    <details class="csi-adv">
      <summary>Come stamparla</summary>
      <CastleChoice label="Costruzione" value={command.build} options={BUILD_META} onChange={(v: CastleBuild) => onChange({ build: v })} />
      {#if command.build === 'bricks' && LOOSE_MASONRY.includes(masonry.style)}
        <small class="hint">A pietre singole i sassi stanno su file regolari. Per averli senza file scegli «{BUILD_META.monolithic.label}» o «{BUILD_META.sections.label}».</small>
      {/if}
      <CastleChoice label="Giunto con le strutture vicine" value={command.connector} options={CONNECTOR_META} onChange={(v: CastleConnector) => onChange({ connector: v })} />
      <small class="hint">Giochi di code di rondine, perni, cerniere e sedi: pannello «Tolleranze».</small>
      <CastleBrickSelector value={command.brick} onChange={(b) => onChange({ brick: b })} onOpenEditor={onOpenBrickEditor} />
    </details>
  {/if}
</div>

<style>
  .csi {
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .csi-head {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 4px 6px;
    border-radius: 8px;
    background: linear-gradient(90deg, #33241a, transparent);
  }
  .csi-head div {
    display: flex;
    flex-direction: column;
    gap: 1px;
    min-width: 0;
  }
  .csi-head b {
    font-size: 12px;
    color: #fff1d8;
  }
  .csi-head small {
    font-size: 10px;
    color: var(--c-muted, #a8957a);
    line-height: 1.3;
  }
  .csi-h {
    margin: 6px 0 0;
    font-size: 9.5px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: var(--c-gold, #e6b04f);
  }
  .csi-checks {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 0 6px;
  }
  .csi-checks label {
    margin: 4px 0;
    color: #f0e0c2;
  }
  .csi-checks input,
  .csi :global(label.check input) {
    accent-color: var(--c-gold, #e6b04f);
  }
  .csi-adv {
    margin-top: 5px;
    padding: 4px 8px;
    background: var(--c-panel, #221b14);
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 6px;
    font-size: 11px;
  }
  .csi-adv summary {
    cursor: pointer;
    color: #e9cf9c;
    font-weight: 600;
  }
  .csi-adv[open] summary {
    margin-bottom: 4px;
  }
</style>
