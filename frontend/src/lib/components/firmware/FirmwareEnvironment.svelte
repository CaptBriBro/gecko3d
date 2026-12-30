<script lang="ts">
  import { firmwareRun as run } from '$lib/editor/firmwareRun.svelte';
  import { firmwareOf, withFirmware } from '$lib/editor/firmwarePlan';
  import type { FirmwareEnvironment } from '$lib/models/firmware';
  import type { Project } from '$lib/models/project';

  let { project, onUpdate }: { project: Project; onUpdate: (p: Project) => void } = $props();
  let env = $derived(firmwareOf(project).environment);
  type Key = 'temperature_c' | 'humidity' | 'light_lux' | 'ambient_c';
  const rows: { key: Key; label: string; unit: string; min: number; max: number; step: number }[] = [
    { key: 'temperature_c', label: 'Temperatura', unit: '°C', min: -10, max: 60, step: 0.5 },
    { key: 'humidity', label: 'Umidità', unit: '%', min: 0, max: 100, step: 1 },
    { key: 'light_lux', label: 'Luce', unit: 'lux', min: 0, max: 20000, step: 10 },
    { key: 'ambient_c', label: 'Temperatura della stanza fuori', unit: '°C', min: -10, max: 45, step: 0.5 }
  ];
  let draft = $state<Partial<Record<Key, number>>>({});
  const value = (k: Key) => draft[k] ?? (run.active ? run.environment?.[k] : undefined) ?? env[k];
  function set(k: Key, v: number, done: boolean) {
    if (run.active) { run.setEnvironment(k, v); return; }          // only for this run
    draft = { ...draft, [k]: v };
    if (done) { onUpdate(withFirmware(project, { environment: { ...env, [k]: v } })); draft = {}; }
  }
  const save = (patch: Partial<FirmwareEnvironment>) => onUpdate(withFirmware(project, { environment: { ...env, ...patch } }));
</script>

<div class="grid">
  {#each rows as r (r.key)}
    <label><span><span>{r.label}</span><b>{value(r.key).toLocaleString('it-IT', { maximumFractionDigits: 1 })} {r.unit}</b></span>
      <input type="range" min={r.min} max={r.max} step={r.step} value={value(r.key)} oninput={(e) => set(r.key, Number(e.currentTarget.value), false)} onchange={(e) => set(r.key, Number(e.currentTarget.value), true)} />
    </label>
  {/each}
</div>
<label class="check"><input type="checkbox" checked={env.react} onchange={(e) => { const v = e.currentTarget.checked; if (run.active) run.setEnvironment('react', v); save({ react: v }); }} />Lampade, tappetini e ventole cambiano l’ambiente</label>
{#if env.react}
  <details>
    <summary>Quanto è grande e quanto disperde</summary>
    <div class="fields">
      <label>Volume (litri)<input type="number" min="0.5" max="100000" value={env.volume_l} onchange={(e) => { const v = e.currentTarget.valueAsNumber; if (v >= 0.5 && v <= 100000) save({ volume_l: v }); }} /></label>
      <label>Calore perso (W per °C)<input type="number" min="0.01" max="1000" step="0.1" value={env.loss_w_per_k} onchange={(e) => { const v = e.currentTarget.valueAsNumber; if (v >= 0.01 && v <= 1000) save({ loss_w_per_k: v }); }} /></label>
    </div>
    <small>È un calcolo semplificato: serve a provare il programma, non a dimensionare il riscaldamento.</small>
  </details>
{/if}

<style>
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:2px 16px}
  label>span{display:flex;justify-content:space-between;gap:8px}
  input[type=range]{padding:0;accent-color:#69c7b2}
  summary{cursor:pointer;font-size:12px}
</style>
