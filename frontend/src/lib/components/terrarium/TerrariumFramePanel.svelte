<script lang="ts">
  import type { TerrariumCatalog, TerrariumFrame, TerrariumJoint } from '$lib/models/terrarium';
  import { jointFor } from '$lib/editor/terrariumPlan';
  import CastleChoice from '../castle/CastleChoice.svelte';
  import CastleSlider from '../castle/CastleSlider.svelte';
  import { optionMap } from './options';

  // Material, section and joint of a frame (the whole terrarium's or one module's own).
  let { catalog, frame, onChange }: { catalog: TerrariumCatalog; frame: TerrariumFrame; onChange: (f: TerrariumFrame) => void } = $props();

  const FIELD: Record<Exclude<keyof TerrariumJoint, 'kind'>, { label: string; min: number; max: number; step: number; auto?: boolean }> = {
    tenon_length: { label: 'Lunghezza tenone', min: 0, max: 80, step: 1, auto: true },
    tenon_thickness: { label: 'Spessore tenone', min: 0, max: 40, step: 0.5, auto: true },
    dowel_diameter: { label: 'Diametro spine', min: 3, max: 20, step: 1 },
    dowel_length: { label: 'Lunghezza spine', min: 10, max: 120, step: 5 },
    screw_diameter: { label: 'Diametro viti', min: 2, max: 10, step: 0.5 },
    screw_length: { label: 'Lunghezza viti', min: 10, max: 200, step: 5 },
    count: { label: 'Quante per giunto', min: 1, max: 4, step: 1 },
    clearance: { label: 'Gioco del giunto', min: 0, max: 1.5, step: 0.05 }
  };

  let material = $derived(catalog.materials.find((m) => m.id === frame.material) ?? catalog.materials[0]);
  let joints = $derived(catalog.joints.filter((j) => material.joints.includes(j.id)));
  let joint = $derived(catalog.joints.find((j) => j.id === frame.joint.kind));
  const patch = (p: Partial<TerrariumFrame>) => onChange({ ...frame, ...p });
  const patchJoint = (p: Partial<TerrariumJoint>) => patch({ joint: { ...frame.joint, ...p } });

  function setMaterial(id: string) {
    patch({ material: id, joint: { ...frame.joint, kind: jointFor(catalog, id, frame.joint.kind) } });
  }
</script>

<div class="tf-mats" role="radiogroup" aria-label="Materiale del telaio">
  {#each catalog.materials as m (m.id)}
    <button type="button" role="radio" aria-checked={m.id === frame.material} class:active={m.id === frame.material} title={m.hint} onclick={() => setMaterial(m.id)}>
      <span style="background:{m.color}"></span>{m.label}
    </button>
  {/each}
</div>
<small class="tf-hint">{material.hint}</small>

<CastleSlider label="Sezione montanti (quadra)" min={15} max={100} value={frame.post} display="{frame.post} × {frame.post} mm" onChange={(v) => patch({ post: v })} />
{#if !material.slotted}
  <CastleSlider label="Altezza traversi" min={15} max={150} value={frame.rail_height} display="{frame.rail_height} mm" onChange={(v) => patch({ rail_height: v })} />
{/if}
<CastleChoice label="Giunto fra montanti e traversi" value={frame.joint.kind} options={optionMap(joints)} onChange={(kind) => patchJoint({ kind })} />
{#each joint?.fields ?? [] as f (f)}
  {@const d = FIELD[f as keyof typeof FIELD]}
  {@const v = frame.joint[f] as number}
  <CastleSlider label={d.label} min={d.min} max={d.max} step={d.step} value={v} display={d.auto && !v ? 'automatico' : f === 'count' ? String(v) : `${v} mm`} onChange={(n) => patchJoint({ [f]: n })} />
{/each}
<details>
  <summary>Scanalature dei pannelli</summary>
  <CastleSlider label="Profondità scanalatura" min={2} max={25} value={frame.groove} display="{frame.groove} mm" onChange={(v) => patch({ groove: v })} />
  <CastleSlider label="Gioco del pannello" min={0} max={2} step={0.1} value={frame.panel_clearance} display="{frame.panel_clearance} mm" onChange={(v) => patch({ panel_clearance: v })} />
</details>

<style>
  .tf-mats {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
    gap: 4px;
  }
  .tf-mats button {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    text-align: left;
  }
  .tf-mats button.active {
    border-color: #7fd18c;
    background: #203526;
  }
  .tf-mats span {
    width: 16px;
    height: 16px;
    border-radius: 4px;
    flex: none;
  }
  .tf-hint {
    font-size: 10.5px;
    color: var(--muted);
  }
  summary {
    font-size: 11px;
    cursor: pointer;
  }
</style>
