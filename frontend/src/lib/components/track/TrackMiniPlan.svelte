<script lang="ts">
  import type { TrackPlan } from '$lib/models/track';
  import { boundsOf, mixHex, planXY, polyline } from '$lib/editor/trackPlan';

  // Static thumbnail of a whole circuit in plan: higher stretches are lighter and
  // drawn on top with a dark casing, so over/under crossings read at a glance.
  let {
    plan,
    color = '#69c7b2',
    width = 160,
    height = 96,
    heightStep = 0
  }: {
    plan: TrackPlan | null;
    color?: string;
    width?: number;
    height?: number;
    heightStep?: number;
  } = $props();

  const PAD = 8;

  let drawn = $derived.by(() => {
    const pieces = plan?.pieces ?? [];
    const all = pieces.flatMap((p) => p.points.map(planXY));
    if (all.length < 2) return null;
    const b = boundsOf(all);
    const k = Math.min((width - 2 * PAD) / Math.max(b.maxX - b.minX, 1), (height - 2 * PAD) / Math.max(b.maxY - b.minY, 1));
    const cx = (b.minX + b.maxX) / 2;
    const cy = (b.minY + b.maxY) / 2;
    const map = (p: { x: number; y: number }) => ({ x: width / 2 + (p.x - cx) * k, y: height / 2 + (p.y - cy) * k });
    const zMax = Math.max(1e-6, ...pieces.flatMap((p) => p.points.map((q) => q[2])));
    const segs = pieces.map((p) => {
      const z = p.points.reduce((s, q) => s + q[2], 0) / Math.max(p.points.length, 1);
      return { z, d: polyline(p.points.map((q) => map(planXY(q)))), stroke: mixHex(color, '#ffffff', 0.55 * (z / zMax)) };
    });
    segs.sort((a, b2) => a.z - b2.z);
    const first = pieces[0];
    const last = pieces[pieces.length - 1];
    return {
      segs,
      start: map(planXY([first.start[0], first.start[1], first.start[2]])),
      end: map(planXY([last.end[0], last.end[1], last.end[2]])),
      elevated: zMax > (heightStep > 0 ? heightStep / 2 : 1)
    };
  });
</script>

<svg class="tmp" {width} {height} viewBox="0 0 {width} {height}" aria-hidden="true">
  {#if drawn}
    {#each drawn.segs as s, i (i)}
      {#if drawn.elevated}
        <path d={s.d} stroke="#0e151d" stroke-width="6.5" fill="none" stroke-linecap="butt" stroke-linejoin="round" />
      {/if}
      <path d={s.d} stroke={s.stroke} stroke-width="3" fill="none" stroke-linecap="round" stroke-linejoin="round" />
    {/each}
    <circle cx={drawn.start.x} cy={drawn.start.y} r="3.6" fill="#0e151d" stroke="#f4f9fd" stroke-width="1.6" />
    {#if !plan?.closed}
      <rect x={drawn.end.x - 3} y={drawn.end.y - 3} width="6" height="6" rx="1.5" fill="#f4f9fd" />
    {/if}
  {/if}
</svg>

<style>
  .tmp {
    display: block;
    width: 100%;
    height: auto;
  }
</style>
