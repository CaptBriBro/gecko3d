<script lang="ts">
  import { api } from '$lib/services/api';
  import { formatMechanicalError } from '$lib/editor/irisHelpers';
  import type { CadObject, Project } from '$lib/models/project';
  import {
    FIT_INFO,
    FIT_KINDS,
    GASKET_INFO,
    MATERIALS,
    NOZZLES,
    PRESET_INFO,
    baseFit,
    couponCommand,
    defaultFits,
    effectiveFits,
    fitValue,
    formatFit,
    gasketValue,
    hasOverrides,
    sameFits,
    withFit,
    type CouponKit,
    type FitKind,
    type FitMaterial,
    type Fits
  } from '$lib/models/fits';
  import CastleSlider from '../castle/CastleSlider.svelte';
  import FitPresetChips from './FitPresetChips.svelte';

  // "Tolleranze": the printing fits of a group (or of the project), shared by tracks and castle.
  // value = the group's own fits (null = it follows the project default).
  let {
    value,
    projectDefault = null,
    project = null,
    couponKit = 'general',
    couponFamily = 'train',
    showGasket = false,
    open = false,
    title = 'Tolleranze',
    onChange,
    onSaveDefault,
    onAddToScene
  }: {
    value: Fits | null | undefined;
    projectDefault?: Fits | null;
    project?: Project | null;
    couponKit?: CouponKit;
    couponFamily?: string;
    showGasket?: boolean;
    open?: boolean;
    title?: string;
    onChange: (f: Fits | null) => void;
    onSaveDefault?: (f: Fits) => void;
    onAddToScene?: (parts: CadObject[]) => void;
  } = $props();

  let fits = $derived(effectiveFits(value, projectDefault));
  let own = $derived(!!value);
  let isDefault = $derived(sameFits(fits, projectDefault ?? defaultFits()));
  let summary = $derived(
    `${PRESET_INFO[fits.preset].label} · ${fits.material} · ugello ${fits.nozzle.toFixed(1).replace('.', ',')}` + (hasOverrides(fits) ? ' · personalizzate' : '')
  );
  let expanded = $state(false);
  let couponBusy = $state(false);
  let couponMsg = $state('');
  let couponError = $state('');
  /** the generator's own instructions: what each row of the coupon tests and its cells */
  let couponNotes = $state<string[]>([]);

  function set(patch: Partial<Fits>) {
    onChange({ ...fits, ...patch });
  }

  function setKind(k: FitKind, v: number) {
    onChange(withFit(fits, k, v));
  }

  async function printCoupon() {
    if (!project || !onAddToScene) return;
    couponBusy = true;
    couponMsg = '';
    couponError = '';
    couponNotes = [];
    try {
      const cmd = couponCommand(couponKit, $state.snapshot(fits) as Fits, couponFamily);
      const r = await api.mechanical({ ...project, cad_objects: [] }, cmd);
      const keep = new Set([...r.printable_ids, ...(r.reference_ids ?? [])]);
      onAddToScene(r.objects.filter((o) => keep.has(o.id)));
      couponMsg = 'Provino aggiunto alla scena: stampalo e scegli per ogni riga la cella che funziona.';
      couponNotes = r.warnings ?? [];
    } catch (e) {
      couponError = formatMechanicalError(e);
    } finally {
      couponBusy = false;
    }
  }
</script>

<details class="fits" {open}>
  <summary>
    <span class="fits-title">{title}</span>
    <span class="fits-sum">{summary}</span>
    <span class="fits-src" class:own>{own ? 'di questo gruppo' : projectDefault ? 'del progetto' : 'predefinite'}</span>
  </summary>
  <div class="fits-body">
    <FitPresetChips value={fits.preset} onChange={(p) => set({ preset: p })} />
    <p class="fits-hint">{PRESET_INFO[fits.preset].help}</p>
    <div class="fits-row">
      <label>
        Materiale
        <select value={fits.material} onchange={(e) => set({ material: e.currentTarget.value as FitMaterial })}>
          {#each MATERIALS as m (m)}<option value={m}>{m}</option>{/each}
        </select>
      </label>
      <label>
        Ugello
        <select value={String(fits.nozzle)} onchange={(e) => set({ nozzle: Number(e.currentTarget.value) })}>
          {#each NOZZLES as n (n)}<option value={String(n)}>{n.toFixed(1).replace('.', ',')} mm</option>{/each}
        </select>
      </label>
    </div>
    <button type="button" class="mini fits-toggle" aria-expanded={expanded} onclick={() => (expanded = !expanded)}>
      {expanded ? '▾' : '▸'} Per tipo di incastro
    </button>
    {#if expanded}
      <div class="fits-kinds">
        {#each FIT_KINDS as k (k)}
          {@const v = fitValue(fits, k)}
          {@const custom = Math.abs(v - baseFit(fits, k)) > 1e-6}
          <CastleSlider
            label={FIT_INFO[k].label}
            value={v}
            min={FIT_INFO[k].range[0]}
            max={FIT_INFO[k].range[1]}
            step={0.01}
            display={formatFit(v) + (custom ? ' •' : '')}
            hint={FIT_INFO[k].help}
            onChange={(x) => setKind(k, x)}
          />
        {/each}
        {#if showGasket}
          <CastleSlider
            label={GASKET_INFO.label}
            value={gasketValue(fits)}
            min={GASKET_INFO.range[0]}
            max={GASKET_INFO.range[1]}
            step={1}
            display={`${gasketValue(fits)} %`}
            hint={GASKET_INFO.help}
            onChange={(x) => set({ gasket: x })}
          />
        {/if}
        <p class="fits-hint">Gioco per lato. «•» = valore diverso dal preset.</p>
      </div>
    {/if}
    <div class="fits-actions">
      <button type="button" class="mini" disabled={!own && !hasOverrides(fits)} onclick={() => onChange(null)} title="Torna alle tolleranze predefinite del progetto">Ripristina</button>
      {#if onSaveDefault}
        <button type="button" class="mini" disabled={isDefault} onclick={() => onSaveDefault?.($state.snapshot(fits) as Fits)} title="Usa queste tolleranze per tutti i nuovi gruppi del progetto">Predefinite del progetto</button>
      {/if}
      {#if project && onAddToScene}
        <button type="button" class="mini" disabled={couponBusy} onclick={printCoupon} title="Piastrina con i connettori veri a 5 giochi diversi: stampala e scegli i valori">
          {couponBusy ? 'Provino…' : 'Stampa provino'}
        </button>
      {/if}
    </div>
    {#if couponError}<div class="mech-inline-error" role="alert">Provino non generato: {couponError}</div>{/if}
    {#if couponMsg}<p class="fits-hint" role="status">{couponMsg}</p>{/if}
    {#if couponNotes.length}
      <ul class="fits-notes">
        {#each couponNotes as n, i (i)}<li>{n}</li>{/each}
      </ul>
    {/if}
  </div>
</details>

<style>
  .fits-notes {
    margin: 2px 0 0;
    padding-left: 16px;
    font-size: 10px;
    line-height: 1.4;
    color: #9fb4c9;
  }
  .fits {
    border: 1px solid #2c3e52;
    border-radius: 6px;
    background: #121a23;
    padding: 4px 6px;
  }
  .fits summary {
    cursor: pointer;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 6px;
    font-size: 11px;
    list-style: none;
  }
  .fits summary::-webkit-details-marker {
    display: none;
  }
  .fits-title {
    font-weight: 600;
    color: #dbe6f2;
  }
  .fits-sum {
    color: #9fb2c6;
    flex: 1;
  }
  .fits-src {
    font-size: 10px;
    color: #8296ab;
    border: 1px solid #2c3e52;
    border-radius: 8px;
    padding: 0 5px;
  }
  .fits-src.own {
    color: #9fd9c8;
    border-color: #4fa991;
  }
  .fits-body {
    display: flex;
    flex-direction: column;
    gap: 5px;
    margin-top: 6px;
  }
  .fits-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 6px;
  }
  .fits-row label {
    display: flex;
    flex-direction: column;
    font-size: 10px;
    color: #aab8ca;
    gap: 2px;
  }
  .fits-hint {
    margin: 0;
    font-size: 10px;
    color: #8296ab;
    line-height: 1.35;
  }
  .fits-toggle {
    align-self: flex-start;
  }
  .fits-kinds {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .fits-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
</style>
