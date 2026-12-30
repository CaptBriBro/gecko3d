<script lang="ts">
  import { untrack } from 'svelte';
  import {
    BED_MAX,
    BED_MIN,
    BED_PRESETS,
    bedError,
    bedLabel,
    bedPresetId,
    formatBed,
    parseBed,
    type BedDims,
    type PrintBed
  } from '$lib/models/printBed';

  // «Piano di stampa»: the volume of the user's printer and whether the generator
  // must split the parts that do not fit it (options.fit_bed / options.bed).
  let {
    value,
    userDefault = null,
    checkLabel = 'Dividi i pezzi per il piano di stampa',
    onHint = 'I pezzi troppo alti vanno a sezioni con perni di centraggio; quelli troppo larghi in tessere unite da chiavi a farfalla o spine.',
    offHint = 'I pezzi restano interi: il generatore ti avvisa con una nota «⚠» se qualcuno non entra nel piano.',
    autoNote = '',
    slowNote = '',
    open = false,
    disabled = false,
    onChange,
    onSaveDefault
  }: {
    value: PrintBed;
    /** the user's saved printer (null = no "save" button) */
    userDefault?: PrintBed | null;
    checkLabel?: string;
    /** what happens with the box ticked / unticked */
    onHint?: string;
    offHint?: string;
    /** why the split is already on (e.g. habitat castle preset) */
    autoNote?: string;
    /** shown when the split is on: how long it can take */
    slowNote?: string;
    open?: boolean;
    disabled?: boolean;
    onChange: (pb: PrintBed) => void;
    onSaveDefault?: (pb: PrintBed) => void;
  } = $props();

  // own open state: a plain {open} attribute would be re-applied (closing the panel) on every change
  let expanded = $state(untrack(() => open));
  $effect(() => {
    if (open) untrack(() => (expanded = true));
  });
  let presetId = $derived(bedPresetId(value.bed));
  /** custom inputs shown even when the numbers match a preset (the user chose «Personalizzato») */
  let customOpen = $state(false);
  let showCustom = $derived(customOpen || presetId === 'custom');
  let dims = $derived.by<BedDims>(() => {
    const ok = parseBed(value.bed);
    if (ok) return ok;
    // invalid custom text: keep what the user typed in the boxes
    const n = value.bed.split('x').map(Number);
    return n.length === 3 && n.every(Number.isFinite) ? [n[0], n[1], n[2]] : [220, 220, 250];
  });
  let error = $derived(bedError(value.bed));
  let isDefault = $derived(!!userDefault && userDefault.fit === value.fit && userDefault.bed === value.bed);
  let summary = $derived(`${value.fit ? 'Divido i pezzi' : 'Pezzi interi'} · ${bedLabel(value.bed)}`);
  const AXES = ['X', 'Y', 'Z (altezza)'];

  function pickPreset(id: string) {
    if (id === 'custom') {
      customOpen = true;
      return;
    }
    customOpen = false;
    onChange({ ...value, bed: id });
  }

  function setDim(i: number, raw: string) {
    const n = Number(raw.replace(',', '.'));
    const d: [number, number, number] = [dims[0], dims[1], dims[2]];
    d[i] = Number.isFinite(n) ? n : 0;
    // keep the invalid text as is: the error below explains the limits
    onChange({ ...value, bed: d.every((x) => x >= BED_MIN && x <= BED_MAX) ? formatBed(d) : d.join('x') });
  }
</script>

<details class="pbed" bind:open={expanded}>
  <summary>
    <span class="pbed-title">Piano di stampa</span>
    <span class="pbed-sum">{summary}</span>
    {#if isDefault}<span class="pbed-src">la tua stampante</span>{/if}
  </summary>
  <div class="pbed-body">
    <label class="check pbed-check">
      <input type="checkbox" checked={value.fit} {disabled} onchange={(e) => onChange({ ...value, fit: e.currentTarget.checked })} />
      {checkLabel}
    </label>
    <p class="pbed-hint">{value.fit ? onHint : offHint}</p>
    {#if autoNote}<p class="pbed-hint pbed-auto">{autoNote}</p>{/if}
    <label class="pbed-field">
      Volume della stampante (X × Y × Z)
      <select value={showCustom ? 'custom' : presetId} {disabled} onchange={(e) => pickPreset(e.currentTarget.value)}>
        {#each BED_PRESETS as p (p.id)}<option value={p.id}>{p.label} mm — {p.hint}</option>{/each}
        <option value="custom">Personalizzato…</option>
      </select>
    </label>
    {#if showCustom}
      <div class="pbed-dims">
        {#each AXES as ax, i (ax)}
          <label class="pbed-field">
            {ax}
            <input type="number" min={BED_MIN} max={BED_MAX} step="1" value={dims[i]} {disabled} onchange={(e) => setDim(i, e.currentTarget.value)} />
          </label>
        {/each}
      </div>
    {/if}
    {#if error}<p class="pbed-error" role="alert">{error}</p>{/if}
    {#if value.fit && slowNote}<p class="pbed-hint pbed-slow">{slowNote}</p>{/if}
    {#if onSaveDefault}
      <div class="pbed-actions">
        <button type="button" class="mini" disabled={disabled || isDefault || !!error} onclick={() => onSaveDefault?.({ ...value })} title="Ricorda questo piano di stampa per i prossimi castelli e piste (su questo computer)">
          Ricorda come la mia stampante
        </button>
      </div>
    {/if}
  </div>
</details>

<style>
  .pbed {
    border: 1px solid #2c3e52;
    border-radius: 6px;
    background: #121a23;
    padding: 4px 6px;
  }
  .pbed summary {
    cursor: pointer;
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 6px;
    font-size: 11px;
    list-style: none;
  }
  .pbed summary::-webkit-details-marker {
    display: none;
  }
  .pbed-title {
    font-weight: 600;
    color: #dbe6f2;
  }
  .pbed-sum {
    color: #9fb2c6;
    flex: 1;
  }
  .pbed-src {
    font-size: 10px;
    color: #9fd9c8;
    border: 1px solid #4fa991;
    border-radius: 8px;
    padding: 0 5px;
  }
  .pbed-body {
    display: flex;
    flex-direction: column;
    gap: 5px;
    margin-top: 6px;
  }
  .pbed-check {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    color: #dbe6f2;
  }
  .pbed-field {
    display: flex;
    flex-direction: column;
    gap: 2px;
    font-size: 10px;
    color: #aab8ca;
    min-width: 0;
  }
  .pbed-field select,
  .pbed-field input {
    width: 100%;
    min-width: 0;
  }
  .pbed-dims {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 6px;
  }
  .pbed-hint {
    margin: 0;
    font-size: 10px;
    color: #8296ab;
    line-height: 1.35;
  }
  .pbed-auto {
    color: #9fd9c8;
  }
  .pbed-slow {
    color: #e6c07a;
  }
  .pbed-error {
    margin: 0;
    font-size: 10px;
    color: #ff9b8a;
  }
  .pbed-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
</style>
