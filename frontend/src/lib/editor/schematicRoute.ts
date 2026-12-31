// Sheet layout and wires for the schematic. Pure: positions and paths only.
import type { Net, Pin } from '$lib/models/project';
import { GRID, boundsAt, pinsAt, snap, turn, turnDir, type Dir, type Place, type SheetPin, type Sym } from './schematicSymbols';

type Rect = [number, number, number, number];
type Pt = { x: number; y: number };
export type NetStyle = 'ground' | 'power' | 'wire';
const GROUND = /^(gnd|0v|vss|ground|massa)\b/i;
const POWER = /^(\+?\d+([.,]\d+)?v\d*|3v3|vcc|vin|vbat|vbus|vdd|vmot|v\+)$/i;

/** Ground nets get ground symbols and busy supply nets get labels, so the sheet does not drown in wires. */
export function netStyle(net: Net, kindOf: (e: Net['endpoints'][number]) => Pin['kind'] | undefined, labels = false): NetStyle {
  const kinds = net.endpoints.map(kindOf);
  if (GROUND.test(net.name) || (kinds.length > 1 && kinds.every((k) => k === 'ground'))) return 'ground';
  if (labels || (net.endpoints.length >= 3 && POWER.test(net.name.replace(/\s+/g, '')))) return 'power';
  return 'wire';
}

export const step = (p: Pt, d: Dir, n = GRID): Pt => ({ x: p.x + (d === 'r' ? n : d === 'l' ? -n : 0), y: p.y + (d === 'd' ? n : d === 'u' ? -n : 0) });
const opposite: Record<Dir, Dir> = { l: 'r', r: 'l', u: 'd', d: 'u' };
const heading = (a: Pt, b: Pt): Dir | null => (a.x === b.x && a.y === b.y ? null : a.y === b.y ? (b.x > a.x ? 'r' : 'l') : b.y > a.y ? 'd' : 'u');

/** how many part bodies an axis-aligned segment runs through */
function crossings(a: Pt, b: Pt, bodies: Rect[]) {
  const [x0, x1, y0, y1] = [Math.min(a.x, b.x), Math.max(a.x, b.x), Math.min(a.y, b.y), Math.max(a.y, b.y)];
  return bodies.filter(([l, t, r, bt]) => x0 < r - 1 && x1 > l + 1 && y0 < bt - 1 && y1 > t + 1).length;
}

/**
 * One wire between two pin tips: a short stub straight out of each pin, then the right-angled path (L or Z shaped)
 * that crosses the fewest part bodies, then the shortest one.
 */
export function wire(a: SheetPin, b: SheetPin, bodies: Rect[] = []): string {
  if ((a.x === b.x || a.y === b.y) && !crossings(a, b, bodies)) return `M${a.x} ${a.y} L${b.x} ${b.y}`;
  const sa = step(a, a.dir), sb = step(b, b.dir);
  const mx = snap((sa.x + sb.x) / 2), my = snap((sa.y + sb.y) / 2);
  const options: Pt[][] = [
    [sa, { x: sb.x, y: sa.y }, sb],
    [sa, { x: sa.x, y: sb.y }, sb],
    [sa, { x: mx, y: sa.y }, { x: mx, y: sb.y }, sb],
    [sa, { x: sa.x, y: my }, { x: sb.x, y: my }, sb],
  ];
  let best: Pt[] = options[0], cost = Infinity;
  for (const o of options) {
    const pts = [a, ...o, b].filter((p, i, all) => i === 0 || p.x !== all[i - 1].x || p.y !== all[i - 1].y);
    let c = 0, bends = 0, last: Dir | null = null;
    for (let i = 1; i < pts.length; i++) {
      const h = heading(pts[i - 1], pts[i]);
      c += crossings(pts[i - 1], pts[i], bodies) * 1000 + Math.abs(pts[i].x - pts[i - 1].x) + Math.abs(pts[i].y - pts[i - 1].y);
      if (last && h && h !== last) bends++;
      if (last && h === opposite[last]) c += 200; // doubling back over itself
      last = h ?? last;
    }
    c += bends * 6;
    if (c < cost) { cost = c; best = pts; }
  }
  if (cost >= 1000) {
    // every simple shape runs through a part: search the grid around them
    const path = detour(sa, sb, bodies);
    if (path) best = [a, ...path, b];
  }
  return best.filter((p, i, all) => i === 0 || p.x !== all[i - 1].x || p.y !== all[i - 1].y).map((p, i) => `${i ? 'L' : 'M'}${p.x} ${p.y}`).join(' ');
}

/** A* on the 10-unit grid from stub to stub, never inside a body, few bends; corners only. Null if there is no way. */
function detour(from: Pt, to: Pt, bodies: Rect[], limit = 40000): Pt[] | null {
  const xs = [from.x, to.x, ...bodies.flatMap((b) => [b[0], b[2]])], ys = [from.y, to.y, ...bodies.flatMap((b) => [b[1], b[3]])];
  const x0 = snap(Math.min(...xs)) - 60, y0 = snap(Math.min(...ys)) - 60, w = (snap(Math.max(...xs)) + 60 - x0) / GRID + 1, h = (snap(Math.max(...ys)) + 60 - y0) / GRID + 1;
  if (w * h > 160000) return null;
  const blocked = new Uint8Array(w * h);
  for (const [l, t, r, bt] of bodies) for (let i = Math.ceil((l - x0) / GRID); i <= Math.floor((r - x0) / GRID); i++) for (let j = Math.ceil((t - y0) / GRID); j <= Math.floor((bt - y0) / GRID); j++) {
    const x = x0 + i * GRID, y = y0 + j * GRID;
    if (x > l && x < r && y > t && y < bt && i >= 0 && j >= 0 && i < w && j < h) blocked[j * w + i] = 1;
  }
  const si = (from.x - x0) / GRID, sj = (from.y - y0) / GRID, ti = (to.x - x0) / GRID, tj = (to.y - y0) / GRID;
  const DX = [1, 0, -1, 0], DY = [0, 1, 0, -1];
  // state = cell * 4 + heading
  const cost = new Float64Array(w * h * 4).fill(Infinity), prev = new Int32Array(w * h * 4).fill(-1);
  const heap: [number, number][] = [];
  const push = (f: number, s: number) => { heap.push([f, s]); let k = heap.length - 1; while (k > 0) { const q = (k - 1) >> 1; if (heap[q][0] <= heap[k][0]) break; [heap[q], heap[k]] = [heap[k], heap[q]]; k = q; } };
  const pop = () => { const top = heap[0], end = heap.pop()!; if (heap.length) { heap[0] = end; let k = 0; for (;;) { const l = 2 * k + 1, r = l + 1; let m = k; if (l < heap.length && heap[l][0] < heap[m][0]) m = l; if (r < heap.length && heap[r][0] < heap[m][0]) m = r; if (m === k) break; [heap[m], heap[k]] = [heap[k], heap[m]]; k = m; } } return top; };
  const hint = (i: number, j: number) => Math.abs(i - ti) + Math.abs(j - tj);
  for (let d = 0; d < 4; d++) { const s = (sj * w + si) * 4 + d; cost[s] = 0; push(hint(si, sj), s); }
  let end = -1;
  for (let n = 0; heap.length && n < limit; n++) {
    const [, s] = pop(), cell = s >> 2, d = s & 3, i = cell % w, j = (cell / w) | 0;
    if (i === ti && j === tj) { end = s; break; }
    for (let e = 0; e < 4; e++) {
      if (e === (d + 2) % 4) continue;
      const ni = i + DX[e], nj = j + DY[e];
      if (ni < 0 || nj < 0 || ni >= w || nj >= h || blocked[nj * w + ni]) continue;
      const ns = (nj * w + ni) * 4 + e, c = cost[s] + 1 + (e !== d ? 4 : 0);
      if (c < cost[ns]) { cost[ns] = c; prev[ns] = s; push(c + hint(ni, nj), ns); }
    }
  }
  if (end < 0) return null;
  const cells: Pt[] = [];
  for (let s = end; s >= 0; s = prev[s]) { const cell = s >> 2; cells.push({ x: x0 + (cell % w) * GRID, y: y0 + ((cell / w) | 0) * GRID }); }
  cells.reverse();
  // keep the corners only
  return cells.filter((p, k) => k === 0 || k === cells.length - 1 || (cells[k - 1].x === p.x) !== (p.x === cells[k + 1].x));
}

/** Shortest tree over the pins (Manhattan), drawn as right-angled wires; a dot wherever three or more wires meet a pin. */
export function route(pins: SheetPin[], bodies: Rect[] = []): { paths: string[]; dots: [number, number][] } {
  if (pins.length < 2) return { paths: [], dots: [] };
  const inTree = [0], degree = new Array(pins.length).fill(0), paths: string[] = [];
  const dist = (a: SheetPin, b: SheetPin) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
  while (inTree.length < pins.length) {
    let best: [number, number, number] = [-1, -1, Infinity];
    for (const i of inTree) for (let j = 0; j < pins.length; j++) {
      if (inTree.includes(j)) continue;
      const d = dist(pins[i], pins[j]);
      if (d < best[2]) best = [i, j, d];
    }
    const [i, j] = best;
    inTree.push(j); degree[i]++; degree[j]++;
    paths.push(wire(pins[i], pins[j], bodies));
  }
  return { paths, dots: pins.filter((_, i) => degree[i] >= 2).map((p) => [p.x, p.y]) };
}

export interface Item { id: string; sym: Sym }

/**
 * First placement for parts nobody has moved yet. The board goes in the middle (or the part with most pins), then each
 * part goes beside the placed part it is wired to, turned so the wired pins face it, stacked without overlaps, until
 * the chains run out; parts wired only to supplies or to nothing go in a row underneath.
 */
export function autoPlace(items: Item[], nets: Net[], fixed: Record<string, Place> = {}, kindOf?: (e: Net['endpoints'][number]) => Pin['kind'] | undefined): Record<string, Place> {
  const ids = new Set(items.map((i) => i.id));
  const out: Record<string, Place> = Object.fromEntries(Object.entries(fixed).filter(([id]) => ids.has(id)));
  let pending = items.filter((i) => !out[i.id]);
  if (!pending.length) return out;
  if (!Object.keys(out).length) {
    const seed = items.find((i) => i.sym.kind === 'board') ?? [...items].sort((a, b) => b.sym.pins.length - a.sym.pins.length)[0];
    out[seed.id] = { x: 0, y: 0, rotation: 0 };
    pending = pending.filter((i) => i.id !== seed.id);
  }
  const signal = nets.filter((n) => (kindOf ? netStyle(n, kindOf) : 'wire') === 'wire');
  const byId = new Map(items.map((i) => [i.id, i]));
  const taken: Rect[] = items.filter((i) => out[i.id]).map((i) => boundsAt(i.sym, out[i.id]));
  const overlaps = (b: Rect) => taken.some((t) => b[0] < t[2] + GRID && b[2] > t[0] - GRID && b[1] < t[3] + GRID && b[3] > t[1] - GRID);
  const fit = (sym: Sym, at: Place, dy = GRID * 2, dx = 0) => {
    for (let k = 0; k < 200 && overlaps(boundsAt(sym, at)); k++) at = { ...at, x: at.x + dx, y: at.y + (dx ? 0 : dy) };
    taken.push(boundsAt(sym, at));
    return at;
  };
  const pinsOf = (id: string) => pinsAt(byId.get(id)!.sym, out[id], id);

  for (let pass = 0; pass < items.length && pending.length; pass++) {
    const placed = Object.keys(out).flatMap(pinsOf);
    const wanted = pending.map((item) => {
      const mine = new Set(item.sym.pins.map((p) => p.number));
      const targets: SheetPin[] = [], linked = new Set<string>();
      for (const n of signal) {
        const own = n.endpoints.filter((e) => e.instance_id === item.id && mine.has(e.pin));
        if (!own.length) continue;
        const others = new Set(n.endpoints.filter((e) => e.instance_id !== item.id).map((e) => `${e.instance_id}\u0000${e.pin}`));
        const hit = placed.filter((p) => others.has(`${p.instance}\u0000${p.number}`));
        if (hit.length) { targets.push(...hit); own.forEach((e) => linked.add(e.pin)); }
      }
      return { item, targets, linked };
    }).filter((w) => w.targets.length);
    if (!wanted.length) break;
    wanted.sort((a, b) => Math.min(...a.targets.map((t) => t.y)) - Math.min(...b.targets.map((t) => t.y)));
    for (const { item, targets, linked } of wanted) {
      // the part it hangs from: the owner of most of its targets
      const count = new Map<string, number>();
      targets.forEach((t) => count.set(t.instance, (count.get(t.instance) ?? 0) + 1));
      const owner = [...count].sort((a, b) => b[1] - a[1])[0][0];
      const mineT = targets.filter((t) => t.instance === owner);
      const anchor = boundsAt(byId.get(owner)!.sym, out[owner]);
      const tally = (d: Dir) => mineT.filter((t) => t.dir === d).length;
      const side = (['r', 'l', 'd', 'u'] as Dir[]).reduce((a, b) => (tally(b) > tally(a) ? b : a));
      const ty = Math.min(...mineT.map((t) => t.y)), tx = mineT[0].x;
      const sym = item.sym, toward = opposite[side];
      // turn the part so the wired pins face what they connect to: two-terminal parts lie down, modules flip
      const choices: Place['rotation'][] = sym.pins.length === 2 ? (side === 'u' || side === 'd' ? [0, 180] : [90, 270]) : sym.kind === 'box' ? [0, 180] : [0];
      const score = (r: number) => sym.pins.filter((p) => linked.has(p.number) && turnDir(p.dir, r) === toward).length;
      const rotation = choices.reduce((a, b) => (score(b) > score(a) ? b : a));
      const firstPin = sym.pins.filter((p) => linked.has(p.number)).map((p) => turn(p.x, p.y, rotation)).sort((a, b) => a[1] - b[1])[0] ?? [0, 0];
      const b = boundsAt(sym, { x: 0, y: 0, rotation });
      let at: Place;
      if (side === 'r') at = { x: snap(anchor[2] + 50 - b[0]), y: snap(ty - firstPin[1]), rotation };
      else if (side === 'l') at = { x: snap(anchor[0] - 50 - b[2]), y: snap(ty - firstPin[1]), rotation };
      else if (side === 'd') at = { x: snap(tx - firstPin[0]), y: snap(anchor[3] + 40 - b[1]), rotation };
      else at = { x: snap(tx - firstPin[0]), y: snap(anchor[1] - 40 - b[3]), rotation };
      out[item.id] = side === 'u' || side === 'd' ? fit(sym, at, 0, GRID * 2) : fit(sym, at, GRID * 2);
      pending = pending.filter((i) => i.id !== item.id);
    }
  }
  // parts not reachable through signal wires: a row below everything, left to right
  const left = Math.min(...taken.map((t) => t[0]));
  let x = left;
  const y0 = Math.max(...taken.map((t) => t[3])) + 50;
  for (const item of pending) {
    const [minX, minY, maxX] = item.sym.bounds;
    out[item.id] = fit(item.sym, { x: snap(x - minX), y: snap(y0 - minY), rotation: 0 }, GRID * 4);
    x += maxX - minX + 30;
    if (x > left + 600) x = left;
  }
  return out;
}

/** Everything on the sheet, for "fit to view". */
export function sheetBounds(items: Item[], places: Record<string, Place>): Rect {
  const all = items.filter((i) => places[i.id]).map((i) => boundsAt(i.sym, places[i.id]));
  if (!all.length) return [-100, -80, 100, 80];
  return [Math.min(...all.map((b) => b[0])), Math.min(...all.map((b) => b[1])), Math.max(...all.map((b) => b[2])), Math.max(...all.map((b) => b[3]))];
}
