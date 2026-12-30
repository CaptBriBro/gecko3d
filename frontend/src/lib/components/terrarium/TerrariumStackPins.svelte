<script lang="ts">
  import type { TerrariumStackJoint } from '$lib/models/terrarium';
  import CastleSlider from '../castle/CastleSlider.svelte';

  // Loose pins that keep stacked modules aligned and still let you lift them apart.
  let { stack, onChange }: { stack: TerrariumStackJoint; onChange: (s: TerrariumStackJoint) => void } = $props();
  const patch = (p: Partial<TerrariumStackJoint>) => onChange({ ...stack, ...p });
</script>

<label><input type="checkbox" checked={stack.pins} onchange={(e) => patch({ pins: e.currentTarget.checked })} /> Spine di centraggio fra un pezzo e l’altro (si sollevano ancora)</label>
{#if stack.pins}
  <CastleSlider label="Diametro spine" min={4} max={16} value={stack.diameter} display="{stack.diameter} mm" onChange={(diameter) => patch({ diameter })} />
  <CastleSlider label="Lunghezza spine" min={10} max={80} value={stack.length} display="{stack.length} mm" onChange={(length) => patch({ length })} />
  <CastleSlider label="Gioco delle spine" min={0} max={1.5} step={0.05} value={stack.clearance} display="{stack.clearance} mm" onChange={(clearance) => patch({ clearance })} />
{/if}

<style>
  label {
    display: flex;
    flex-direction: row;
    align-items: center;
    gap: 6px;
    font-size: 11px;
  }
</style>
