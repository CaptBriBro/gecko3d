// Vehicle run simulator ("Simula marcia") — JSON shapes of POST /api/tracks/simulate and
// /api/tracks/fit, plus pure helpers (interpolation, issue mapping, formatting) used by
// the panel, the 2D profile and the 3D animation layer. No DOM / Three.js here (unit-tested).

export type SimSeverity = 'info' | 'warning' | 'error';
export type SimIssueKind = 'ingombro' | 'aggancio' | 'sottoscocca' | 'scartamento' | 'velocità' | 'uscita dal binario';

/** One animation frame: lead position s (mm from the start), time, speed, g, car poses. */
export interface SimStep {
  s: number;
  t: number;
  v: number;
  g: number;
  gl: number;
  /** per car [x, y, z, qx, qy, qz, qw]: maps the car's convoy coordinates to world */
  cars: number[][];
  /** per coupling [yaw, pitch, roll, misalignment] */
  cpl: number[][];
}

export interface SimIssue {
  kind: SimIssueKind;
  key: string;
  severity: SimSeverity;
  value: number;
  limit: number | null;
  s_from: number;
  s_to: number;
  track_s_from: number;
  track_s_to: number;
  track_s: number;
  piece_index: number;
  piece_label: string;
  step: number;
  message: string;
}

export interface SimSummary {
  ok: boolean;
  errors: number;
  warnings: number;
  infos: number;
  min_clearance: number | null;
  min_underside: number | null;
  max_yaw: number;
  max_pitch: number;
  max_roll: number;
  max_misalignment: number;
  max_wheel_deviation: number;
  min_speed: number;
  max_speed: number;
  min_g: number;
  max_g: number;
  max_lateral_g: number;
  lap_time: number;
  length: number;
  closed: boolean;
  swept_left: number;
  swept_right: number;
  gravity: boolean;
  friction: number;
  collision_checked: boolean;
  collision_steps: number;
  steps: number;
  seconds: number;
}

export interface SimCar {
  index: number;
  label: string;
  vid: string;
  role: string;
  part_ids: string[];
  front: number;
  rear: number;
  hitch_front: boolean;
  length: number;
  /** cone: ball socket, max angle between the car axes (yaw/pitch/roll then null) */
  coupler: { kind: string; cone?: number | null; yaw: number | null; pitch: number | null; roll: number | null; slack: number } | null;
}

export interface SimResult {
  family: string;
  closed: boolean;
  length: number;
  start_s: number;
  steps: SimStep[];
  issues: SimIssue[];
  summary: SimSummary;
  notes: string[];
  centerline: number[][];
  piece_starts: number[];
  pieces: { index: number; id: string; label: string; start: number; length: number }[];
  profile: { s: number[]; z: number[]; v: number[]; g: number[] };
  // scene objects (track_part recipes) meshed with /api/cad/mesh
  vehicle: { command: unknown; objects: any[]; cars: SimCar[] };
  track_objects: any[];
}

export interface SimTrainSpec {
  style: string;
  modules: number;
  module_style: string;
  options: Record<string, number | boolean | string>;
}

export interface SimRequest {
  family: string;
  items: { piece: string; path?: unknown; options?: Record<string, unknown> }[];
  elevation: number;
  connector: string;
  clearance: number;
  ties: boolean;
  supports: boolean;
  train: SimTrainSpec;
  speed?: number | null;
  launch_speed?: number | null;
  friction?: number | null;
  collisions: boolean;
  max_steps?: number;
}

export interface FitProbe { label: string; lateral: number; lift: number; lat_tol: number | null; up_tol: number | null; on_piece: boolean; ok: boolean }
export interface FitCar {
  label: string;
  pose: number[];
  probes: FitProbe[];
  wheels_ok: boolean;
  min_clearance: number | null;
  max_penetration: number;
  interference_volume_points: number;
  interference_volume: number | null;
  touching: string[];
}
export interface FitResult {
  family: string;
  piece: string;
  piece_label: string;
  length: number;
  ok: boolean;
  stations: { s: number; cars: FitCar[] }[];
  messages: string[];
  seconds: number;
}

/** Families whose speed comes from gravity (friction / launch speed matter). */
export const GRAVITY_FAMILIES = new Set(['coaster', 'waterslide']);

export const SIM_KIND_LABEL: Record<SimIssueKind, string> = {
  ingombro: 'Ingombro',
  aggancio: 'Aggancio',
  sottoscocca: 'Sottoscocca',
  scartamento: 'Scartamento',
  'velocità': 'Velocità',
  'uscita dal binario': 'Uscita dal binario'
};

export const SEVERITY_COLOR: Record<SimSeverity, string> = { error: '#ff5b5b', warning: '#f5b342', info: '#5eb8ff' };
export const SEVERITY_LABEL: Record<SimSeverity, string> = { error: 'Errore', warning: 'Avviso', info: 'Nota' };
const RANK: Record<SimSeverity, number> = { info: 0, warning: 1, error: 2 };

export const PLAYBACK_RATES = [0.25, 0.5, 1, 2, 4];

// ------------------------------------------------------------------ request

export function buildSimRequest(
  layout: { family: string; items: SimRequest['items']; elevation: number; connector: string; clearance: number; ties: boolean; supports: boolean },
  train: SimTrainSpec,
  opts: { speed?: number | null; launch?: number | null; friction?: number | null; collisions?: boolean; maxSteps?: number } = {}
): SimRequest {
  const gravity = GRAVITY_FAMILIES.has(layout.family);
  return {
    family: layout.family,
    items: layout.items.map((i) => ({ piece: i.piece, ...(i.path ? { path: i.path } : {}), ...(i.options ? { options: i.options } : {}) })),
    elevation: layout.elevation,
    connector: layout.connector,
    clearance: layout.clearance,
    ties: layout.ties,
    supports: layout.supports,
    train: { style: train.style || 'auto', modules: Math.max(0, Math.min(8, Math.round(train.modules))), module_style: train.module_style || 'auto', options: { ...train.options } },
    speed: gravity ? null : opts.speed ?? null,
    launch_speed: gravity ? opts.launch ?? null : null,
    friction: gravity ? opts.friction ?? null : null,
    collisions: opts.collisions ?? true,
    max_steps: opts.maxSteps ?? 600
  };
}

// ------------------------------------------------------------------ interpolation

/** Index i and fraction f with steps[i].s <= s <= steps[i+1].s (binary search, clamped). */
export function locateStep(steps: { s: number }[], s: number): { i: number; f: number } {
  const n = steps.length;
  if (n === 0) return { i: 0, f: 0 };
  if (n === 1 || s <= steps[0].s) return { i: 0, f: 0 };
  if (s >= steps[n - 1].s) return { i: n - 1, f: 0 };
  let lo = 0;
  let hi = n - 1;
  while (hi - lo > 1) {
    const m = (lo + hi) >> 1;
    if (steps[m].s <= s) lo = m;
    else hi = m;
  }
  const ds = steps[hi].s - steps[lo].s;
  return { i: lo, f: ds > 0 ? (s - steps[lo].s) / ds : 0 };
}

/** Lead position s at time t (the animation runs in simulated time, scaled by the playback rate). */
export function sAtTime(steps: { s: number; t: number }[], t: number): number {
  const n = steps.length;
  if (!n) return 0;
  if (t <= steps[0].t) return steps[0].s;
  if (t >= steps[n - 1].t) return steps[n - 1].s;
  let lo = 0;
  let hi = n - 1;
  while (hi - lo > 1) {
    const m = (lo + hi) >> 1;
    if (steps[m].t <= t) lo = m;
    else hi = m;
  }
  const dt = steps[hi].t - steps[lo].t;
  const f = dt > 0 ? (t - steps[lo].t) / dt : 0;
  return steps[lo].s + f * (steps[hi].s - steps[lo].s);
}

export function timeAtS(steps: { s: number; t: number }[], s: number): number {
  const { i, f } = locateStep(steps, s);
  const a = steps[i];
  const b = steps[Math.min(i + 1, steps.length - 1)];
  return a ? a.t + f * (b.t - a.t) : 0;
}

/** Normalised quaternion slerp (shortest arc), [x, y, z, w]. */
export function slerp(a: number[], b: number[], f: number): number[] {
  let [bx, by, bz, bw] = b;
  let d = a[0] * bx + a[1] * by + a[2] * bz + a[3] * bw;
  if (d < 0) {
    d = -d;
    bx = -bx;
    by = -by;
    bz = -bz;
    bw = -bw;
  }
  let ka: number;
  let kb: number;
  if (d > 0.9995) {
    ka = 1 - f;
    kb = f;
  } else {
    const th = Math.acos(Math.min(1, d));
    const s = Math.sin(th);
    ka = Math.sin((1 - f) * th) / s;
    kb = Math.sin(f * th) / s;
  }
  const q = [a[0] * ka + bx * kb, a[1] * ka + by * kb, a[2] * ka + bz * kb, a[3] * ka + bw * kb];
  const n = Math.hypot(q[0], q[1], q[2], q[3]) || 1;
  return q.map((x) => x / n);
}

export interface InterpolatedFrame {
  s: number;
  t: number;
  v: number;
  g: number;
  gl: number;
  cars: { p: [number, number, number]; q: [number, number, number, number] }[];
  cpl: number[][];
}

/** Car poses and readings at lead position ``s`` (linear positions, slerped rotations). */
export function frameAt(steps: SimStep[], s: number): InterpolatedFrame | null {
  if (!steps.length) return null;
  const { i, f } = locateStep(steps, s);
  const a = steps[i];
  const b = steps[Math.min(i + 1, steps.length - 1)];
  const lerp = (x: number, y: number) => x + (y - x) * f;
  return {
    s: lerp(a.s, b.s),
    t: lerp(a.t, b.t),
    v: lerp(a.v, b.v),
    g: lerp(a.g, b.g),
    gl: lerp(a.gl, b.gl),
    cars: a.cars.map((ca, k) => {
      const cb = b.cars[k] ?? ca;
      const q = slerp(ca.slice(3, 7), cb.slice(3, 7), f);
      return { p: [lerp(ca[0], cb[0]), lerp(ca[1], cb[1]), lerp(ca[2], cb[2])], q: [q[0], q[1], q[2], q[3]] };
    }),
    cpl: a.cpl.map((ca, k) => ca.map((x, j) => lerp(x, (b.cpl[k] ?? ca)[j])))
  };
}

// ------------------------------------------------------------------ issues

export function sortIssues(issues: SimIssue[]): SimIssue[] {
  return [...issues].sort((a, b) => RANK[b.severity] - RANK[a.severity] || a.s_from - b.s_from);
}

export function countBySeverity(issues: SimIssue[]): Record<SimSeverity, number> {
  const out: Record<SimSeverity, number> = { error: 0, warning: 0, info: 0 };
  for (const i of issues) out[i.severity]++;
  return out;
}

/** Issues active at lead position s (their animation range contains it, with a margin). */
export function activeIssues(issues: SimIssue[], s: number, margin = 2): SimIssue[] {
  return issues.filter((i) => s >= i.s_from - margin && s <= i.s_to + margin);
}

export interface TrackSegment {
  from: number; // track s
  to: number;
  severity: SimSeverity;
  kinds: SimIssueKind[];
}

/**
 * Track zones to highlight: the track-s ranges of the issues (at least ``minLen`` long),
 * overlapping ranges merged keeping the worst severity. Closed circuits wrap at ``length``.
 */
export function issueSegments(issues: SimIssue[], length: number, closed: boolean, minLen = 12): TrackSegment[] {
  const raw: TrackSegment[] = [];
  for (const i of issues) {
    if (i.severity === 'info') continue;
    let a = Math.min(i.track_s_from, i.track_s_to);
    let b = Math.max(i.track_s_from, i.track_s_to);
    if (closed && b - a > length / 2) {
      // wrapped range (e.g. 1590 .. 10 on a 1600 mm loop): split it in two
      raw.push({ from: b, to: length, severity: i.severity, kinds: [i.kind] });
      b = a;
      a = 0;
    }
    if (b - a < minLen) {
      const c = (a + b) / 2;
      a = c - minLen / 2;
      b = c + minLen / 2;
    }
    raw.push({ from: Math.max(0, a), to: Math.min(length, b), severity: i.severity, kinds: [i.kind] });
  }
  raw.sort((x, y) => x.from - y.from);
  const out: TrackSegment[] = [];
  for (const r of raw) {
    const last = out[out.length - 1];
    if (last && r.from <= last.to) {
      last.to = Math.max(last.to, r.to);
      if (RANK[r.severity] > RANK[last.severity]) last.severity = r.severity;
      for (const k of r.kinds) if (!last.kinds.includes(k)) last.kinds.push(k);
    } else out.push({ ...r, kinds: [...r.kinds] });
  }
  return out;
}

/** Severity of the track at arc length s (for colouring centreline vertices), or null. */
export function severityAt(segments: TrackSegment[], s: number): SimSeverity | null {
  let best: SimSeverity | null = null;
  for (const g of segments) {
    if (s >= g.from && s <= g.to && (!best || RANK[g.severity] > RANK[best])) best = g.severity;
  }
  return best;
}

/** Arc length of every centreline vertex (cumulative chord length). */
export function polylineLengths(points: number[][]): number[] {
  const out = [0];
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const b = points[i];
    out.push(out[i - 1] + Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]));
  }
  return out;
}

/** Point on the polyline at arc length s (closed lines wrap). */
export function pointAtLength(points: number[][], lengths: number[], s: number, closed: boolean): number[] {
  if (!points.length) return [0, 0, 0];
  const total = lengths[lengths.length - 1];
  let x = closed && total > 0 ? ((s % total) + total) % total : Math.max(0, Math.min(total, s));
  let lo = 0;
  let hi = lengths.length - 1;
  while (hi - lo > 1) {
    const m = (lo + hi) >> 1;
    if (lengths[m] <= x) lo = m;
    else hi = m;
  }
  const d = lengths[hi] - lengths[lo];
  const f = d > 0 ? (x - lengths[lo]) / d : 0;
  return [0, 1, 2].map((k) => points[lo][k] + f * (points[hi][k] - points[lo][k]));
}

// ------------------------------------------------------------------ formatting

export function fmtMm(v: number | null | undefined, digits = 1): string {
  return v == null || !isFinite(v) ? '—' : `${v.toFixed(digits)} mm`;
}

export function fmtSpeed(v: number): string {
  return v >= 1000 ? `${(v / 1000).toFixed(2)} m/s` : `${Math.round(v)} mm/s`;
}

export function fmtTime(t: number): string {
  if (!isFinite(t)) return '—';
  const m = Math.floor(t / 60);
  const s = t - m * 60;
  return m ? `${m}:${s.toFixed(1).padStart(4, '0')}` : `${s.toFixed(1)} s`;
}

/** Coupler reading vs its limit as 0..1+ (for the live gauges); null limit -> 0. */
export function limitRatio(value: number, limit: number | null | undefined): number {
  if (limit == null || !isFinite(limit) || limit <= 0) return 0;
  return Math.abs(value) / limit;
}

/** Summary line in Italian. */
export function summaryText(s: SimSummary): string {
  if (s.errors) return `${s.errors} ${s.errors === 1 ? 'problema grave' : 'problemi gravi'}${s.warnings ? ` e ${s.warnings} avvisi` : ''}: controlla le zone rosse.`;
  if (s.warnings) return `Il convoglio completa il percorso con ${s.warnings} ${s.warnings === 1 ? 'avviso' : 'avvisi'}.`;
  return 'Tutto in regola: il convoglio completa il percorso senza problemi.';
}

// ------------------------------------------------------------------ lead position <-> track position

/** Track arc length under the lead car's front support for lead position s. */
export function leadToTrack(r: { start_s: number; length: number; closed: boolean }, s: number): number {
  const x = r.start_s + s;
  return r.closed && r.length > 0 ? ((x % r.length) + r.length) % r.length : x;
}

/** Lead position bringing the lead car's front support over track arc length ts (clamped to the run). */
export function trackToLead(r: { start_s: number; length: number; closed: boolean; steps: { s: number }[] }, ts: number): number {
  let s = ts - r.start_s;
  if (r.closed && r.length > 0) s = ((s % r.length) + r.length) % r.length;
  const max = r.steps.length ? r.steps[r.steps.length - 1].s : 0;
  return Math.max(0, Math.min(max, s));
}

// ------------------------------------------------------------------ example convoy

/**
 * Default convoy of the curated example matching ``items`` (same piece sequence), or null.
 * Used by the "Simula marcia" panel: e.g. the stunt course runs the lead car alone.
 */
export function exampleTrain(
  examples: { items: { piece: string }[]; train?: SimTrainSpec | null }[] | undefined,
  items: { piece: string }[]
): SimTrainSpec | null {
  const sig = items.map((i) => i.piece).join('|');
  const ex = (examples ?? []).find((e) => e.train && e.items.map((i) => i.piece).join('|') === sig);
  return ex?.train ? { ...ex.train, options: { ...(ex.train.options ?? {}) } } : null;
}

// ------------------------------------------------------------------ camera framing

/**
 * Target and camera distance that show the whole circuit (bounding sphere of the
 * centreline) with a perspective camera of vertical field of view `fovDeg`.
 */
export function framingFor(centerline: number[][], fovDeg = 45): { target: [number, number, number]; distance: number } | null {
  if (!centerline.length) return null;
  const lo = [Infinity, Infinity, Infinity];
  const hi = [-Infinity, -Infinity, -Infinity];
  for (const p of centerline) {
    for (let k = 0; k < 3; k++) {
      const v = p[k] ?? 0;
      if (v < lo[k]) lo[k] = v;
      if (v > hi[k]) hi[k] = v;
    }
  }
  const target: [number, number, number] = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2];
  const radius = Math.max(40, Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2);
  const half = ((Math.min(Math.max(fovDeg, 10), 120) / 2) * Math.PI) / 180;
  return { target, distance: (radius / Math.sin(half)) * 1.05 };
}

// ------------------------------------------------------------------ fit check target

export interface FitChoice {
  /** 'c:<index>' = that piece of the circuit (with its own shape), 'p:<id>' = catalogue piece */
  value: string;
  label: string;
}

type FitItem = { piece: string; path?: unknown; options?: Record<string, unknown> | null };

/** Options of the "Prova di montaggio" select: the circuit's pieces first, then the catalogue. */
export function fitChoices(items: FitItem[], pieces: { id: string; label: string }[]): { circuit: FitChoice[]; catalog: FitChoice[] } {
  const label = (id: string) => pieces.find((p) => p.id === id)?.label ?? id;
  return {
    circuit: items.map((it, i) => {
      const custom = !!it.path || !!(it.options && Object.keys(it.options).length);
      return { value: `c:${i}`, label: `${i + 1} · ${label(it.piece)}${custom ? ' (forma personalizzata)' : ''}` };
    }),
    catalog: pieces.map((p) => ({ value: `p:${p.id}`, label: p.label }))
  };
}

/** piece / path / options to send to /api/tracks/fit for a choice (null when it no longer exists). */
export function fitTarget(choice: string, items: FitItem[]): { piece: string; path: unknown; options: Record<string, unknown> } | null {
  if (choice.startsWith('c:')) {
    const it = items[Number(choice.slice(2))];
    if (!it) return null;
    return { piece: it.piece, path: it.path ?? null, options: { ...(it.options ?? {}) } };
  }
  if (choice.startsWith('p:') && choice.length > 2) return { piece: choice.slice(2), path: null, options: {} };
  return null;
}
