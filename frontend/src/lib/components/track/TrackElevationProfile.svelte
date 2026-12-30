<script lang="ts">
  import type { TrackPlan } from '$lib/models/track';
  import { elevationProfile, levelsFor } from '$lib/editor/trackPlan';

  // Elevation profile of the circuit: distance along the track → deck height.
  // Horizontal guides at every support level; hover shows piece and height.
  let {
    plan,
    color = '#69c7b2',
    heightStep = 0,
    selected = -1,
    height = 110,
    onSelect
  }: {
    plan: TrackPlan | null;
    color?: string;
    heightStep?: number;
    selected?: number;
    height?: number;
    onSelect?: (index: number) => void;
  } = $props();

  const M = { l: 34, r: 8, t: 8, b: 16 };
  let width = $state(360);
  let hover = $state<{ x: number; d: number; z: number; piece: number } | null>(null);

  let profile = $derived(elevationProfile(plan));
  let total = $derived(profile.samples.length ? profile.samples[profile.samples.length - 1].d : 0);
  let zMaxRaw = $derived(Math.max(0, ...profile.samples.map((s) => s.z)));
  let zMin = $derived(Math.min(0, ...profile.samples.map((s) => s.z)));
  let zMax = $derived.by(() => {
    const step = heightStep > 0 ? heightStep : 10;
    return Math.max(step * 2, Math.ceil((zMaxRaw + 0.01) / step) * step);
  });
  let iw = $derived(Math.max(10, width - M.l - M.r));
  let ih = $derived(Math.max(10, height - M.t - M.b));
  const sx = (d: number) => M.l + (total > 0 ? (d / total) * iw : 0);
  const sy = (z: number) => M.t + ih - ((z - zMin) / Math.max(zMax - zMin, 1)) * ih;

  let line = $derived(profile.samples.map((s, i) => `${i ? 'L' : 'M'}${sx(s.d).toFixed(1)} ${sy(s.z).toFixed(1)}`).join(' '));
  let area = $derived(
    profile.samples.length ? `${line} L${sx(total).toFixed(1)} ${sy(zMin).toFixed(1)} L${sx(0).toFixed(1)} ${sy(zMin).toFixed(1)} Z` : ''
  );
  let guides = $derived.by(() => {
    const step = heightStep > 0 ? heightStep : 10;
    const n = Math.round((zMax - zMin) / step);
    const every = Math.max(1, Math.ceil(n / 5));
    const out: { z: number; label: string; major: boolean }[] = [];
    for (let i = 0; i <= n; i++) {
      const z = zMin + i * step;
      out.push({ z, label: heightStep > 0 ? `${levelsFor(z, heightStep)}` : `${Math.round(z)}`, major: i % every === 0 });
    }
    return out;
  });
  let pieceSpans = $derived(
    profile.joints.slice(0, -1).map((j, i) => ({ index: j.piece, from: j.d, to: profile.joints[i + 1]?.d ?? j.d }))
  );

  function onMove(e: PointerEvent) {
    const r = (e.currentTarget as SVGElement).getBoundingClientRect();
    const x = e.clientX - r.left;
    if (!profile.samples.length || total <= 0) return;
    const d = Math.min(total, Math.max(0, ((x - M.l) / iw) * total));
    let best = profile.samples[0];
    for (const s of profile.samples) if (Math.abs(s.d - d) < Math.abs(best.d - d)) best = s;
    hover = { x: sx(best.d), d: best.d, z: best.z, piece: best.piece };
  }
  function onClick() {
    if (hover && onSelect) onSelect(hover.piece);
  }
</script>

<div class="tep" bind:clientWidth={width} style="height:{height}px">
  {#if profile.samples.length > 1}
    <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
    <svg
      {width}
      {height}
      role="img"
      aria-label="Profilo altimetrico del circuito, quota massima {Math.round(zMaxRaw)} mm"
      onpointermove={onMove}
      onpointerleave={() => (hover = null)}
      onclick={onClick}
    >
      {#each pieceSpans as span (span.index)}
        {#if span.index === selected}
          <rect x={sx(span.from)} y={M.t} width={Math.max(1, sx(span.to) - sx(span.from))} height={ih} fill="#ffd166" fill-opacity=".08" />
        {/if}
      {/each}
      {#each guides as g (g.z)}
        <line x1={M.l} x2={M.l + iw} y1={sy(g.z)} y2={sy(g.z)} stroke={g.z === 0 ? '#4a6178' : '#22323f'} stroke-width="1" />
        {#if g.major}
          <text x={M.l - 5} y={sy(g.z) + 3} text-anchor="end" class="tep-tick">{g.label}</text>
        {/if}
      {/each}
      <text x={M.l + 4} y={M.t + 9} class="tep-axis">{heightStep > 0 ? `quota in livelli (${heightStep} mm)` : 'quota in mm'}</text>
      {#each profile.joints as j, i (i)}
        <line x1={sx(j.d)} x2={sx(j.d)} y1={M.t} y2={M.t + ih} stroke="#1f2e3c" stroke-width="1" />
      {/each}
      <path d={area} fill={color} fill-opacity=".16" />
      <path d={line} stroke={color} stroke-width="2" fill="none" stroke-linejoin="round" />
      {#each profile.joints as j, i (i)}
        <circle cx={sx(j.d)} cy={sy(j.z)} r="3" fill="#0f1720" stroke={color} stroke-width="1.5" />
      {/each}
      <text x={M.l} y={height - 3} class="tep-tick">0</text>
      <text x={M.l + iw} y={height - 3} class="tep-tick" text-anchor="end">{Math.round(total)} mm di percorso</text>
      {#if hover}
        <line x1={hover.x} x2={hover.x} y1={M.t} y2={M.t + ih} stroke="#c9d8e7" stroke-width="1" stroke-dasharray="3 3" />
        <circle cx={hover.x} cy={sy(hover.z)} r="4" fill={color} stroke="#0f1720" stroke-width="2" />
      {/if}
    </svg>
    {#if hover}
      {@const name = plan?.pieces[hover.piece]?.label ?? ''}
      <div class="tep-tip" style="left:{Math.min(Math.max(hover.x, 70), width - 70)}px">
        <b>{hover.piece + 1}. {name}</b>
        <span>quota {Math.round(hover.z)} mm{heightStep > 0 ? ` · ${(hover.z / heightStep).toFixed(1)} liv.` : ''}</span>
      </div>
    {/if}
  {:else}
    <div class="tep-empty">Il profilo altimetrico compare quando il circuito ha dei pezzi.</div>
  {/if}
</div>

<style>
  .tep {
    position: relative;
    background: #0f1720;
    border: 1px solid #2c3e52;
    border-radius: 8px;
    overflow: hidden;
  }
  svg {
    display: block;
    cursor: crosshair;
  }
  .tep-tick {
    font-size: 9px;
    fill: #7f95ab;
  }
  .tep-axis {
    font-size: 8.5px;
    fill: #627a91;
  }
  .tep-tip {
    position: absolute;
    top: 6px;
    transform: translateX(-50%);
    display: flex;
    flex-direction: column;
    gap: 1px;
    padding: 4px 8px;
    background: #1b2734f0;
    border: 1px solid #3a4f66;
    border-radius: 6px;
    font-size: 10px;
    color: #c9d8e7;
    pointer-events: none;
    white-space: nowrap;
  }
  .tep-tip b {
    color: #eef6fc;
  }
  .tep-empty {
    height: 100%;
    display: grid;
    place-items: center;
    font-size: 10.5px;
    color: #6f879f;
    padding: 8px;
    text-align: center;
  }
</style>
