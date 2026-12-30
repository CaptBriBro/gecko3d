<script lang="ts">
  import DimensionInput from '../DimensionInput.svelte';
  import { DEFAULT_TRACK_PATH, TRACK_PATH_LIMITS, type TrackPath } from '$lib/models/track';
  import { normalizeYaw } from '$lib/editor/trackPlan';
  import TrackLevelStepper from './TrackLevelStepper.svelte';

  // Edits the centreline of one piece. `path === null` means "catalogue shape";
  // customising copies the catalogue path so the user starts from it.
  let {
    path,
    base,
    heightStep,
    onChange
  }: {
    path: TrackPath | null | undefined;
    base: TrackPath | null | undefined;
    heightStep: number;
    onChange: (path: TrackPath | null) => void;
  } = $props();

  let custom = $derived(!!path);
  let current = $derived<TrackPath>({ ...DEFAULT_TRACK_PATH, ...(base ?? {}), ...(path ?? {}) });
  let isLoop = $derived(current.loop > 0);
  let isTurn = $derived(Math.abs(current.turn) > 1e-6);

  function patch(p: Partial<TrackPath>) {
    const next: TrackPath = { ...current, ...p };
    if (next.loop) next.turn = 0;
    onChange(next);
  }

  function enable(on: boolean) {
    onChange(on ? { ...DEFAULT_TRACK_PATH, ...(base ?? {}) } : null);
  }

  const L = TRACK_PATH_LIMITS;

  function describe(p: TrackPath): string {
    const bits: string[] = [];
    if (p.loop) bits.push(`giro della morte R ${p.loop_radius} mm`);
    else if (Math.abs(p.turn) > 1e-6) bits.push(`curva ${Math.abs(normalizeYaw(p.turn) || p.turn)}° a ${p.turn > 0 ? 'sinistra' : 'destra'}, raggio ${p.radius} mm`);
    else bits.push(`rettilineo ${p.length} mm`);
    if (p.rise) bits.push(`${p.rise > 0 ? 'sale' : 'scende'} di ${Math.abs(p.rise)} mm`);
    if (p.offset) bits.push(`si sposta di ${Math.abs(p.offset)} mm a ${p.offset > 0 ? 'sinistra' : 'destra'}`);
    if (p.wave) bits.push(`${p.wave > 0 ? 'gobba' : 'avvallamento'} di ${Math.abs(p.wave)} mm a metà`);
    if (p.bank) bits.push(`inclinata ${Math.abs(p.bank)}°`);
    if (p.twist) bits.push(`avvitamento ${Math.abs(p.twist)}°`);
    return bits.join(', ');
  }
</script>

<div class="tpe">
  <label class="check tpe-toggle">
    <input type="checkbox" checked={custom} onchange={(e) => enable(e.currentTarget.checked)} />
    Personalizza la forma di questo pezzo
  </label>

  {#if !custom}
    <p class="tpe-summary">Forma di catalogo: {describe(current)}.</p>
  {:else}
    <div class="tpe-kind mech-seg" role="group" aria-label="Tipo di percorso">
      <button type="button" class:active={!isTurn && !isLoop} onclick={() => patch({ turn: 0, loop: 0 })}>Dritto</button>
      <button type="button" class:active={isTurn} onclick={() => patch({ turn: isTurn ? current.turn : 90, loop: 0 })}>Curva</button>
      <button type="button" class:active={isLoop} onclick={() => patch({ loop: 360, turn: 0 })}>Giro della morte</button>
    </div>
    <div class="fields">
      {#if isTurn}
        <DimensionInput label="Angolo curva (°, + sinistra)" min={L.turn.min} max={L.turn.max} step={L.turn.step} value={current.turn} onChange={(v) => patch({ turn: v })} />
        <DimensionInput label="Raggio in pianta (mm)" min={L.radius.min} max={L.radius.max} step={L.radius.step} value={current.radius} onChange={(v) => patch({ radius: v })} />
      {:else if isLoop}
        <DimensionInput label="Raggio del giro (mm)" min={L.loop_radius.min} max={L.loop_radius.max} step={L.loop_radius.step} value={current.loop_radius} onChange={(v) => patch({ loop_radius: v })} />
        <DimensionInput label="Lunghezza (mm)" min={L.length.min} max={L.length.max} step={L.length.step} value={current.length} onChange={(v) => patch({ length: v })} />
      {:else}
        <DimensionInput label="Lunghezza (mm)" min={L.length.min} max={L.length.max} step={L.length.step} value={current.length} onChange={(v) => patch({ length: v })} />
      {/if}
      <DimensionInput label="Spostamento laterale (mm)" min={L.offset.min} max={L.offset.max} step={L.offset.step} value={current.offset} onChange={(v) => patch({ offset: v })} />
      <DimensionInput label="Inclinazione in curva (°)" min={L.bank.min} max={L.bank.max} step={L.bank.step} value={current.bank} onChange={(v) => patch({ bank: v })} />
      {#if !isLoop}
        <DimensionInput label="Gobba (+) / avvallamento (−) a metà (mm)" min={L.wave.min} max={L.wave.max} step={L.wave.step} value={current.wave} onChange={(v) => patch({ wave: v })} />
      {/if}
    </div>
    {#if heightStep > 0}
      <TrackLevelStepper
        label="Dislivello fra inizio e fine"
        value={current.rise}
        step={heightStep}
        min={L.rise.min}
        max={L.rise.max}
        signed
        hint={`Le estremità restano in piano: il dislivello è sempre un multiplo di ${heightStep} mm, così il pezzo si collega a qualsiasi altro con i sostegni.`}
        onChange={(v) => patch({ rise: v })}
      />
    {:else}
      <div class="fields">
        <DimensionInput label="Dislivello (mm)" min={L.rise.min} max={L.rise.max} step={L.rise.step} value={current.rise} onChange={(v) => patch({ rise: v })} />
      </div>
    {/if}
    <details class="tpe-adv">
      <summary>Opzioni esperte</summary>
      <div class="fields">
        <DimensionInput label="Raccordo pendenza (0,05–0,5)" min={L.ease.min} max={L.ease.max} step={L.ease.step} value={current.ease} onChange={(v) => patch({ ease: v })} />
        <DimensionInput label="Avvitamento (° multipli di 360)" min={L.twist.min} max={L.twist.max} step={L.twist.step} value={current.twist} onChange={(v) => patch({ twist: Math.round(v / 360) * 360 })} />
        <DimensionInput label="Campioni (0 = auto)" min={L.samples.min} max={L.samples.max} step={1} value={current.samples} onChange={(v) => patch({ samples: Math.round(v) })} />
      </div>
      <p class="tpe-note">Il raccordo indica quanta parte del pezzo serve per addolcire la pendenza. L’avvitamento ruota il binario su sé stesso (giri completi, estremità in piano).</p>
    </details>
    <button type="button" class="mini" onclick={() => enable(false)}>Torna alla forma di catalogo</button>
  {/if}
</div>

<style>
  .tpe {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  .tpe-toggle {
    font-size: 11px;
    margin: 2px 0;
  }
  .tpe-toggle input {
    width: auto;
  }
  .tpe-summary {
    margin: 0;
    font-size: 10.5px;
    color: #9fb8cf;
    line-height: 1.4;
  }
  .tpe-kind {
    align-self: flex-start;
  }
  .tpe-adv {
    padding: 4px 8px;
    background: #131f2b;
    border: 1px solid #2a3e52;
    border-radius: 6px;
    font-size: 11px;
  }
  .tpe-adv summary {
    cursor: pointer;
    color: #9ec0dc;
    font-weight: 600;
  }
  .tpe-note {
    margin: 4px 0 2px;
    font-size: 10px;
    color: #8296ab;
    line-height: 1.35;
  }
  .tpe .mini {
    align-self: flex-start;
  }
</style>
