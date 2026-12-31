<script lang="ts">
  // Electrical schematic: real symbols, parts you can drag and turn, wires drawn pin to pin.
  // Wires are not stored: they are drawn from the project's nets, the only list of connections.
  import SchematicSymbol from './SchematicSymbol.svelte';
  import type { Project, Endpoint, Net } from '$lib/models/project';
  import type { FirmwareLibrary, DeviceStates, PinState } from '$lib/models/firmware';
  import { endpointKey } from '$lib/models/schematic';
  import { deviceDef } from '$lib/editor/firmwarePlan';
  import { buildSymbol, symbolKind, pinsAt, boundsAt, snap, type Place, type SheetPin } from '$lib/editor/schematicSymbols';
  import { autoPlace, netStyle, route, sheetBounds, step, type Item } from '$lib/editor/schematicRoute';

  let {
    project, library = null, selectedPin = '', selectedNet = '', states = {}, pinStates = [], busy = false,
    onPin, onConnect, onNet, onPlace,
  }: {
    project: Project; library?: FirmwareLibrary | null; selectedPin?: string; selectedNet?: string;
    states?: DeviceStates; pinStates?: PinState[]; busy?: boolean;
    onPin: (e: Endpoint) => void; onConnect: (a: Endpoint, b: Endpoint) => void; onNet: (id: string) => void;
    onPlace: (places: Record<string, Place>) => void;
  } = $props();

  let svg: SVGSVGElement | undefined = $state();
  let labels = $state(false);
  let chosen = $state('');
  let moving = $state<{ id: string; at: Place } | null>(null);
  let wire = $state<{ from: Endpoint; x: number; y: number; px: number; py: number; moved: boolean } | null>(null);
  let view = $state<[number, number, number, number] | null>(null);

  const items = $derived.by(() => project.instances.flatMap((i): (Item & { label: string; color: string })[] => {
    const c = project.components.find((x) => x.id === i.component_id);
    if (!c) return [];
    const def = deviceDef(library, project, i.id);
    const kind = symbolKind(c, def?.visual.kind ?? null, def?.model ?? null);
    return [{ id: i.id, label: i.label, color: def?.visual.color ?? '#ffd27a', sym: buildSymbol(c, kind, c.name.split(' (')[0], i.label) }];
  }));
  const kindOf = (e: Endpoint) => {
    const i = project.instances.find((x) => x.id === e.instance_id);
    return project.components.find((c) => c.id === i?.component_id)?.pins.find((p) => p.number === e.pin)?.kind;
  };
  const saved = $derived((project.schematic ?? {}) as Record<string, Place>);
  const places = $derived.by(() => {
    const at = autoPlace(items, project.nets, saved, kindOf);
    if (moving) at[moving.id] = moving.at;
    return at;
  });
  const netFor = $derived(new Map(project.nets.flatMap((n) => n.endpoints.map((e) => [endpointKey(e), n] as const))));
  const sheetPins = $derived(new Map(items.filter((i) => places[i.id]).flatMap((i) => pinsAt(i.sym, places[i.id], i.id)).map((p) => [endpointKey({ instance_id: p.instance, pin: p.number }), p] as const)));
  const bodies = $derived(items.filter((i) => places[i.id]).map((i) => boundsAt(i.sym, places[i.id], 'core')));
  const drawn = $derived(project.nets.map((n) => {
    const pins = n.endpoints.map((e) => sheetPins.get(endpointKey(e))).filter((p): p is SheetPin => !!p);
    const style = netStyle(n, kindOf, labels);
    return { net: n, style, pins, ...(style === 'wire' ? route(pins, bodies) : { paths: [], dots: [] }) };
  }));

  // live voltages on the board pins the program drives
  const volts = $derived.by(() => {
    const byName = new Map(pinStates.map((p) => [p.name, p]));
    const out: { net: Net; x: number; y: number; text: string; dir: SheetPin['dir'] }[] = [];
    for (const n of project.nets) for (const e of n.endpoints) {
      const i = project.instances.find((x) => x.id === e.instance_id);
      const pin = project.components.find((c) => c.id === i?.component_id)?.pins.find((p) => p.number === e.pin);
      const s = pin && byName.get(pin.name), at = sheetPins.get(endpointKey(e));
      if (!s || !at) continue;
      const q = step(at, at.dir, 4);
      out.push({ net: n, x: q.x, y: q.y, dir: at.dir, text: s.mode === 'PWM' && s.duty !== null ? `PWM ${Math.round(s.duty * 100)}%` : `${s.volts.toFixed(2)} V` });
      break;
    }
    return out;
  });

  function fit() {
    const [a, b, c, d] = sheetBounds(items, places);
    view = [a - 40, b - 40, Math.max(240, c - a + 80), Math.max(180, d - b + 80)];
  }
  $effect(() => { if (!view && items.length) fit(); });
  const vb = $derived<[number, number, number, number]>(view ?? [-100, -80, 200, 160]);

  function point(ev: { clientX: number; clientY: number }) {
    const m = svg?.getScreenCTM();
    if (!svg || !m) return { x: 0, y: 0 };
    const p = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(m.inverse());
    return { x: p.x, y: p.y };
  }
  const decode = (k: string): Endpoint => { const [instance_id, pin] = JSON.parse(k); return { instance_id, pin }; };
  /** every symbol where it is drawn now, so moving one part never makes the auto-placed ones jump */
  const all = (patch: Record<string, Place> = {}) => Object.fromEntries(Object.entries({ ...places, ...patch }).map(([k, v]) => [k, { x: snap(v.x), y: snap(v.y), rotation: v.rotation }]));

  let drag: { id: string; start: Place; px: number; py: number; moved: boolean } | null = null;
  let pan: { px: number; py: number; vb: [number, number, number, number] } | null = null;

  function down(ev: PointerEvent) {
    if (ev.button !== 0 || !svg) return;
    const t = ev.target as Element;
    const p = point(ev);
    const pin = t.closest('[data-pin]')?.getAttribute('data-pin');
    const inst = t.closest('[data-instance]')?.getAttribute('data-instance');
    svg.setPointerCapture(ev.pointerId);
    if (pin) {
      if (busy) return;
      const at = sheetPins.get(pin);
      wire = { from: decode(pin), x: at?.x ?? p.x, y: at?.y ?? p.y, px: p.x, py: p.y, moved: false };
    } else if (inst && places[inst]) {
      chosen = inst;
      drag = { id: inst, start: places[inst], px: p.x, py: p.y, moved: false };
    } else {
      chosen = '';
      pan = { px: ev.clientX, py: ev.clientY, vb: [vb[0], vb[1], vb[2], vb[3]] };
    }
  }
  function move(ev: PointerEvent) {
    const p = point(ev);
    if (wire) { wire = { ...wire, px: p.x, py: p.y, moved: wire.moved || Math.hypot(p.x - wire.x, p.y - wire.y) > 6 }; return; }
    if (drag) {
      const dx = p.x - drag.px, dy = p.y - drag.py;
      if (!drag.moved && Math.hypot(dx, dy) < 3) return;
      drag.moved = true;
      moving = { id: drag.id, at: { ...drag.start, x: snap(drag.start.x + dx), y: snap(drag.start.y + dy) } };
      return;
    }
    if (pan && svg) {
      const k = vb[2] / svg.clientWidth;
      view = [pan.vb[0] - (ev.clientX - pan.px) * k, pan.vb[1] - (ev.clientY - pan.py) * k, pan.vb[2], pan.vb[3]];
    }
  }
  function up(ev: PointerEvent) {
    if (wire) {
      const target = document.elementFromPoint(ev.clientX, ev.clientY)?.closest('[data-pin]')?.getAttribute('data-pin');
      const from = wire.from, moved = wire.moved;
      wire = null;
      if (target && target !== endpointKey(from)) onConnect(from, decode(target));
      else if (!moved) onPin(from);
    } else if (drag) {
      if (drag.moved && moving) onPlace(all({ [drag.id]: moving.at }));
      else moving = null;
      drag = null;
    }
    pan = null;
  }
  // the saved positions came back: stop drawing the dragged copy
  $effect(() => { void saved; if (!busy) moving = null; });

  function zoom(f: number, cx = vb[0] + vb[2] / 2, cy = vb[1] + vb[3] / 2) {
    const w = Math.min(6000, Math.max(80, vb[2] * f)), h = (vb[3] * w) / vb[2];
    view = [cx - ((cx - vb[0]) * w) / vb[2], cy - ((cy - vb[1]) * h) / vb[3], w, h];
  }
  $effect(() => {
    if (!svg) return;
    const el = svg;
    const wheel = (ev: WheelEvent) => { ev.preventDefault(); const p = point(ev); zoom(ev.deltaY > 0 ? 1.15 : 1 / 1.15, p.x, p.y); };
    el.addEventListener('wheel', wheel, { passive: false });
    return () => el.removeEventListener('wheel', wheel);
  });
  function rotate() {
    const at = places[chosen];
    if (at) onPlace(all({ [chosen]: { ...at, rotation: ((at.rotation + 90) % 360) as Place['rotation'] } }));
  }
  function keys(ev: KeyboardEvent) {
    if ((ev.key === 'r' || ev.key === 'R') && chosen && !busy) { ev.preventDefault(); rotate(); }
    else if (ev.key === 'Escape') { wire = null; chosen = ''; }
  }
  function tidy() {
    if (confirm('Rimettere tutti i simboli nella disposizione automatica?')) onPlace(all(autoPlace(items, project.nets, {}, kindOf)));
  }
  const wirePath = $derived(wire ? `M${wire.x} ${wire.y} H${wire.px} V${wire.py}` : '');
  const dim = (n: Net) => (selectedNet && selectedNet !== n.id ? 0.25 : 1);
  const labelAt = (p: SheetPin) => step(p, p.dir, 10);
  /** ground symbol: out of the pin, then three bars; pins facing up get it upside down instead of over the part */
  function ground(p: SheetPin) {
    const q = labelAt(p);
    if (p.dir === 'l' || p.dir === 'r') {
      // sideways, so it stays inside its own row of pins
      const s = p.dir === 'r' ? 1 : -1, x = q.x;
      return `M${p.x} ${p.y} L${x} ${q.y} M${x} ${q.y - 5} V${q.y + 5} M${x + 3 * s} ${q.y - 3.3} V${q.y + 3.3} M${x + 6 * s} ${q.y - 1.6} V${q.y + 1.6}`;
    }
    const s = p.dir === 'u' ? -1 : 1, y = q.y + 5 * s;
    return `M${p.x} ${p.y} L${q.x} ${q.y} V${y} M${q.x - 6} ${y} H${q.x + 6} M${q.x - 4} ${y + 3 * s} H${q.x + 4} M${q.x - 2} ${y + 6 * s} H${q.x + 2}`;
  }
</script>

<div class="sheet">
  <div class="tools" role="toolbar" aria-label="Comandi dello schema">
    <button type="button" onclick={fit}>Adatta</button>
    <button type="button" aria-label="Ingrandisci" onclick={() => zoom(1 / 1.3)}>+</button>
    <button type="button" aria-label="Rimpicciolisci" onclick={() => zoom(1.3)}>−</button>
    <button type="button" disabled={!chosen || busy} onclick={rotate} title="Tasto R">Ruota</button>
    <button type="button" disabled={busy || !items.length} onclick={tidy}>Riordina</button>
    <label class="check"><input type="checkbox" bind:checked={labels} /> Etichette al posto dei fili</label>
  </div>
  <!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions (drawing surface; every pin is also a focusable button) -->
  <svg bind:this={svg} viewBox={vb.join(' ')} preserveAspectRatio="xMidYMid meet" tabindex="0" role="application"
    aria-label="Schema elettrico: trascina i simboli, tira un filo da un pin all'altro"
    onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={up} onkeydown={keys}>
    <defs>
      <pattern id="sch-grid" width="10" height="10" patternUnits="userSpaceOnUse"><circle cx="0" cy="0" r=".55" fill="#4a5f72" /></pattern>
      <filter id="sch-glow" x="-1" y="-1" width="3" height="3"><feGaussianBlur stdDeviation="4" /></filter>
    </defs>
    <rect x={vb[0]} y={vb[1]} width={vb[2]} height={vb[3]} fill="var(--paper)" />
    <rect x={vb[0]} y={vb[1]} width={vb[2]} height={vb[3]} fill="url(#sch-grid)" />

    {#each drawn as d (d.net.id)}
      <!-- svelte-ignore a11y_click_events_have_key_events (nets are also listed beside the sheet) -->
      <g class="net" opacity={dim(d.net)} style:--net={d.net.color} role="presentation" onclick={() => onNet(d.net.id)}>
        {#each d.paths as p, k (k)}<path class="hit" d={p} /><path class="wire" class:chosen={selectedNet === d.net.id} d={p} />{/each}
        {#each d.dots as [x, y], k (k)}<circle class="dot" cx={x} cy={y} r="2.4" />{/each}
        {#if d.style === 'ground'}
          {#each d.pins as p, k (k)}<path class="wire" d={ground(p)} />{/each}
        {:else if d.style === 'power'}
          {#each d.pins as p, k (k)}{@const q = labelAt(p)}
            <path class="wire" d={`M${p.x} ${p.y} L${q.x} ${q.y}`} />
            <text class="flag" x={q.x + (p.dir === 'r' ? 3 : p.dir === 'l' ? -3 : 0)} y={q.y + (p.dir === 'u' ? -4 : p.dir === 'd' ? 6 : 0)}
              text-anchor={p.dir === 'r' ? 'start' : p.dir === 'l' ? 'end' : 'middle'}>{d.net.name.slice(0, 14)}</text>
          {/each}
        {/if}
      </g>
    {/each}

    {#each items as it (it.id)}
      {#if places[it.id]}
        <SchematicSymbol id={it.id} label={it.label} sym={it.sym} at={places[it.id]} color={it.color} selected={chosen === it.id} {selectedPin}
          sim={states[it.id] ?? null} netOf={(pin) => netFor.get(endpointKey({ instance_id: it.id, pin }))}
          onPin={(pin) => onPin({ instance_id: it.id, pin })} />
      {/if}
    {/each}

    {#each volts as v, k (k)}
      <text class="volt" x={v.x} y={v.y - 5} text-anchor={v.dir === 'l' ? 'end' : 'start'}>{v.text}</text>
    {/each}
    {#if wire}<path class="drawing" d={wirePath} />{/if}
    {#if !items.length}<text class="empty" x="0" y="0" text-anchor="middle">Aggiungi componenti dal menu Elettronica.</text>{/if}
  </svg>
</div>

<style>
  .sheet { --paper: #131c25; --paper-2: #1e2b37; --ink: #d5e2ec; display: flex; flex-direction: column; gap: 6px; }
  .tools { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .check { display: flex; align-items: center; gap: 5px; font-size: 12px; }
  svg { display: block; width: 100%; height: min(68vh, 640px); border: 1px solid #405268; border-radius: 7px; background: var(--paper); touch-action: none; user-select: none; outline: none; }
  svg:focus-visible { border-color: #69c7b2; }
  .wire { fill: none; stroke: var(--net); stroke-width: 1.4; stroke-linejoin: round; pointer-events: none; }
  .wire.chosen { stroke-width: 2.6; }
  .hit { fill: none; stroke: transparent; stroke-width: 8; cursor: pointer; }
  .dot { fill: var(--net); pointer-events: none; }
  .flag { fill: var(--net); font: 650 7px ui-sans-serif, system-ui, sans-serif; dominant-baseline: middle; pointer-events: none; }
  .volt { fill: #ffd27a; font: 600 6.5px ui-monospace, monospace; pointer-events: none; }
  .drawing { fill: none; stroke: #fff; stroke-width: 1.2; stroke-dasharray: 4 3; pointer-events: none; }
  .empty { fill: #9eb4c9; font: 12px ui-sans-serif, system-ui, sans-serif; }
</style>
