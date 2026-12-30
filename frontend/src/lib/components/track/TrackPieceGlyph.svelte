<script lang="ts">
  import type { TrackPoint } from '$lib/models/track';
  import { boundsOf, planXY, polyline, sideProfile } from '$lib/editor/trackPlan';

  // Mini drawing of one piece from its catalogue centreline:
  // plan view on top (start dot, end arrow), side elevation strip below.
  let {
    points,
    color = '#69c7b2',
    width = 96,
    planHeight = 46,
    sideHeight = 18,
    showSide = true
  }: {
    points: TrackPoint[];
    color?: string;
    width?: number;
    planHeight?: number;
    sideHeight?: number;
    showSide?: boolean;
  } = $props();

  const PAD = 6;

  function fit(pts: { x: number; y: number }[], w: number, h: number, minSpan: number) {
    const b = boundsOf(pts);
    const spanX = Math.max(b.maxX - b.minX, minSpan);
    const spanY = Math.max(b.maxY - b.minY, minSpan);
    const k = Math.min((w - 2 * PAD) / spanX, (h - 2 * PAD) / spanY);
    const cx = (b.minX + b.maxX) / 2;
    const cy = (b.minY + b.maxY) / 2;
    return pts.map((p) => ({ x: w / 2 + (p.x - cx) * k, y: h / 2 + (p.y - cy) * k }));
  }

  let plan = $derived(points.length > 1 ? fit(points.map(planXY), width, planHeight, 20) : []);
  let side = $derived.by(() => {
    if (points.length < 2) return [];
    const prof = sideProfile(points);
    const zs = prof.map((p) => p.y);
    const flat = Math.max(...zs) - Math.min(...zs) < 0.5;
    if (flat) {
      const xs = prof.map((p) => p.x);
      const minX = Math.min(...xs);
      const maxX = Math.max(...xs) || 1;
      return prof.map((p) => ({ x: PAD + ((p.x - minX) / (maxX - minX || 1)) * (width - 2 * PAD), y: sideHeight - 5 }));
    }
    return fit(prof, width, sideHeight + 4, 4).map((p) => ({ x: p.x, y: p.y - 2 }));
  });
  let arrow = $derived.by(() => {
    const n = plan.length;
    if (n < 2) return '';
    const a = plan[n - 2];
    const b = plan[n - 1];
    const ang = Math.atan2(b.y - a.y, b.x - a.x);
    const s = 4.5;
    const l = { x: b.x - s * Math.cos(ang - 0.5), y: b.y - s * Math.sin(ang - 0.5) };
    const r = { x: b.x - s * Math.cos(ang + 0.5), y: b.y - s * Math.sin(ang + 0.5) };
    return `M${l.x.toFixed(1)} ${l.y.toFixed(1)} L${b.x.toFixed(1)} ${b.y.toFixed(1)} L${r.x.toFixed(1)} ${r.y.toFixed(1)}`;
  });
</script>

<svg class="tpg" width={width} height={planHeight + (showSide ? sideHeight : 0)} aria-hidden="true">
  {#if plan.length}
    <path d={polyline(plan)} stroke={color} stroke-opacity=".22" stroke-width="7" fill="none" stroke-linecap="round" stroke-linejoin="round" />
    <path d={polyline(plan)} stroke={color} stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round" />
    <circle cx={plan[0].x} cy={plan[0].y} r="2.6" fill="#101820" stroke={color} stroke-width="1.4" />
    <path d={arrow} stroke={color} stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round" />
  {/if}
  {#if showSide && side.length}
    <g transform="translate(0 {planHeight})">
      <line x1={PAD - 2} x2={width - PAD + 2} y1={sideHeight - 2} y2={sideHeight - 2} stroke="#3a4d61" stroke-width="1" />
      <path d={polyline(side)} stroke="#9fb8cf" stroke-width="1.4" fill="none" stroke-linecap="round" stroke-linejoin="round" />
    </g>
  {/if}
</svg>

<style>
  .tpg {
    display: block;
    overflow: visible;
  }
</style>
