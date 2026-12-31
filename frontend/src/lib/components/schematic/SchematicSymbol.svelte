<script lang="ts">
  // One part on the schematic sheet: body, leads, pin hit areas, label and live simulation state.
  import type { Sym, Place } from '$lib/editor/schematicSymbols';
  import type { DeviceState } from '$lib/models/firmware';
  import { endpointKey } from '$lib/models/schematic';

  let {
    id, label, sym, at, color = '#ffd27a', selected = false, selectedPin = '', netOf, sim = null, onPin,
  }: {
    id: string; label: string; sym: Sym; at: Place; color?: string; selected?: boolean; selectedPin?: string;
    netOf: (pin: string) => { name: string; color: string } | undefined; sim?: DeviceState | null; onPin: (pin: string) => void;
  } = $props();

  const r = $derived(at.rotation);
  const lit = $derived(!!sim && sim.on && sim.brightness > 0.02 && !!sym.glow);
  const glowColor = $derived(sim?.color ?? color);
  const live = $derived.by(() => {
    if (!sim) return '';
    if (sim.value) return sim.value;
    if (sim.angle !== null) return `${Math.round(sim.angle)}°`;
    if (sim.rpm !== null) return `${Math.round(sim.rpm)} giri/min`;
    return '';
  });
  function key(e: KeyboardEvent, pin: string) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onPin(pin); } }
  const tagAt = (p: Sym['pins'][number]): [number, number] => [p.bx + (p.x - p.bx) / 2 + (p.dir === 'u' || p.dir === 'd' ? -6 : 0), p.by + (p.y - p.by) / 2 + (p.dir === 'l' || p.dir === 'r' ? -3 : 2)];
</script>

<g class="sym" class:selected class:damaged={sim?.damaged} data-instance={id} transform={`translate(${at.x} ${at.y}) rotate(${r})`}>
  {#if lit && sym.glow}
    <circle cx={sym.glow[0]} cy={sym.glow[1]} r={16} fill={glowColor} opacity={0.25 + 0.45 * Math.min(1, sim!.brightness)} filter="url(#sch-glow)" />
  {/if}
  {#if sym.box}
    <rect class="body" class:board={sym.kind === 'board'} x={sym.box[0]} y={sym.box[1]} width={sym.box[2]} height={sym.box[3]} rx="2" />
  {/if}
  {#each sym.pins as p (p.number)}
    <line class="lead" x1={p.bx} y1={p.by} x2={p.x} y2={p.y} />
  {/each}
  {#each sym.paths as p, k (k)}
    <path d={p.d} class:solid={p.solid} class:thick={p.thick} style:fill={p.solid && lit ? glowColor : undefined} />
  {/each}
  {#each sym.texts as t, k (k)}
    <text class={t.tone} transform={`translate(${t.x} ${t.y}) rotate(${-r})`} text-anchor={r === 180 ? (t.anchor === 'start' ? 'end' : t.anchor === 'end' ? 'start' : 'middle') : t.anchor} font-size={t.size}>{t.s}</text>
  {/each}
  {#each sym.pins as p (p.number)}
    {#if p.tag}{@const [tx, ty] = tagAt(p)}<text class="pin" transform={`translate(${tx} ${ty}) rotate(${-r})`} text-anchor="middle" font-size="6">{p.tag}</text>{/if}
  {/each}
  <text class="ref" transform={`translate(${sym.ref[0]} ${sym.ref[1]}) rotate(${-r})`} text-anchor={sym.ref[2]}>{label.length > 28 ? label.slice(0, 27) + '…' : label}</text>
  {#if live}
    <text class="live" transform={`translate(${sym.ref[0]} ${sym.ref[1] + 9}) rotate(${-r})`} text-anchor={sym.ref[2]}>{live}</text>
  {/if}
  {#each sym.pins as p (p.number)}
    {@const k = endpointKey({ instance_id: id, pin: p.number })}
    {@const net = netOf(p.number)}
    <circle class="tip" class:on={selectedPin === k} class:linked={!!net} cx={p.x} cy={p.y} r="3.6" style:--net={net?.color ?? '#8aa0b4'}
      data-pin={k} role="button" tabindex="0" aria-label={`${label}, pin ${p.full ?? p.name}, ${net ? 'rete ' + net.name : 'non collegato'}`}
      onkeydown={(e) => key(e, p.number)}><title>{p.full ?? p.name}{net ? ' · ' + net.name : ' · libero'}</title></circle>
  {/each}
</g>

<style>
  .sym { cursor: grab; }
  .sym :global(path), .lead { fill: none; stroke: var(--ink); stroke-width: 1.2; stroke-linecap: round; stroke-linejoin: round; }
  .sym path.solid { fill: var(--ink); }
  .sym path.thick { stroke-width: 2.4; }
  .body { fill: var(--paper-2); stroke: var(--ink); stroke-width: 1.2; }
  .body.board { fill: #173a33; stroke: #69c7b2; }
  .selected .body, .selected :global(path), .selected .lead { stroke: #8fe3cf; }
  .damaged .body, .damaged :global(path), .damaged .lead { stroke: #ff6b5e; }
  text { fill: var(--ink); font-family: ui-sans-serif, system-ui, sans-serif; pointer-events: none; user-select: none; dominant-baseline: middle; }
  text.muted { fill: #9eb4c9; }
  text.pin { fill: #c9d9e6; }
  text.ref { fill: #e8f1f7; font-size: 7.5px; font-weight: 650; }
  text.live { fill: #ffd27a; font-size: 6.5px; }
  .tip { fill: var(--paper); stroke: #8aa0b4; stroke-width: 1; cursor: crosshair; outline: none; }
  .tip.linked { fill: var(--net); stroke: var(--net); }
  .tip:hover, .tip:focus-visible { stroke: #fff; stroke-width: 1.6; r: 4.6; }
  .tip.on { fill: #fff; stroke: #69c7b2; stroke-width: 2; r: 5; }
</style>
