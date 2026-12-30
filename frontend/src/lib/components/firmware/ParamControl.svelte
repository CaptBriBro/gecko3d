<script lang="ts">
  import type { DeviceParam, ParamValue } from '$lib/models/firmware';

  let { param, value, onChange, hold = false }: {
    param: DeviceParam;
    value: ParamValue;
    onChange: (v: ParamValue) => void;
    /** a push button: true only while it is held down */
    hold?: boolean;
  } = $props();

  let number = $derived(Number(value));
  let ranged = $derived(param.kind === 'number' && param.min !== null && param.max !== null);
  let step = $derived(param.step ?? (ranged ? Math.max(0.01, (param.max! - param.min!) / 100) : 'any'));
  const show = (n: number) => n.toLocaleString('it-IT', { maximumFractionDigits: 2 });
  function release() { if (value === true) onChange(false); }
</script>

{#if param.kind === 'bool' && hold}
  <button type="button" class="hold" class:down={value === true} aria-pressed={value === true}
    onpointerdown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); onChange(true); }} onpointerup={release} onpointercancel={release}
    onkeydown={(e) => { if ((e.key === ' ' || e.key === 'Enter') && !e.repeat) { e.preventDefault(); onChange(true); } }} onkeyup={release} onblur={release}>
    {value === true ? 'Premuto' : 'Tieni premuto'} · {param.label}
  </button>
{:else if param.kind === 'bool'}
  <label class="check"><input type="checkbox" checked={value === true} onchange={(e) => onChange(e.currentTarget.checked)} />{param.label}</label>
{:else if param.kind === 'choice'}
  <label>{param.label}
    <select value={String(value)} onchange={(e) => onChange(param.options?.find((o) => String(o.value) === e.currentTarget.value)?.value ?? e.currentTarget.value)}>
      {#each param.options ?? [] as o (String(o.value))}<option value={String(o.value)}>{o.label}</option>{/each}
    </select>
  </label>
{:else if param.kind === 'color'}
  <label class="line">{param.label}<input type="color" value={String(value)} onchange={(e) => onChange(e.currentTarget.value)} /></label>
{:else if param.kind === 'text'}
  <label>{param.label}<input value={String(value)} maxlength="120" onchange={(e) => onChange(e.currentTarget.value)} /></label>
{:else if ranged && param.live}
  <label><span class="line"><span>{param.label}</span><b>{show(number)} {param.unit}</b></span>
    <input type="range" min={param.min} max={param.max} {step} value={number} oninput={(e) => onChange(Number(e.currentTarget.value))} />
  </label>
{:else}
  <label>{param.label}{param.unit ? ` (${param.unit})` : ''}
    <input type="number" min={param.min} max={param.max} step="any" value={number} onchange={(e) => { const v = e.currentTarget.valueAsNumber; if (Number.isFinite(v)) onChange(Math.min(param.max ?? v, Math.max(param.min ?? v, v))); else e.currentTarget.value = String(number); }} />
  </label>
{/if}

<style>
  label{margin:6px 0}
  .line{display:flex;flex-direction:row;justify-content:space-between;align-items:center;gap:8px}
  input[type=range]{padding:0;accent-color:#69c7b2}
  input[type=color]{padding:2px;width:46px;height:28px}
  .hold{width:100%;touch-action:none;user-select:none;font-weight:600}
  .hold.down{background:#69c7b2;color:#10231f;transform:translateY(1px)}
</style>
