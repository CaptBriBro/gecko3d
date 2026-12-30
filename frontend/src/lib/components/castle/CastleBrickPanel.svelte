<script lang="ts">
  import {
    BRICK_LIMITS,
    INTERLOCK_META,
    type CastleBrickCommand,
    type CastleBrickSet,
    type CastleCatalogEntry,
    type CastleOptions,
    type CastleInterlock,
    type StoneModifier,
    type StoneModifierDef,
    type StoneModifierPreset
  } from '$lib/models/castle';
  import { formatMm, type Pt2 } from '$lib/editor/castlePlan';
  import TrackLevelStepper from '../track/TrackLevelStepper.svelte';
  import CastleBrickCatalog from './CastleBrickCatalog.svelte';
  import CastleBrickOptions from './CastleBrickOptions.svelte';
  import CastleChoice from './CastleChoice.svelte';
  import CastleIcon from './CastleIcon.svelte';
  import CastleModifierStack from './CastleModifierStack.svelte';
  import CastleOutlineEditor from './CastleOutlineEditor.svelte';
  import CastleSlider from './CastleSlider.svelte';

  // Brick mode controls: catalogue or "Disegna mattone" (outline), grid size,
  // modifier stack, interlock and print fit.
  let {
    brick,
    bricks,
    modifierDefs,
    modifierPresets = [],
    brickSets = [],
    sections = ['shape', 'modifiers', 'print'],
    onChange,
    onPickShape
  }: {
    brick: CastleBrickCommand;
    bricks: CastleCatalogEntry[];
    modifierDefs: StoneModifierDef[];
    modifierPresets?: StoneModifierPreset[];
    brickSets?: CastleBrickSet[];
    /** which parts to show (the guided brick path shows one per step) */
    sections?: ('shape' | 'modifiers' | 'print')[];
    onChange: (patch: Partial<CastleBrickCommand>) => void;
    onPickShape: (entry: CastleCatalogEntry) => void;
  } = $props();

  let module = $derived(brick.masonry.module);
  let course = $derived(brick.masonry.course);
  let designing = $derived(brick.shape === 'custom');
  let entry = $derived(bricks.find((b) => b.id === brick.shape));
  let entryOptions = $derived((entry?.defaults.options ?? {}) as CastleOptions);
  let curved = $derived(typeof entry?.defaults.radius === 'number' || /curv|round|arc|radial|tower/i.test(brick.shape));
  let autoPreset = $derived(modifierPresets.find((p) => p.id === entry?.preset) ?? null);


  function startDesign() {
    const m = module;
    const outline: Pt2[] = brick.outline && brick.outline.length >= 3 ? brick.outline : [[0, 0], [brick.length * m, 0], [brick.length * m, brick.depth * m], [0, brick.depth * m]];
    onChange({ shape: 'custom', outline });
  }

  function intStep(mm: number, unit: number) {
    return Math.max(1, Math.round(mm / unit));
  }
</script>

<div class="cbp">
  {#if sections.includes('shape')}
  <div class="cbp-tabs" role="tablist" aria-label="Da dove parte il mattone">
    <button type="button" role="tab" aria-selected={!designing} class:active={!designing} onclick={() => {
      if (designing && bricks.length) onPickShape(bricks.find((b) => b.id !== 'custom') ?? bricks[0]);
    }} disabled={!bricks.length} title={bricks.length ? 'Scegli un mattone pronto' : 'Il catalogo non è ancora disponibile'}>
      <CastleIcon name="brick" size={15} /> Dal catalogo
    </button>
    <button type="button" role="tab" aria-selected={designing} class:active={designing} onclick={startDesign}>
      <CastleIcon name="pencil" size={15} /> Disegna mattone
    </button>
  </div>

  {#if designing}
    <CastleOutlineEditor
      outline={brick.outline}
      radius={brick.outline_radius ?? 0}
      {module}
      length={brick.length}
      depth={brick.depth}
      shapes={bricks}
      onChange={(p) => onChange(p)}
    />
  {:else}
    <CastleBrickCatalog {bricks} sets={brickSets} selected={brick.shape} onSelect={onPickShape} />
    <TrackLevelStepper label="Lunghezza" value={brick.length * module} step={module} min={module * BRICK_LIMITS.length.min} max={module * BRICK_LIMITS.length.max} unitOne="modulo" unitMany="moduli" onChange={(mm) => onChange({ length: intStep(mm, module) })} />
    <TrackLevelStepper label="Profondità" value={brick.depth * module} step={module} min={module * BRICK_LIMITS.depth.min} max={module * BRICK_LIMITS.depth.max} unitOne="modulo" unitMany="moduli" onChange={(mm) => onChange({ depth: intStep(mm, module) })} />
    {#if curved}
 <CastleSlider label="Raggio esterno della torre" value={brick.radius} min={0} max={Math.min(BRICK_LIMITS.radius.max, 60 * module)} step={module / 2} display={brick.radius ? formatMm(brick.radius, 1) : 'automatico'} hint="Per i mattoni curvi delle torri tonde: deve coincidere con il raggio della torre (0 = automatico)" onChange={(v) => onChange({ radius: v })} />
    {/if}
    <CastleBrickOptions options={brick.options} defaults={entryOptions} onChange={(o) => onChange({ options: o })} />
  {/if}
  <TrackLevelStepper label="Altezza" value={brick.height * course} step={course} min={course * BRICK_LIMITS.height.min} max={course * BRICK_LIMITS.height.max} unitOne="corso" unitMany="corsi" onChange={(mm) => onChange({ height: intStep(mm, course) })} />
  {/if}

  {#if sections.includes('modifiers')}
  {#if sections.length > 1}<h4 class="cbp-h">Effetti realistici</h4>{/if}
   <CastleModifierStack modifiers={brick.modifiers} defs={modifierDefs} presets={modifierPresets} {autoPreset} onChange={(m: StoneModifier[] | null) => onChange({ modifiers: m })} />
  {/if}

  {#if sections.includes('print')}
  <details class="cbp-adv" open={sections.length === 1}>
    <summary>Incastro e stampa</summary>
    <CastleChoice label="Incastro fra i mattoni" value={brick.interlock} options={INTERLOCK_META} onChange={(v: CastleInterlock) => onChange({ interlock: v })} />
    <small class="hint">Il gioco degli incastri (perni, bottoncini, lingue) si imposta nel pannello «Tolleranze».</small>
  </details>
  {/if}
</div>

<style>
  .cbp {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .cbp-tabs {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px;
  }
  .cbp-tabs button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    padding: 6px;
    font-size: 11px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: #e9d9bc;
  }
  .cbp-tabs button.active {
    border-color: var(--c-gold, #e6b04f);
    background: color-mix(in srgb, var(--c-gold, #e6b04f) 20%, #2a2119);
    color: #fff3dc;
    font-weight: 600;
  }
  .cbp-h {
    margin: 6px 0 0;
    font-size: 10px;
    letter-spacing: 0.8px;
    text-transform: uppercase;
    color: var(--c-gold, #e6b04f);
  }
  .cbp-adv {
    padding: 4px 8px;
    background: var(--c-panel, #221b14);
    border: 1px solid var(--c-border, #4a3b2a);
    border-radius: 6px;
    font-size: 11px;
  }
  .cbp-adv summary {
    cursor: pointer;
    color: #e9cf9c;
    font-weight: 600;
  }
</style>
