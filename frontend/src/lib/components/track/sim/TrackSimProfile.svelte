<script lang="ts">
  // Elevation profile of the circuit with the speed curve, problem zones and the train position.
  import { SEVERITY_COLOR, fmtSpeed, issueSegments, type SimResult } from '$lib/editor/trackSim';

  let {
    result,
    trackS,
    height = 150,
    onSeek
  }: {
    result: SimResult;
    /** track position of the lead car (cursor) */
    trackS: number;
    height?: number;
    onSeek: (trackS: number) => void;
  } = $props();

  const W = 640;
  const PAD = { l: 34, r: 40, t: 10, b: 20 };
  let H = $derived(height);
  let prof = $derived(result.profile);
  let len = $derived(Math.max(1, result.length));
  let zMin = $derived(Math.min(0, ...prof.z));
  let zMax = $derived(Math.max(zMin + 10, ...prof.z));
  let vMax = $derived(Math.max(1, ...prof.v) * 1.1);
  let x = $derived((s: number) => PAD.l + ((W - PAD.l - PAD.r) * s) / len);
  let yz = $derived((z: number) => H - PAD.b - ((H - PAD.t - PAD.b) * (z - zMin)) / (zMax - zMin));
  let yv = $derived((v: number) => H - PAD.b - ((H - PAD.t - PAD.b) * v) / vMax);
  let zPath = $derived(prof.s.map((s, i) => `${i ? 'L' : 'M'}${x(s).toFixed(1)},${yz(prof.z[i]).toFixed(1)}`).join(''));
  let zArea = $derived(`${zPath}L${x(prof.s[prof.s.length - 1] ?? 0).toFixed(1)},${H - PAD.b}L${x(0).toFixed(1)},${H - PAD.b}Z`);
  let vPath = $derived(prof.s.map((s, i) => `${i ? 'L' : 'M'}${x(s).toFixed(1)},${yv(prof.v[i]).toFixed(1)}`).join(''));
  let segs = $derived(issueSegments(result.issues, result.length, result.closed, 8));
  let pieceTicks = $derived(result.piece_starts.slice(1));
  let zTicks = $derived([zMin, (zMin + zMax) / 2, zMax]);

  function key(e: KeyboardEvent) {
    const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    onSeek(Math.max(0, Math.min(len, trackS + d * (e.shiftKey ? 100 : 20))));
  }

  function click(e: MouseEvent) {
    const svg = e.currentTarget as SVGSVGElement;
    const r = svg.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W;
    const s = ((px - PAD.l) / (W - PAD.l - PAD.r)) * len;
    onSeek(Math.max(0, Math.min(len, s)));
  }
</script>

<div class="tsp">
  <div class="tsp-legend">
    <span><i class="sw z"></i>quota binario</span>
    <span><i class="sw v"></i>velocità{result.summary.gravity ? ' (gravità + attrito)' : ' (costante)'}</span>
    <span><i class="sw e"></i>errore</span>
    <span><i class="sw w"></i>avviso</span>
  </div>
  <svg viewBox="0 0 {W} {H}" preserveAspectRatio="none" style="height:{H}px" onclick={click} onkeydown={key} tabindex="0"
       role="slider" aria-valuemin={0} aria-valuemax={Math.round(len)} aria-valuenow={Math.round(trackS)}
       aria-label="Profilo altimetrico e velocità: clic o frecce per spostare il convoglio">
    {#each segs as g, i (i)}
      <rect x={x(g.from)} y={PAD.t} width={Math.max(2, x(g.to) - x(g.from))} height={H - PAD.t - PAD.b} fill={SEVERITY_COLOR[g.severity]} opacity="0.22" />
    {/each}
    {#each pieceTicks as s, i (i)}
      <line x1={x(s)} x2={x(s)} y1={PAD.t} y2={H - PAD.b} stroke="#33475b" stroke-dasharray="2 3" />
    {/each}
    <path d={zArea} fill="#4f7b9e" opacity="0.35" />
    <path d={zPath} fill="none" stroke="#8fc2ea" stroke-width="1.6" />
    <path d={vPath} fill="none" stroke="#7be0a6" stroke-width="1.4" />
    {#each zTicks as z, i (i)}
      <text x={PAD.l - 4} y={yz(z) + 3} text-anchor="end" class="ax">{Math.round(z)}</text>
    {/each}
    <text x={W - PAD.r + 4} y={yv(vMax / 1.1) + 3} class="ax v">{fmtSpeed(vMax / 1.1)}</text>
    <text x={W - PAD.r + 4} y={H - PAD.b} class="ax v">0</text>
    <text x={PAD.l} y={H - 5} class="ax">0</text>
    <text x={W - PAD.r} y={H - 5} text-anchor="end" class="ax">{Math.round(len)} mm</text>
    <line x1={x(trackS)} x2={x(trackS)} y1={PAD.t - 4} y2={H - PAD.b} stroke="#ffe08a" stroke-width="2" />
  </svg>
</div>

<style>
  .tsp {
    background: #111922;
    border: 1px solid #253445;
    border-radius: 8px;
    padding: 6px 6px 2px;
  }
  .tsp svg {
    width: 100%;
    display: block;
    cursor: crosshair;
  }
  .tsp-legend {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    font-size: 10px;
    color: #9fb4c9;
    margin-bottom: 2px;
  }
  .sw {
    display: inline-block;
    width: 12px;
    height: 3px;
    margin-right: 4px;
    vertical-align: middle;
    border-radius: 2px;
  }
  .sw.z {
    background: #8fc2ea;
  }
  .sw.v {
    background: #7be0a6;
  }
  .sw.e {
    background: #ff5b5b;
  }
  .sw.w {
    background: #f5b342;
  }
  .ax {
    font-size: 9px;
    fill: #7f95aa;
  }
  .ax.v {
    fill: #7be0a6;
  }
</style>
