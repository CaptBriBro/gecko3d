// Laying pieces with the mouse: moving a finished group, the track under the pointer, what is already there.
// Pure functions; the state lives in mousePlacing.svelte.ts and the ghost in components/scenery/MousePlacer.svelte.
import type { CadObject, Mesh, Project, Vec3 } from '../models/project';
import type { TrackFamilyId, TrackLayoutItem, TrackPlan } from '../models/track';
import type { Aabb3D } from './snap3d';
import { getGroupKey } from './groupHelpers';
import { meshBoxes, unionBox } from './surfaceSnap';

const RAD = Math.PI / 180;
export const around = (x: number, y: number, deg: number): [number, number] => {
  const c = Math.cos(deg * RAD), s = Math.sin(deg * RAD);
  return [x * c - y * s, x * s + y * c];
};
/** Angle between 0 and 360. */
export const norm = (deg: number) => ((deg % 360) + 360) % 360;

/** The group turned about the vertical through `from`, which ends in `to`. Rotations are Rz·Ry·Rx: a turn adds to Z. */
export function placeParts(parts: CadObject[], from: Vec3, to: Vec3, turn: number): CadObject[] {
  const move = (p: Vec3): Vec3 => {
    const [x, y] = around(p[0] - from[0], p[1] - from[1], turn);
    return [to[0] + x, to[1] + y, to[2] + p[2] - from[2]];
  };
  const spin = (r: Vec3): Vec3 => [r[0], r[1], r[2] + turn * RAD];
  return parts.map((p) => ({
    ...p,
    position: move(p.position),
    rotation: spin(p.rotation),
    ...(p.assembly_pose ? { assembly_pose: { ...p.assembly_pose, position: move(p.assembly_pose.position), rotation: spin(p.assembly_pose.rotation) } } : {})
  }));
}

/** Regenerated parts brought where the old group was moved and turned to. `old` and `made` are the same part, before and after. */
export function followGroup(parts: CadObject[], old: CadObject): CadObject[] {
  const from = old.recipe_position ?? old.assembly_pose?.position ?? [0, 0, 0];
  const turn = (old.rotation[2] - (parts[0]?.rotation[2] ?? 0)) / RAD;
  return placeParts(parts, from as Vec3, old.position, turn);
}

/** Middle of the base: where the pointer holds a piece already in the scene. */
export function holdPoint(box: Aabb3D): Vec3 {
  return [(box.min[0] + box.max[0]) / 2, (box.min[1] + box.max[1]) / 2, box.min[2]];
}

// ------------------------------------------------------------------ tracks
export interface TrackRun {
  group: string;
  family: TrackFamilyId;
  /** centreline of each piece, in the scene */
  pieces: { points: Vec3[]; straight: boolean }[];
  /** half width taken by the vehicle (or by the covered channel), mm */
  half: number;
  /** height of the plane the supports stand on */
  ground: number;
}
export interface TrackVehicle { half: number; height: number; label: string }
export type TrackVehicles = Partial<Record<TrackFamilyId, TrackVehicle>>;
interface Recipe { kind?: string; family?: TrackFamilyId; items?: TrackLayoutItem[]; piece?: string; path?: TrackLayoutItem['path']; options?: TrackLayoutItem['options']; elevation?: number; layout?: string }

/** Tracks standing in the scene. `planOf` gives the centreline (kept by the caller: same request, same answer). */
export async function trackRuns(project: Project, vehicles: TrackVehicles, planOf: (family: TrackFamilyId, items: TrackLayoutItem[], elevation: number) => Promise<TrackPlan>): Promise<TrackRun[]> {
  const seen = new Map<string, CadObject>();
  for (const o of project.cad_objects) {
    const key = getGroupKey(o) ?? o.id;
    if (o.visible && !seen.has(key)) seen.set(key, o);
  }
  const out: TrackRun[] = [];
  for (const [group, first] of seen) {
    const r = first.mechanical_recipe as Recipe | undefined;
    if (!r?.family || r.layout === 'print' || !['track_layout', 'modular_track'].includes(String(r.kind))) continue;
    const items = r.kind === 'track_layout' ? r.items ?? [] : [{ piece: r.piece, path: r.path, options: r.options ?? {} } as TrackLayoutItem];
    let plan: TrackPlan;
    try {
      plan = await planOf(r.family, items, r.elevation ?? 0);
    } catch {
      continue;                                   // a recipe of another version: the pieces are still solid objects
    }
    const s = plan.pieces[0]?.start;
    if (!s) continue;
    // the first part of the first piece stands exactly where the line starts
    const from: Vec3 = [s[0], s[1], s[2]], turn = first.rotation[2] / RAD - s[3];
    const world = (p: ArrayLike<number>): Vec3 => {
      const [x, y] = around(p[0] - from[0], p[1] - from[1], turn);
      return [first.position[0] + x, first.position[1] + y, first.position[2] + p[2] - from[2]];
    };
    out.push({
      group, family: r.family, half: vehicles[r.family]?.half ?? 30, ground: first.position[2] - s[2],
      pieces: plan.pieces.map((p) => ({ points: p.points.map(world), straight: isStraight(p.points) }))
    });
  }
  return out;
}

function isStraight(points: ArrayLike<number>[]): boolean {
  const a = points[0], b = points[points.length - 1], long = Math.hypot(b[0] - a[0], b[1] - a[1]);
  if (long < 20) return false;
  return points.every((p) => Math.abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / long < 0.5 && Math.abs(p[2] - a[2]) < 0.5);
}

export interface TrackSpot { at: Vec3; heading: number; distance: number; run: TrackRun; straight: boolean }
/** The nearest point of a centreline, seen from above. */
export function nearestTrack(x: number, y: number, runs: TrackRun[]): TrackSpot | null {
  let best: TrackSpot | null = null;
  for (const run of runs)
    for (const piece of run.pieces)
      for (let i = 1; i < piece.points.length; i++) {
        const a = piece.points[i - 1], b = piece.points[i], dx = b[0] - a[0], dy = b[1] - a[1], l2 = dx * dx + dy * dy;
        if (l2 < 1e-6) continue;
        const t = Math.min(1, Math.max(0, ((x - a[0]) * dx + (y - a[1]) * dy) / l2));
        const at: Vec3 = [a[0] + t * dx, a[1] + t * dy, a[2] + t * (b[2] - a[2])];
        const distance = Math.hypot(at[0] - x, at[1] - y);
        if (!best || distance < best.distance) best = { at, heading: norm(Math.atan2(dy, dx) / RAD), distance, run, straight: piece.straight };
      }
  return best;
}
/** Turn of a gate (its passage goes along Y) that lets the track through, the one nearest to `turn`. */
export function gateTurn(heading: number, turn: number): number {
  const a = norm(heading - 90), b = norm(a + 180);
  const far = (u: number) => Math.abs(norm(u - turn + 180) - 180);
  return far(a) <= far(b) ? a : b;
}

// ------------------------------------------------------------------ what is already there
/** Rectangle on the ground, turned about its centre. */
export interface Plot { x: number; y: number; w: number; d: number; turn: number }
export const plotOf = (box: Aabb3D, from: Vec3, to: Vec3, turn: number): Plot => {
  const [x, y] = around((box.min[0] + box.max[0]) / 2 - from[0], (box.min[1] + box.max[1]) / 2 - from[1], turn);
  return { x: to[0] + x, y: to[1] + y, w: box.max[0] - box.min[0], d: box.max[1] - box.min[1], turn };
};
/** How far a point is outside the rectangle; 0 inside. */
export function outside(p: Plot, x: number, y: number): number {
  const [u, v] = around(x - p.x, y - p.y, -p.turn);
  return Math.hypot(Math.max(0, Math.abs(u) - p.w / 2), Math.max(0, Math.abs(v) - p.d / 2));
}
const corners = (p: Plot): [number, number][] => ([[1, 1], [-1, 1], [-1, -1], [1, -1]] as const).map(([i, j]) => {
  const [x, y] = around((i * p.w) / 2, (j * p.d) / 2, p.turn);
  return [p.x + x, p.y + y];
});
/** The two rectangles, `gap` apart, touch each other. */
export function plotsMeet(a: Plot, b: Plot, gap = 0): boolean {
  const A = corners(a), B = corners(b);
  for (const turn of [a.turn, a.turn + 90, b.turn, b.turn + 90]) {
    const [ux, uy] = around(1, 0, turn);
    const span = (c: [number, number][]) => { const v = c.map(([x, y]) => x * ux + y * uy); return [Math.min(...v), Math.max(...v)]; };
    const [a0, a1] = span(A), [b0, b1] = span(B);
    if (a1 + gap <= b0 + 1e-6 || b1 + gap <= a0 + 1e-6) return false;
  }
  return true;
}
/** The track whose vehicles would hit the rectangle. */
export function trackAcross(p: Plot, runs: TrackRun[], gap = 2): TrackRun | null {
  const reach = Math.hypot(p.w, p.d) / 2;
  for (const run of runs)
    for (const piece of run.pieces)
      for (let i = 1; i < piece.points.length; i++) {
        const a = piece.points[i - 1], b = piece.points[i], long = Math.hypot(b[0] - a[0], b[1] - a[1]);
        if (Math.min(Math.hypot(a[0] - p.x, a[1] - p.y), Math.hypot(b[0] - p.x, b[1] - p.y)) > reach + run.half + gap + long) continue;
        const n = Math.max(1, Math.ceil(long / 6));
        for (let k = 0; k <= n; k++) if (outside(p, a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n) < run.half + gap) return run;
      }
  return null;
}

export interface Busy extends Plot { bottom: number; top: number; group: string; label: string }
/** Boxes of the groups in the scene, without the tracks (their line says more) and the groups in `skip`. */
export function busyPlots(objects: CadObject[], meshes: Mesh[], skip: ReadonlySet<string>): Busy[] {
  const boxes = meshBoxes(meshes), groups = new Map<string, CadObject[]>();
  for (const o of objects) {
    const key = getGroupKey(o) ?? o.id;
    if (o.visible && !skip.has(key)) groups.set(key, [...(groups.get(key) ?? []), o]);
  }
  return [...groups].flatMap(([group, parts]) => {
    const box = unionBox(parts.map((p) => boxes.get(p.id)));
    return box ? [{ x: (box.min[0] + box.max[0]) / 2, y: (box.min[1] + box.max[1]) / 2, w: box.max[0] - box.min[0], d: box.max[1] - box.min[1], turn: 0, bottom: box.min[2], top: box.max[2], group, label: parts[0].name }] : [];
  });
}

/** Coordinates on a grid of `step` mm that passes through `origin`; 0 = free. */
export const onGrid = (v: number, step: number, origin = 0) => (step ? origin + Math.round((v - origin) / step) * step : v);

/** Holes of a «Base con i fori»: the middle of a piece with dowels goes on one of them. */
export function pegHole(base: CadObject | undefined, x: number, y: number): [number, number] | null {
  const c = base?.mechanical_recipe as { kind?: string; element?: string; prop?: { piece: string; values: Record<string, number> } } | undefined;
  if (!base || c?.kind !== 'scenery' || c.element !== 'prop' || c.prop?.piece !== 'base') return null;
  const { width = 160, depth = 160, grid = 20 } = c.prop.values, turn = base.rotation[2] / RAD;
  const [u, v] = around(x - base.position[0], y - base.position[1], -turn);
  const near = (at: number, size: number) => {
    const n = Math.floor((size - 12) / grid), i = Math.min(n, Math.max(0, Math.round(at / grid + n / 2)));
    return (i - n / 2) * grid;
  };
  const [dx, dy] = around(near(u, width), near(v, depth), turn);
  return [base.position[0] + dx, base.position[1] + dy];
}

// ------------------------------------------------------------------ where the held piece goes
export interface Held { box: Aabb3D; from: Vec3; gate: boolean; pegs: boolean; /** a hill or a rock that digs itself around the tracks */ adapts?: boolean }
export interface Around { runs: TrackRun[]; busy: Busy[]; base?: CadObject; support?: string; step: number }
export interface Target { to: Vec3; turn: number; state: 'ok' | 'near' | 'bad'; note: string; run: TrackRun | null }
/** Place for the piece with the pointer at `hit` (a point on something that faces up). */
export function targetAt(h: Held, hit: Vec3, turn: number, a: Around): Target {
  const spot = h.gate ? nearestTrack(hit[0], hit[1], a.runs) : null;
  let to: Vec3 = [onGrid(hit[0], a.step), onGrid(hit[1], a.step), hit[2]], run: TrackRun | null = null, note = '';
  if (spot && spot.distance < spot.run.half + 25) {
    run = spot.run;
    turn = gateTurn(spot.heading, turn);
    to = spot.at;
    if (to[2] - run.ground > 1) note = `Qui la pista è alta ${Math.round(to[2] - run.ground)} mm: il pezzo ha bisogno di un appoggio`;
  } else if (h.pegs) {
    const hole = pegHole(a.base, hit[0], hit[1]);
    if (hole) to = [hole[0], hole[1], hit[2]];
  }
  const plot = plotOf(h.box, h.from, to, turn);
  const done = (state: Target['state'], text: string): Target => ({ to, turn, state, note: text, run });
  if (run) {
    if (!gateFree(plot, a.runs)) return done('bad', 'Qui la pista curva o ne passa un’altra: prova su un tratto dritto');
  } else {
    const across = to[2] - Math.min(...a.runs.map((r) => r.ground), to[2]) < 400 && trackAcross(plot, a.runs);
    if (across && !h.adapts) return done('bad', 'Qui passano i veicoli: spostalo più in là');
    if (across) return done('ok', 'Si adatterà ai binari');
  }
  const top = to[2] + h.box.max[2] - h.from[2];
  const hitBox = a.busy.find((b) => b.group !== a.support && b.bottom < top - 0.5 && b.top > to[2] + 0.5 && plotsMeet(plot, b));
  if (hitBox) return done('near', `Forse tocca «${hitBox.label.split(' · ')[0]}»`);
  return done(note ? 'near' : 'ok', note);
}

/** The track runs only along the middle of the passage of a gate. */
export function gateFree(p: Plot, runs: TrackRun[]): boolean {
  const reach = Math.hypot(p.w, p.d) / 2;
  for (const run of runs)
    for (const piece of run.pieces)
      for (let i = 1; i < piece.points.length; i++) {
        const a = piece.points[i - 1], b = piece.points[i], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 8));
        for (let k = 0; k <= n; k++) {
          const x = a[0] + ((b[0] - a[0]) * k) / n - p.x, y = a[1] + ((b[1] - a[1]) * k) / n - p.y;
          if (Math.hypot(x, y) > reach + run.half) continue;
          const [u, v] = around(x, y, -p.turn);
          if (Math.abs(v) < p.d / 2 + 2 && Math.abs(u) > 1.5 && Math.abs(u) < p.w / 2 + run.half + 2) return false;
        }
      }
  return true;
}
