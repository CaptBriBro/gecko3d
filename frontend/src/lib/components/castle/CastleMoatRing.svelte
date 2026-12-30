<script lang="ts">
  import type { MoatFlow } from '$lib/models/castle';
  import { edgeLength, segmentDistance, type Pt2 } from '$lib/editor/castlePlan';

  // Water ring drawn along a closed centre-line polygon (world mm, Y up), with
  // flow arrows (loop / cascade) and an optional drawbridge towards `gate`.
  let {
    points,
    width,
    flow,
    px,
    gate = null
  }: {
    points: Pt2[];
    width: number;
    flow: MoatFlow;
    px: number;
    gate?: Pt2 | null;
  } = $props();

  let d = $derived(points.length >= 3 ? 'M' + points.map((p) => `${p[0]} ${p[1]}`).join('L') + 'Z' : '');

  let arrows = $derived.by(() => {
    if (flow === 'still' || points.length < 3) return [];
    const out: { x: number; y: number; a: number; step: boolean }[] = [];
    const n = points.length;
    for (let i = 0; i < n; i++) {
      const a = points[i];
      const b = points[(i + 1) % n];
      const len = edgeLength(a, b);
      const count = Math.max(1, Math.floor(len / Math.max(width * 4, 60)));
      for (let k = 0; k < count; k++) {
        const t = (k + 0.5) / count;
        out.push({ x: a[0] + (b[0] - a[0]) * t, y: a[1] + (b[1] - a[1]) * t, a: (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI, step: flow === 'cascade' && k === 0 });
      }
    }
    return out;
  });

  /** Drawbridge across the moat at the edge closest to the gate. */
  let bridge = $derived.by(() => {
    if (!gate || points.length < 3) return null;
    let best = { d: Infinity, x: 0, y: 0, a: 0 };
    for (let i = 0; i < points.length; i++) {
      const a = points[i];
      const b = points[(i + 1) % points.length];
      const s = segmentDistance(gate, a, b);
      if (s.d < best.d) best = { d: s.d, x: a[0] + (b[0] - a[0]) * s.t, y: a[1] + (b[1] - a[1]) * s.t, a: (Math.atan2(b[1] - a[1], b[0] - a[0]) * 180) / Math.PI };
    }
    return best;
  });
</script>

{#if d}
  <path {d} fill="none" stroke="#6d5534" stroke-width={width + 6 * px + 4} stroke-linejoin="round" opacity=".9" />
  <path {d} fill="none" stroke="#2f7f96" stroke-width={width} stroke-linejoin="round" />
  <path {d} fill="none" stroke="#7fd0e3" stroke-width={Math.max(px, width * 0.12)} stroke-linejoin="round" stroke-dasharray="{width * 0.6} {width * 0.9}" opacity=".55" />
  {#each arrows as ar, i (i)}
    <g transform="translate({ar.x} {ar.y}) rotate({ar.a})">
      <path d="M{-width * 0.28} {-width * 0.2}L{width * 0.12} 0L{-width * 0.28} {width * 0.2}" fill="none" stroke="#e6f8fd" stroke-width={Math.max(px * 1.6, width * 0.06)} stroke-linecap="round" stroke-linejoin="round" />
      {#if ar.step}
        <path d="M{-width * 0.5} {-width * 0.5}V{width * 0.5}" stroke="#d7eef4" stroke-width={px * 2} stroke-dasharray="{px * 3} {px * 2}" />
      {/if}
    </g>
  {/each}
  {#if bridge}
    <g transform="translate({bridge.x} {bridge.y}) rotate({bridge.a})">
      <rect x={-width * 0.35} y={-width * 0.75} width={width * 0.7} height={width * 1.5} fill="#9a6a3c" stroke="#4a2f17" stroke-width={px * 1.2} />
      {#each [-0.45, -0.15, 0.15, 0.45] as t (t)}
        <path d="M{-width * 0.35} {width * t}H{width * 0.35}" stroke="#5c3a1c" stroke-width={px} />
      {/each}
    </g>
  {/if}
{/if}
