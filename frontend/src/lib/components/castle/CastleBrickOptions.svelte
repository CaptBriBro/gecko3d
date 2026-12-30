<script lang="ts">
  import { brickOptionMeta, type CastleOptions, type CastleOptionValue } from '$lib/models/castle';
  import CastleChoice from './CastleChoice.svelte';
  import CastleSlider from './CastleSlider.svelte';

  // Per-shape options of a catalogue brick (cima, feritoia, conci, bugna, sporto…):
  // slider for numbers, switch for yes/no, cards for choices. Keys come from the
  // catalogue entry defaults; unknown keys get a control guessed from the value.
  let {
    options,
    defaults = {},
    onChange
  }: {
    options: CastleOptions;
    /** the catalogue entry defaults, to list every option even if not yet set */
    defaults?: CastleOptions;
    onChange: (options: CastleOptions) => void;
  } = $props();

  let keys = $derived([...new Set([...Object.keys(defaults), ...Object.keys(options)])]);

  function set(k: string, v: CastleOptionValue) {
    onChange({ ...options, [k]: v });
  }
</script>

{#if keys.length}
  <div class="cbo">
    <h4>Dettagli di questa forma</h4>
    {#each keys as k (k)}
      {@const v = options[k] ?? defaults[k]}
      {@const meta = v === undefined ? null : brickOptionMeta(k, v)}
      {#if meta?.type === 'number' && typeof v === 'number'}
        <CastleSlider label={meta.label} value={Math.min(meta.max, Math.max(meta.min, v))} min={meta.min} max={meta.max} step={meta.step} display={`${v}${meta.unit ? ' ' + meta.unit : ''}`} hint={meta.hint} onChange={(x) => set(k, x)} />
      {:else if meta?.type === 'bool'}
        <label class="check" title={meta.hint ?? ''}><input type="checkbox" checked={v === true} onchange={(e) => set(k, e.currentTarget.checked)} /> {meta.label}</label>
      {:else if meta?.type === 'choice' && typeof v === 'string'}
        <CastleChoice label={meta.label} value={v} options={meta.choices} onChange={(x: string) => set(k, x)} />
      {/if}
    {/each}
  </div>
{/if}

<style>
  .cbo {
    display: flex;
    flex-direction: column;
    gap: 5px;
    padding: 6px 8px;
    border: 1px solid var(--c-line, #4a3b2a);
    border-radius: 6px;
    background: var(--c-panel, #211910);
  }
  h4 {
    margin: 0;
    font-size: 10.5px;
    letter-spacing: 0.5px;
    text-transform: uppercase;
    color: var(--c-gold, #e6b04f);
  }
</style>
