<script lang="ts">
  import type { Point, Profile } from '$lib/models/parametric';
  import { BRICK_LIMITS, type CastleCatalogEntry } from '$lib/models/castle';
  import { entryOutline, formatMm, polygonArea, snap as snapTo, type Pt2 } from '$lib/editor/castlePlan';
  import CadSketchCanvas from '../CadSketchCanvas.svelte';
  import CastleBrickGlyph from './CastleBrickGlyph.svelte';
  import CastleSlider from './CastleSlider.svelte';

  // Plan outline of a custom brick, drawn on the module grid. Reuses the CAD 2D
  // sketch canvas (drag vertices, "+" on an edge to add a point, Alt+clic to remove).
  let {
    outline,
    radius,
    module,
    length,
    depth,
    shapes = [],
    onChange
  }: {
    outline: Pt2[] | null | undefined;
    radius: number;
    module: number;
    /** current brick length/depth in modules (used by the rectangle template) */
    length: number;
    depth: number;
    shapes?: CastleCatalogEntry[];
    onChange: (patch: { outline?: Pt2[]; outline_radius?: number }) => void;
  } = $props();

  let fine = $state(false);
  let fitNonce = $state(1);
  let snapStep = $derived(fine ? module / 4 : module / 2);

  function rect(w: number, d: number): Pt2[] {
    return [
      [0, 0],
      [w, 0],
      [w, d],
      [0, d]
    ];
  }

  let templates = $derived.by(() => {
    const m = module;
    const L = Math.max(1, length) * m;
    const D = Math.max(1, depth) * m;
    const t: { id: string; label: string; pts: Pt2[] }[] = [
      { id: 't-rect', label: 'Rettangolo', pts: rect(L, D) },
      { id: 't-half', label: 'Mezzo', pts: rect(Math.max(m, L / 2), D) },
      { id: 't-l', label: 'Angolare L', pts: [[0, 0], [2 * m, 0], [2 * m, m], [m, m], [m, 2 * m], [0, 2 * m]] },
      { id: 't-wedge', label: 'Cuneo', pts: [[0, 0], [L, 0], [L - m / 2, D], [m / 2, D]] },
      { id: 't-hex', label: 'Esagono', pts: Array.from({ length: 6 }, (_, i) => [snapTo(m + m * Math.cos((i * Math.PI) / 3), m / 4), snapTo(m + m * Math.sin((i * Math.PI) / 3), m / 4)] as Pt2) },
      {
        id: 't-arc',
        label: 'Ad arco',
        pts: (() => {
          const R = 6 * m;
          const r = R - D;
          const a = L / R;
          const n = 6;
          const outer: Pt2[] = Array.from({ length: n + 1 }, (_, i) => {
            const t = -a / 2 + (a * i) / n;
            return [Number((R * Math.sin(t)).toFixed(2)), Number((R * Math.cos(t) - r).toFixed(2))] as Pt2;
          });
          const inner: Pt2[] = Array.from({ length: n + 1 }, (_, i) => {
            const t = a / 2 - (a * i) / n;
            return [Number((r * Math.sin(t)).toFixed(2)), Number((r * Math.cos(t) - r).toFixed(2))] as Pt2;
          });
          return [...outer, ...inner]; // orientation fixed by emit()
        })()
      }
    ];
    for (const s of shapes) {
      const o = entryOutline(s);
      if (o) t.push({ id: s.id, label: s.label, pts: o });
    }
    return t;
  });

  let points = $derived<Pt2[]>(outline && outline.length >= 3 ? outline : rect(Math.max(1, length) * module, Math.max(1, depth) * module));
  let profile = $derived<Profile>({ kind: 'polygon', points: points.map((p) => [p[0], p[1]] as Point) });

  let metrics = $derived.by(() => {
    const xs = points.map((p) => p[0]);
    const ys = points.map((p) => p[1]);
    const w = Math.max(...xs) - Math.min(...xs);
    const d = Math.max(...ys) - Math.min(...ys);
    return { w, d, area: Math.abs(polygonArea(points)) };
  });
  let selfCrossing = $derived(hasSelfIntersection(points));

  function hasSelfIntersection(pts: Pt2[]): boolean {
    const n = pts.length;
    const cross = (a: Pt2, b: Pt2, c: Pt2) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
    for (let i = 0; i < n; i++) {
      const a = pts[i];
      const b = pts[(i + 1) % n];
      for (let j = i + 2; j < n; j++) {
        if (i === 0 && j === n - 1) continue;
        const c = pts[j];
        const d = pts[(j + 1) % n];
        const d1 = cross(a, b, c);
        const d2 = cross(a, b, d);
        const d3 = cross(c, d, a);
        const d4 = cross(c, d, b);
        if (d1 * d2 < 0 && d3 * d4 < 0) return true;
      }
    }
    return false;
  }

  /** Keep CCW orientation (backend convention) and at most 64 points. */
  function emit(pts: Pt2[]) {
    let next = pts.slice(0, BRICK_LIMITS.outline_points.max).map((p) => [Number(p[0].toFixed(3)), Number(p[1].toFixed(3))] as Pt2);
    if (polygonArea(next) < 0) next = next.reverse();
    onChange({ outline: next });
  }

  function applyTemplate(pts: Pt2[]) {
    emit(pts);
    fitNonce++;
  }

  function removePoint(i: number) {
    if (points.length <= 3) return;
    emit(points.filter((_, k) => k !== i));
  }

  function setPoint(i: number, axis: 0 | 1, v: number) {
    if (!Number.isFinite(v)) return;
    emit(points.map((p, k) => (k === i ? (axis === 0 ? [v, p[1]] : [p[0], v]) : p) as Pt2));
  }
</script>

<div class="coe">
  <div class="coe-templates" role="group" aria-label="Forme di partenza">
    {#each templates as t (t.id)}
      <button type="button" title="Parti da: {t.label}" onclick={() => applyTemplate(t.pts)}>
        <CastleBrickGlyph shape="custom" outline={t.pts} size={40} />
        <span>{t.label}</span>
      </button>
    {/each}
  </div>

  <div class="coe-canvas">
    <CadSketchCanvas {profile} tool="select" snap={snapStep} snapEnabled={true} compact={false} {fitNonce} onChange={(p) => p.kind === 'polygon' && emit(p.points.map((q) => [q[0], q[1]] as Pt2))} />
  </div>
  <p class="coe-help">
    Trascina i <b>pallini pieni</b> per spostare gli angoli · clic sui <b>pallini vuoti</b> a metà lato per aggiungere un punto ·
    <b>Alt + clic</b> su un angolo per toglierlo. I punti si agganciano ogni {formatMm(snapStep, 1)}.
  </p>
  <div class="coe-row">
    <label class="check"><input type="checkbox" bind:checked={fine} /> Aggancio fine (¼ di modulo)</label>
    <span class="coe-size">{formatMm(metrics.w, 1)} × {formatMm(metrics.d, 1)} · {points.length} punti</span>
  </div>
  {#if selfCrossing}
    <p class="coe-warn" role="alert">I lati si incrociano: sposta un punto perché la sagoma non si attorcigli, altrimenti il mattone non si può generare.</p>
  {/if}
  <CastleSlider label="Raggio sugli angoli" value={radius} {...BRICK_LIMITS.outline_radius} display={radius ? formatMm(radius, 1) : 'angoli vivi'} hint="Arrotonda tutti gli angoli della sagoma in pianta (raccordo esatto)" onChange={(v) => onChange({ outline_radius: v })} />

  <details class="coe-points">
    <summary>Coordinate dei punti (mm)</summary>
    <div class="coe-table">
      {#each points as p, i (i)}
        <div class="coe-pt">
          <span>P{i + 1}</span>
          <input type="number" step={snapStep} value={p[0]} aria-label="X del punto {i + 1}" onchange={(e) => setPoint(i, 0, e.currentTarget.valueAsNumber)} />
          <input type="number" step={snapStep} value={p[1]} aria-label="Y del punto {i + 1}" onchange={(e) => setPoint(i, 1, e.currentTarget.valueAsNumber)} />
          <button type="button" class="mini" disabled={points.length <= 3} title="Togli questo punto" onclick={() => removePoint(i)}>×</button>
        </div>
      {/each}
    </div>
  </details>
</div>

<style>
  .coe {
    display: flex;
    flex-direction: column;
    gap: 5px;
  }
  .coe-templates {
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: 64px;
    gap: 4px;
    overflow-x: auto;
    padding-bottom: 2px;
  }
  .coe-templates button {
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 3px 2px;
    font-size: 9.5px;
    background: var(--c-panel-2, #2a2119);
    border-color: var(--c-border, #4a3b2a);
    color: #ecdcbf;
    border-radius: 7px;
  }
  .coe-templates button:hover {
    border-color: var(--c-gold, #e6b04f);
  }
  .coe-templates span {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    max-width: 100%;
  }
  .coe-canvas {
    height: 230px;
    border-radius: 8px;
    overflow: hidden;
    border: 1px solid var(--c-border, #4a3b2a);
  }
  .coe-canvas :global(.cad2d-canvas-wrap) {
    height: 100%;
  }
  .coe-help {
    margin: 0;
    font-size: 10px;
    color: var(--c-muted, #a8957a);
    line-height: 1.4;
  }
  .coe-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
  }
  .coe-row label {
    margin: 0;
  }
  .coe-size {
    font-size: 10.5px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    color: var(--c-stone, #e8d3ac);
  }
  .coe-warn {
    margin: 0;
    font-size: 10.5px;
    color: #ffd6a0;
    background: #3a2414;
    border: 1px solid #b0643a;
    padding: 5px 8px;
    border-radius: 6px;
  }
  .coe-points summary {
    cursor: pointer;
    font-size: 10.5px;
    color: #e9cf9c;
  }
  .coe-table {
    display: flex;
    flex-direction: column;
    gap: 2px;
    max-height: 160px;
    overflow-y: auto;
    margin-top: 4px;
  }
  .coe-pt {
    display: grid;
    grid-template-columns: 28px 1fr 1fr 26px;
    gap: 4px;
    align-items: center;
    font-size: 10px;
  }
  .coe-pt input {
    padding: 3px 5px;
  }
</style>
