<script lang="ts">
  import type { TerrariumPlan } from '$lib/models/terrarium';

  // Front view drawn from the instant plan; click a module to edit it.
  let { plan, selectedId = '', height = 200, onSelect }: { plan: TerrariumPlan; selectedId?: string; height?: number; onSelect?: (id: string) => void } = $props();

  let left = $derived(Math.min(0, ...plan.modules.map((m) => m.x)));
  let pad = $derived(Math.max(plan.size.width, plan.size.height) * 0.07);
  const y = (z: number, h: number) => plan.size.height - z - h;
</script>

<svg class="te" style="height:{height}px" viewBox="{left - pad} {-pad * 0.4} {plan.size.width + pad * 2} {plan.size.height + pad * 1.6}" role="group" aria-label="Vista frontale">
  {#each plan.elevation as r, i (i)}
    <rect x={r.x} y={y(r.z, r.h)} width={r.w} height={r.h} fill={r.color} fill-opacity={r.opacity} />
  {/each}
  {#each plan.modules as m (m.id)}
    <rect
      class="hit"
      class:on={m.id === selectedId}
      x={m.x}
      y={y(m.z, m.height)}
      width={m.width}
      height={m.height}
      role="button"
      tabindex="0"
      aria-label="Modifica {m.label}"
      aria-pressed={m.id === selectedId}
      onclick={() => onSelect?.(m.id)}
      onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), onSelect?.(m.id))}
    ><title>{m.label} · {m.width} × {m.depth} × {m.height} mm</title></rect>
  {/each}
  <text x={left + plan.size.width / 2} y={plan.size.height + pad * 0.75} font-size={pad * 0.55} text-anchor="middle">{plan.size.width} mm</text>
  <text x={left - pad * 0.35} y={plan.size.height / 2} font-size={pad * 0.55} text-anchor="middle" transform="rotate(-90 {left - pad * 0.35} {plan.size.height / 2})">{plan.size.height} mm</text>
</svg>

<style>
  .te {
    width: 100%;
    display: block;
  }
  rect {
    stroke: #0006;
    stroke-width: 0.6;
    vector-effect: non-scaling-stroke;
  }
  .hit {
    fill: transparent;
    stroke: transparent;
    cursor: pointer;
  }
  .hit:hover,
  .hit:focus-visible {
    stroke: #9fd8a8;
    stroke-width: 1.5;
    outline: none;
  }
  .hit.on {
    stroke: #7fd18c;
    stroke-width: 2.5;
  }
  text {
    fill: #b9c9b6;
  }
</style>
