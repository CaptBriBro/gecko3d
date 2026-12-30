<script lang="ts">
  import {
    LAYOUT_LIMITS,
    PLACEMENT_LIMITS,
    defaultStructureCommand,
    type CastleCatalogEntry,
    type CastleLayoutCommand,
    type CastlePlacement,
    type CastleServices,
    type CastleStructureCommand,
    type Moat
  } from '$lib/models/castle';
  import { clamp, formatMm, layoutFromPreset, normalizeAngle, snap, starterLayout, structureFromEntry } from '$lib/editor/castlePlan';
  import TrackIcon from '../track/TrackIcon.svelte';
  import CastleIcon from './CastleIcon.svelte';
  import CastleMoatPanel from './CastleMoatPanel.svelte';
  import CastlePlanView from './CastlePlanView.svelte';
  import CastlePresetPicker from './CastlePresetPicker.svelte';
  import CastleServicesPanel from './CastleServicesPanel.svelte';
  import CastleSlider from './CastleSlider.svelte';
  import CastleStructureCatalog from './CastleStructureCatalog.svelte';
  import CastleStructureInspector from './CastleStructureInspector.svelte';

  // Whole castle: presets, live 2D plan (move / rotate / add / remove structures),
  // per-structure inspector, moat around the castle and shared interiors.
  let {
    command,
    structures,
    presets,
    planHeight = 300,
    onChange
  }: {
    command: CastleLayoutCommand;
    structures: CastleCatalogEntry[];
    presets: CastleCatalogEntry[];
    planHeight?: number;
    onChange: (patch: Partial<CastleLayoutCommand>) => void;
  } = $props();

  let selected = $state(-1);
  let adding = $state(false);
  let m = $derived(command.masonry.module);
  let item = $derived(command.items[selected]);
  let entryOf = $derived(new Map(structures.map((s) => [s.id, s])));
  let fromPreset = $derived(command.preset !== 'custom' && command.preset !== 'quick');
  let presetEntry = $derived(presets.find((p) => p.id === command.preset));

  /** Manual edits turn a preset into a custom layout (the explicit items win). */
  function setItems(items: CastlePlacement[]) {
    onChange({ items, preset: 'custom' });
  }

  function patchItem(i: number, p: Partial<CastlePlacement>) {
    setItems(command.items.map((it, k) => (k === i ? { ...it, ...p } : it)));
  }

  function patchStructure(i: number, p: Partial<CastleStructureCommand>) {
    const it = command.items[i];
    if (!it) return;
    patchItem(i, { structure: { ...it.structure, ...p } });
  }

  function add(entry: CastleCatalogEntry) {
    if (command.items.length >= LAYOUT_LIMITS.items) return;
    const s = structureFromEntry(defaultStructureCommand(entry.id, command.masonry), entry);
    const base = item ?? null;
    const x = base ? snap(base.x + 6 * m, m) : 0;
    const y = base ? snap(base.y, m) : 0;
    setItems([...command.items, { structure: s, x, y, rotation: 0 }]);
    selected = command.items.length;
    adding = false;
  }

  function duplicate(i: number) {
    const it = command.items[i];
    if (!it || command.items.length >= LAYOUT_LIMITS.items) return;
    setItems([...command.items, { ...structuredClone($state.snapshot(it)), x: snap(it.x + 4 * m, m), y: snap(it.y - 4 * m, m) }]);
    selected = command.items.length;
  }

  function remove(i: number) {
    setItems(command.items.filter((_, k) => k !== i));
    selected = -1;
  }

  function pickPreset(p: CastleCatalogEntry) {
    onChange(layoutFromPreset(command, p, structures));
    selected = -1;
  }

  function starter() {
    setItems(starterLayout(structures, command.masonry, command.size));
    selected = -1;
  }
</script>

<div class="cle">
  <h4 class="cle-h">Castelli pronti</h4>
  <CastlePresetPicker {presets} {structures} selected={command.preset} onPick={pickPreset} />

  {#if fromPreset && !command.items.length}
    <div class="cle-preset">
      <CastleIcon name="castle" size={22} />
      <div>
        <b>{presetEntry?.label ?? command.preset}</b>
        <small>{presetEntry?.description || 'Il server costruisce questo castello completo.'} Regola la grandezza, oppure parti da una pianta da modificare.</small>
      </div>
    </div>
    <CastleSlider label="Grandezza del castello" value={command.size} min={LAYOUT_LIMITS.size.min} max={Math.min(LAYOUT_LIMITS.size.max, 800)} step={m * 2} display={`${formatMm(command.size)} di lato`} onChange={(v) => onChange({ size: v })} />
    <button type="button" class="mini" onclick={starter} disabled={!structures.length}>Voglio comporlo io: parti da un castello semplice modificabile</button>
  {:else}
    <div class="cle-bar">
      <button type="button" class="mini primary" aria-expanded={adding} onclick={() => (adding = !adding)} disabled={command.items.length >= LAYOUT_LIMITS.items}>
        <TrackIcon name="plus" size={11} /> Aggiungi struttura
      </button>
      {#if item}
        <button type="button" class="mini" title="Ruota di 90° a sinistra (Shift+R)" onclick={() => patchItem(selected, { rotation: normalizeAngle(item.rotation - 90) })}><CastleIcon name="rotate-left" size={12} /></button>
        <button type="button" class="mini" title="Ruota di 90° a destra (R)" onclick={() => patchItem(selected, { rotation: normalizeAngle(item.rotation + 90) })}><CastleIcon name="rotate-right" size={12} /></button>
        <button type="button" class="mini" title="Duplica" onclick={() => duplicate(selected)}><TrackIcon name="duplicate" size={12} /></button>
        <button type="button" class="mini" title="Elimina (Canc)" onclick={() => remove(selected)}><TrackIcon name="trash" size={12} /></button>
      {/if}
      <span class="cle-count">{command.items.length}/{LAYOUT_LIMITS.items} strutture</span>
      {#if !command.items.length}
        <button type="button" class="mini" onclick={starter} disabled={!structures.length}>Castello semplice</button>
      {/if}
    </div>
    {#if adding}
      <div class="cle-add">
        <CastleStructureCatalog {structures} maxHeight={220} onSelect={add} />
      </div>
    {/if}

    <CastlePlanView
      items={command.items}
      {structures}
      masonry={command.masonry}
      {selected}
      moat={command.moat ? command.moat_settings : null}
      height={planHeight}
      onSelect={(i) => (selected = i)}
      onMove={(i, x, y) => patchItem(i, { x, y })}
      onRotate={(i, deg) => patchItem(i, { rotation: deg })}
      onRemove={remove}
    />
    <p class="cle-help">Trascina una struttura per spostarla sulla griglia · maniglia dorata per ruotarla · R ruota di 90° · Canc la elimina.</p>

    {#if item}
      <div class="cle-item">
        <div class="cle-pose">
          <label>X (mm)<input type="number" step={m} value={item.x} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (Number.isFinite(n)) patchItem(selected, { x: clamp(snap(n, m), PLACEMENT_LIMITS.xy.min, PLACEMENT_LIMITS.xy.max) }); }} /></label>
          <label>Y (mm)<input type="number" step={m} value={item.y} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (Number.isFinite(n)) patchItem(selected, { y: clamp(snap(n, m), PLACEMENT_LIMITS.xy.min, PLACEMENT_LIMITS.xy.max) }); }} /></label>
          <label>Rotazione (°)<input type="number" step="15" value={item.rotation} onchange={(e) => { const n = e.currentTarget.valueAsNumber; if (Number.isFinite(n)) patchItem(selected, { rotation: normalizeAngle(n) }); }} /></label>
        </div>
        <CastleStructureInspector command={item.structure} entry={entryOf.get(item.structure.structure)} masonry={command.masonry} compact onChange={(p) => patchStructure(selected, p)} />
      </div>
    {:else if command.items.length}
      <p class="cle-hint">Clicca una struttura nella pianta per cambiarne misure, merli, finestre e tetto.</p>
    {/if}
  {/if}

  <CastleMoatPanel moat={command.moat_settings} enabled={command.moat} onToggle={(on) => onChange({ moat: on })} onChange={(p: Partial<Moat>) => onChange({ moat_settings: { ...command.moat_settings, ...p } })} />

  <details class="cle-adv">
    <summary>Interni e impianti di tutto il castello</summary>
    <CastleServicesPanel services={command.services} scope="layout" onChange={(p: Partial<CastleServices>) => onChange({ services: { ...command.services, ...p } })} />
  </details>
</div>

<style>
  .cle {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .cle-h {
    margin: 2px 0 0;
    font-size: 10px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: var(--c-gold, #e6b04f);
  }
  .cle-preset {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 6px 9px;
    border-radius: 8px;
    background: #2a2016;
    border: 1px solid #8a6a3a;
    color: var(--c-gold, #e6b04f);
  }
  .cle-preset div {
    display: flex;
    flex-direction: column;
    gap: 1px;
    color: #f3e3c4;
    font-size: 11px;
  }
  .cle-preset small {
    font-size: 9.5px;
    color: var(--c-muted, #a8957a);
  }
  .cle-bar {
    display: flex;
    align-items: center;
    gap: 3px;
    flex-wrap: wrap;
  }
  .cle-bar .primary {
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .cle-count {
    margin-left: auto;
    font-size: 10px;
    color: var(--c-muted, #a8957a);
  }
  .cle-add {
    padding: 6px;
    border: 1px solid #8a6a3a;
    border-radius: 8px;
    background: #211910;
  }
  .cle-help,
  .cle-hint {
    margin: 0;
    font-size: 10px;
    color: var(--c-muted, #a8957a);
  }
  .cle-item {
    padding: 6px 8px;
    border: 1px solid #6b4f2c;
    border-radius: 8px;
    background: var(--c-panel, #221b14);
  }
  .cle-pose {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 5px;
  }
  .cle-pose label {
    margin: 2px 0;
  }
  .cle-pose input {
    padding: 4px 6px;
  }
  .cle-adv {
    padding: 4px 8px;
    background: var(--c-panel, #221b14);
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 6px;
    font-size: 11px;
  }
  .cle-adv summary {
    cursor: pointer;
    color: #e9cf9c;
    font-weight: 600;
  }
</style>
