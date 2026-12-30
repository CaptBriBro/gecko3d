<script lang="ts">
  import type { SceneryMap } from '$lib/models/scenery';

  // The design seen from above, ready before the 3D.
  let { map }: { map: SceneryMap } = $props();
  const points = (l: [number, number][]) => l.map(([x, y]) => `${x},${-y}`).join(' ');
  let all = $derived([...map.outline, ...(map.pieces ?? []).flatMap((p) => p.line)]);
  let box = $derived.by(() => {
    const x = all.map((p) => p[0]), y = all.map((p) => -p[1]);
    const x0 = Math.min(...x), y0 = Math.min(...y), w = Math.max(...x) - x0, h = Math.max(...y) - y0, m = 0.05 * Math.max(w, h);
    return { x: x0 - m, y: y0 - m, w: w + 2 * m, h: h + 2 * m, unit: Math.max(w, h) / 300 };
  });
  const FILL: Record<string, string> = { road: '#857c70', fountain: '#6fb7d6', bench: '#b98a55', lamp: '#f1d27a', tree: '#5f9a4c' };
</script>

<svg viewBox="{box.x} {box.y} {box.w} {box.h}" role="img" aria-label="Vista dall’alto" style="--u:{box.unit}">
  <polygon points={points(map.outline)} class="ground" class:paved={!!map.pieces} />
  {#each map.levels ?? [] as l (l.z)}{#each l.lines as line, i (i)}<polyline points={points(line)} class="level" />{/each}{/each}
  {#if map.path}<polyline points={points(map.path.line)} class="path" style="stroke-width:{map.path.width}" />{/if}
  {#each map.pads ?? [] as p (p.label)}<polygon points={points(p.line)} class="pad" />{/each}
  {#each map.rails ?? [] as r, i (i)}<polyline points={points(r.line)} class={r.tunnel ? 'rail under' : 'rail'} style="stroke-width:{r.width}" />{/each}
  {#if map.cave}<polygon points={points(map.cave)} class="cave" />{/if}
  {#each map.seams?.x ?? [] as x (x)}<line x1={x} x2={x} y1={box.y} y2={box.y + box.h} class="seam" />{/each}
  {#each map.seams?.y ?? [] as y (y)}<line y1={-y} y2={-y} x1={box.x} x2={box.x + box.w} class="seam" />{/each}
  {#each map.trees ?? [] as t, i (i)}<circle cx={t.x} cy={-t.y} r={t.r} fill={FILL.tree} class="tree" />{/each}
  {#each map.pieces ?? [] as p, i (i)}<polygon points={points(p.line)} fill={FILL[p.kind] ?? '#999'} class="tree" />{/each}
</svg>

<style>
  svg { width: 100%; height: 100%; }
  .ground { fill: #56713f; stroke: #a9c48a; stroke-width: calc(1.2 * var(--u)); }
  .paved { fill: #6f695f; stroke: #b8ae9d; }
  .level { fill: none; stroke: #b9d398; stroke-width: calc(0.7 * var(--u)); opacity: 0.6; }
  .path { fill: none; stroke: #c9ab78; stroke-linecap: round; stroke-linejoin: round; opacity: 0.85; }
  .pad { fill: #e0cf9f; stroke: #7a6a42; stroke-width: calc(1 * var(--u)); }
  .rail { fill: none; stroke: #8a6a44; opacity: 0.9; }
  .under { stroke: #17130f; opacity: 0.6; }
  .cave { fill: #17130faa; stroke: #0b0907; stroke-width: calc(1 * var(--u)); }
  .seam { stroke: #fff; stroke-width: calc(1 * var(--u)); stroke-dasharray: calc(5 * var(--u)); opacity: 0.7; }
  .tree { stroke: #1d2a17; stroke-width: calc(0.8 * var(--u)); opacity: 0.88; }
</style>
