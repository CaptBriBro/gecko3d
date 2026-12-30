// Where the pieces of a ready scenario stand: gates over the track, the big piece where there is room, the others around.
// Pure and repeatable: same pieces, track and seed, same places. All in mm, seen from above.
import type { Vec3 } from '../models/project';
import type { Scenario, ScenarioRole, SceneryCatalog, SceneryCommand } from '../models/scenery';
import type { Aabb3D } from './snap3d';
import { around, gateFree, gateTurn, holdPoint, norm, plotOf, plotsMeet, trackAcross, type Busy, type Plot, type TrackRun } from './scenePlacing';

export interface Area { x0: number; y0: number; x1: number; y1: number }
export interface Want { role: ScenarioRole; gap: number; box: Aabb3D }
export interface Spot { to: Vec3; turn: number }

/** Repeatable random numbers from 0 to 1 (mulberry32). */
export function dice(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** The space around the tracks, or a free rectangle beside what is in the scene. */
export function scenarioArea(runs: TrackRun[], margin: number, width: number, depth: number, busy: Busy[] = []): Area {
  const points = runs.flatMap((r) => r.pieces.flatMap((p) => p.points));
  if (points.length) {
    const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
    return { x0: Math.min(...xs) - margin, x1: Math.max(...xs) + margin, y0: Math.min(...ys) - margin, y1: Math.max(...ys) + margin };
  }
  const x0 = busy.length ? Math.max(...busy.map((b) => b.x + b.w / 2)) + 40 : -width / 2;
  return { x0, x1: x0 + width, y0: -depth / 2, y1: depth / 2 };
}

const TRIES = { hero: 500, near: 260, scatter: 220 };

/** A place for each piece, null when there is no room. Big pieces first; `ground` is the height they stand on. */
export function scenarioLayout(wants: Want[], runs: TrackRun[], busy: Busy[], area: Area, seed: number, ground = 0): (Spot | null)[] {
  const rnd = dice(seed), out: (Spot | null)[] = wants.map(() => null);
  const taken: { plot: Plot; gap: number }[] = busy.map((b) => ({ plot: b, gap: 0 }));
  const rank: Record<ScenarioRole, number> = { gate: 0, hero: 1, near: 2, scatter: 3 };
  const size = (w: Want) => (w.box.max[0] - w.box.min[0]) * (w.box.max[1] - w.box.min[1]);
  const order = wants.map((_, i) => i).sort((a, b) => rank[wants[a].role] - rank[wants[b].role] || size(wants[b]) - size(wants[a]) || a - b);
  const mid = [(area.x0 + area.x1) / 2, (area.y0 + area.y1) / 2], wide = Math.max(area.x1 - area.x0, area.y1 - area.y0);
  const free = (p: Plot, gap: number) => taken.every((t) => !plotsMeet(p, t.plot, Math.max(gap, t.gap)));
  const inside = (p: Plot) => {
    const r = [around(p.w / 2, p.d / 2, p.turn), around(-p.w / 2, p.d / 2, p.turn)];
    const hx = Math.max(...r.map((q) => Math.abs(q[0]))), hy = Math.max(...r.map((q) => Math.abs(q[1])));
    return p.x - hx >= area.x0 && p.x + hx <= area.x1 && p.y - hy >= area.y0 && p.y + hy <= area.y1;
  };
  const line = runs.flatMap((run) => run.pieces.flatMap((piece) => piece.points.slice(1).map((b, i) => ({ run, piece, a: piece.points[i], b }))));

  for (const i of order) {
    const w = wants[i], from = holdPoint(w.box), W = w.box.max[0] - w.box.min[0], D = w.box.max[1] - w.box.min[1];
    let best: { spot: Spot; plot: Plot; score: number } | null = null;
    const offer = (x: number, y: number, turn: number, score: number, gate = false) => {
      if (best && score <= best.score) return;
      const to: Vec3 = [x, y, ground], plot = plotOf(w.box, from, to, turn);
      if (!free(plot, w.gap) || (gate ? !gateFree(plot, runs) : !inside(plot) || trackAcross(plot, runs, 4))) return;
      best = { spot: { to, turn: norm(turn) }, plot, score };
    };
    if (w.role === 'gate' && runs.length) {
      const flat = line.filter((l) => l.piece.straight && Math.abs(l.a[2] - ground) < 1);
      for (let k = 0; k < 120 && flat.length; k++) {
        const l = flat[Math.floor(rnd() * flat.length)], t = rnd();
        offer(l.a[0] + t * (l.b[0] - l.a[0]), l.a[1] + t * (l.b[1] - l.a[1]), gateTurn(norm((Math.atan2(l.b[1] - l.a[1], l.b[0] - l.a[0]) * 180) / Math.PI), rnd() < 0.5 ? 0 : 180), rnd(), true);
      }
    } else if (w.role === 'near' && line.length) {
      for (let k = 0; k < TRIES.near; k++) {
        const l = line[Math.floor(rnd() * line.length)], t = rnd(), head = Math.atan2(l.b[1] - l.a[1], l.b[0] - l.a[0]), side = rnd() < 0.5 ? 1 : -1;
        const off = l.run.half + 6 + w.gap + D / 2 + rnd() * 25, nx = -Math.sin(head) * side, ny = Math.cos(head) * side;
        // the front (-Y) looks at the track
        offer(l.a[0] + t * (l.b[0] - l.a[0]) + nx * off, l.a[1] + t * (l.b[1] - l.a[1]) + ny * off, norm((Math.atan2(ny, nx) * 180) / Math.PI - 90), rnd());
      }
    } else {
      const hero = w.role !== 'scatter';
      for (let k = 0; k < TRIES[hero ? 'hero' : 'scatter']; k++) {
        const x = area.x0 + W / 2 + rnd() * Math.max(0, area.x1 - area.x0 - W), y = area.y0 + D / 2 + rnd() * Math.max(0, area.y1 - area.y0 - D);
        // the big piece in the middle, a little behind; the others where chance says
        const score = hero ? 1 - Math.hypot(x - mid[0], y - (mid[1] + 0.12 * (area.y1 - area.y0))) / wide : rnd();
        offer(x, y, hero ? (rnd() - 0.5) * 24 : rnd() * 360, score);
      }
    }
    if (best) {
      out[i] = (best as { spot: Spot }).spot;
      taken.push({ plot: (best as { plot: Plot }).plot, gap: w.gap });
    }
  }
  return out;
}

export interface Order { role: ScenarioRole; gap: number; command: SceneryCommand; copies: number }

/** The designs a scenario asks for: `rich` multiplies the number of pieces, gates are sized on the tracks. */
export function scenarioOrders(cat: SceneryCatalog, s: Scenario, runs: TrackRun[], seed: number, rich: number): Order[] {
  const rnd = dice(seed * 7919 + 13), out: Order[] = [];
  for (const item of s.items) {
    const [lo, hi] = item.count, drawn = lo + Math.floor(rnd() * (hi - lo + 1));
    const n = item.role === 'hero' || item.role === 'gate' ? drawn : Math.round(drawn * rich);
    const kinds = Math.min(n, item.variants);
    for (let v = 0; v < kinds; v++) {
      const c = JSON.parse(JSON.stringify(cat.defaults)) as Record<string, unknown>;
      merge(c, item.command);
      const piece = cat.props.pieces.find((p) => p.id === (c as unknown as SceneryCommand).prop.piece);
      const command = c as unknown as SceneryCommand;
      if (command.element === 'prop' && piece) command.prop.values = { ...piece.values, ...command.prop.values };
      for (const [path, options] of Object.entries(item.choices)) put(c, path, options[Math.floor(rnd() * options.length)]);
      const fresh = 1 + Math.floor(rnd() * 99998);
      if (command.element === 'prop') command.prop.seed = fresh;
      else if (command.element === 'tree') command.tree.seed = fresh;
      if (item.role === 'gate' && command.element === 'prop' && 'fits_for' in command.prop.values && runs.length) command.prop.values.fits_for = runs[v % runs.length].family;
      out.push({ role: item.role, gap: item.gap, command, copies: Math.floor(n / kinds) + (v < n % kinds ? 1 : 0) });
    }
  }
  return out;
}
function merge(into: Record<string, unknown>, from: Record<string, unknown>) {
  for (const [k, v] of Object.entries(from))
    if (v && typeof v === 'object' && !Array.isArray(v) && into[k] && typeof into[k] === 'object') merge(into[k] as Record<string, unknown>, v as Record<string, unknown>);
    else into[k] = v;
}
function put(into: Record<string, unknown>, path: string, value: unknown) {
  const keys = path.split('.'), last = keys.pop() as string;
  (keys.reduce<unknown>((o, k) => (o as Record<string, unknown>)[k], into) as Record<string, unknown>)[last] = value;
}
