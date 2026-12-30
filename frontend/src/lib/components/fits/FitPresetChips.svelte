<script lang="ts">
  import { PRESET_INFO, type FitPreset } from '$lib/models/fits';

  // Three preset chips (Stretto / Normale / Largo) as a radio group.
  let { value, onChange }: { value: FitPreset; onChange: (p: FitPreset) => void } = $props();
  const IDS = Object.keys(PRESET_INFO) as FitPreset[];
</script>

<div class="fpc" role="radiogroup" aria-label="Preset tolleranze">
  {#each IDS as id (id)}
    <button type="button" role="radio" aria-checked={value === id} class:active={value === id} title={PRESET_INFO[id].help} onclick={() => onChange(id)}>
      {PRESET_INFO[id].label}
    </button>
  {/each}
</div>

<style>
  .fpc {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 4px;
  }
  .fpc button {
    padding: 4px 2px;
    font-size: 11px;
    background: #16202b;
    border-color: #2c3e52;
  }
  .fpc button.active {
    background: #1f3d37;
    border-color: #4fa991;
    color: #eefbf7;
  }
</style>
