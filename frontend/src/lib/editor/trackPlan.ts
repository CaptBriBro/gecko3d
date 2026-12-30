// Pure helpers for the "Piste & Binari" builder: pose chaining, local plan
// preview from catalogue centrelines, SVG projections, preset circuits.
// Illustrative only: the authoritative plan comes from POST /api/tracks/plan
// and the geometry from the backend track kernel.
import { api } from '$lib/services/api';
import {
  TRACK_FAMILY_IDS,
  TRACK_FAMILY_META,
  type TrackFamilyCatalog,
  type TrackFamilyId,
  type TrackLayoutItem,
  type TrackPath,
  type TrackPieceDef,
  type TrackPlan,
  type TrackPlanPiece,
  type TrackPoint,
  type TrackPose
} from '$lib/models/track';

// ---------------------------------------------------------------- catalogue

let catalogPromise: Promise<TrackFamilyCatalog[]> | null = null;

/**
 * Catalogue of every available family, fetched once per session (retry on failure).
 * If the combined request fails (e.g. one family is broken on the server) each
 * family is requested on its own and the working ones are kept.
 */
export function loadTrackCatalog(force = false): Promise<TrackFamilyCatalog[]> {
  if (!catalogPromise || force) {
    catalogPromise = api
      .trackCatalog()
      .catch(async (e) => {
        const single = await Promise.allSettled(TRACK_FAMILY_IDS.map((id) => api.trackCatalog(id)));
        const ok = single.flatMap((r) => (r.status === 'fulfilled' ? r.value : []));
        if (!ok.length) throw e;
        return ok;
      })
      .catch((e) => {
        catalogPromise = null;
        throw e;
      });
  }
  return catalogPromise;
}

export function familyLabel(id: TrackFamilyId, catalog?: TrackFamilyCatalog | null): string {
  return catalog?.label || TRACK_FAMILY_META[id].label;
}

/**
 * UI accent of a family. The catalogue `color` is the suggested *filament* colour
 * (e.g. dark grey asphalt for the car track, deep blue for the aquatic kit) and is far
 * too dark on the studio's dark theme, so the interface always uses the curated meta
 * colour; `_catalog` is kept for call-site compatibility.
 */
export function familyColor(id: TrackFamilyId, _catalog?: TrackFamilyCatalog | null): string {
  return TRACK_FAMILY_META[id].color;
}

/** Pieces grouped by `group`, preserving catalogue order. */
export function groupPieces(pieces: TrackPieceDef[]): { group: string; pieces: TrackPieceDef[] }[] {
  const out: { group: string; pieces: TrackPieceDef[] }[] = [];
  const byGroup = new Map<string, TrackPieceDef[]>();
  for (const p of pieces) {
    const g = p.group || 'Altri pezzi';
    let list = byGroup.get(g);
    if (!list) {
      list = [];
      byGroup.set(g, list);
      out.push({ group: g, pieces: list });
    }
    list.push(p);
  }
  return out;
}

// ---------------------------------------------------------------- poses

const rad = (deg: number) => (deg * Math.PI) / 180;

export function normalizeYaw(yaw: number): number {
  return ((((yaw + 180) % 360) + 360) % 360) - 180;
}

/** World pose of `local` expressed in the frame `base` (same as backend compose()). */
export function composePose(base: TrackPose, local: TrackPose): TrackPose {
  const a = rad(base[3]);
  const c = Math.cos(a);
  const s = Math.sin(a);
  return [base[0] + local[0] * c - local[1] * s, base[1] + local[0] * s + local[1] * c, base[2] + local[2], base[3] + local[3]];
}

export function transformPoint(base: TrackPose, p: TrackPoint): TrackPoint {
  const a = rad(base[3]);
  const c = Math.cos(a);
  const s = Math.sin(a);
  return [base[0] + p[0] * c - p[1] * s, base[1] + p[0] * s + p[1] * c, base[2] + p[2]];
}

export interface ClosureInfo {
  closed: boolean;
  gap: number;
  yaw: number;
}

export function closureOf(start: TrackPose, end: TrackPose): ClosureInfo {
  const gap = Math.hypot(end[0] - start[0], end[1] - start[1], end[2] - start[2]);
  const yaw = Math.abs(normalizeYaw(end[3] - start[3]));
  return { closed: gap < 1 && yaw < 0.5, gap, yaw };
}

/** True when an item uses a customised centreline the client cannot draw exactly. */
export function hasCustomPath(item: TrackLayoutItem): boolean {
  return !!item.path;
}

/**
 * Instant plan built from catalogue data (points + end pose). Items with a custom
 * path are drawn with their catalogue shape and flagged `approximate`.
 */
export function localPlan(
  items: TrackLayoutItem[],
  pieces: TrackPieceDef[],
  elevation = 0
): (TrackPlan & { approximate: boolean; missing: string[] }) | null {
  if (!items.length) return null;
  const byId = new Map(pieces.map((p) => [p.id, p]));
  let pose: TrackPose = [0, 0, elevation, 0];
  const out: TrackPlanPiece[] = [];
  const missing: string[] = [];
  let approximate = false;
  for (const item of items) {
    const def = byId.get(item.piece);
    if (!def) {
      missing.push(item.piece);
      continue;
    }
    if (item.path) approximate = true;
    const end = composePose(pose, def.end);
    out.push({
      piece: def.id,
      label: def.label,
      start: [...pose] as TrackPose,
      end,
      points: def.points.map((p) => transformPoint(pose, p))
    });
    pose = end;
  }
  if (!out.length) return null;
  const c = closureOf(out[0].start, pose);
  return { pieces: out, closed: c.closed, closure_gap: c.gap, closure_yaw: c.yaw, approximate, missing };
}

/** Stable signature of a plan request (to discard stale server answers). */
export function planSignature(family: TrackFamilyId, items: TrackLayoutItem[], elevation: number): string {
  return JSON.stringify([family, elevation, items.map((i) => [i.piece, i.path ?? null])]);
}

// ---------------------------------------------------------------- heights

/** Number of support levels for a deck height (backend rejects non-multiples). */
export function levelsFor(z: number, step: number): number {
  return step > 0 ? Math.round(z / step) : 0;
}

export function isOnStep(z: number, step: number): boolean {
  return step <= 0 || Math.abs(z / step - Math.round(z / step)) < 1e-3;
}

export function formatMm(v: number, digits = 0): string {
  const n = Number(v.toFixed(digits));
  return `${Object.is(n, -0) ? 0 : n} mm`;
}

export function formatLevels(z: number, step: number): string {
  if (step <= 0) return formatMm(z);
  const n = levelsFor(z, step);
  if (!isOnStep(z, step)) return `${formatMm(z, 1)} (fuori passo)`;
  if (n === 0) return 'a terra';
  return `${n} ${n === 1 ? 'livello' : 'livelli'} · ${formatMm(z)}`;
}

// ---------------------------------------------------------------- colours

function parseHex(hex: string): [number, number, number] | null {
  const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return null;
  const h = m[1].length === 3 ? m[1].split('').map((c) => c + c).join('') : m[1];
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)) as [number, number, number];
}

/** Linear mix of two hex colours (t = 0 → a, t = 1 → b); falls back to `a`. */
export function mixHex(a: string, b: string, t: number): string {
  const ca = parseHex(a);
  const cb = parseHex(b);
  if (!ca || !cb) return a;
  const k = Math.min(1, Math.max(0, t));
  return '#' + ca.map((v, i) => Math.round(v + (cb[i] - v) * k).toString(16).padStart(2, '0')).join('');
}

// ---------------------------------------------------------------- projections

export interface Bounds2D {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

export function boundsOf(points: { x: number; y: number }[], pad = 0): Bounds2D {
  if (!points.length) return { minX: -50, minY: -50, maxX: 50, maxY: 50 };
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const p of points) {
    if (p.x < minX) minX = p.x;
    if (p.y < minY) minY = p.y;
    if (p.x > maxX) maxX = p.x;
    if (p.y > maxY) maxY = p.y;
  }
  return { minX: minX - pad, minY: minY - pad, maxX: maxX + pad, maxY: maxY + pad };
}

/** SVG path through 2D points (already in SVG coordinates). */
export function polyline(points: { x: number; y: number }[]): string {
  return points.map((p, i) => `${i ? 'L' : 'M'}${p.x.toFixed(2)} ${p.y.toFixed(2)}`).join(' ');
}

/** Plan view: world X→right, world Y→up (SVG y flipped). */
export function planXY(p: TrackPoint): { x: number; y: number } {
  return { x: p[0], y: -p[1] };
}

/** Cumulative plan distance along a list of points. */
export function cumulativeDistance(points: TrackPoint[]): number[] {
  const out: number[] = [];
  let d = 0;
  for (let i = 0; i < points.length; i++) {
    if (i) d += Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]);
    out.push(d);
  }
  return out;
}

/** Side elevation of a piece: distance along the path → Z (with loops drawn by X). */
export function sideProfile(points: TrackPoint[]): { x: number; y: number }[] {
  const looping = points.some((p, i) => i > 0 && p[0] < points[i - 1][0] - 1e-6);
  if (looping) return points.map((p) => ({ x: p[0], y: -p[2] }));
  const d = cumulativeDistance(points);
  return points.map((p, i) => ({ x: d[i], y: -p[2] }));
}

export interface ElevationSample {
  d: number;
  z: number;
  piece: number;
}

/** Elevation profile of a whole circuit: distance along the circuit → Z. */
export function elevationProfile(plan: TrackPlan | null): { samples: ElevationSample[]; joints: ElevationSample[] } {
  const samples: ElevationSample[] = [];
  const joints: ElevationSample[] = [];
  if (!plan) return { samples, joints };
  let offset = 0;
  plan.pieces.forEach((piece, i) => {
    const d = cumulativeDistance(piece.points);
    joints.push({ d: offset, z: piece.start[2], piece: i });
    piece.points.forEach((p, j) => samples.push({ d: offset + d[j], z: p[2], piece: i }));
    offset += d[d.length - 1] ?? 0;
  });
  const last = plan.pieces[plan.pieces.length - 1];
  if (last) joints.push({ d: offset, z: last.end[2], piece: plan.pieces.length });
  return { samples, joints };
}

// ---------------------------------------------------------------- piece traits

const EPS = 1e-3;

export function pieceTraits(p: TrackPieceDef) {
  const path: TrackPath = p.path;
  const flat = Math.abs(p.end[2]) < EPS;
  const straight = Math.abs(p.end[3]) < EPS && Math.abs(p.end[1]) < EPS && !path.loop;
  return {
    flat,
    straight,
    curve: flat && !path.loop && Math.abs(path.offset) < EPS && Math.abs(normalizeYaw(p.end[3])) > EPS,
    climb: p.end[2] > EPS,
    descent: p.end[2] < -EPS,
    loop: path.loop > 0,
    open: p.ends.some((e) => e === 'none'),
    adapter: p.ends.length === 2 && p.ends[0] === p.ends[1] && p.ends[0] !== 'none'
  };
}

/** Plain piece: no special options, roll or twist (a "basic" straight or curve). */
function isPlain(p: TrackPieceDef): boolean {
  return !Object.keys(p.options ?? {}).length && !p.path.twist && !p.path.bank && !p.path.loop;
}

/** Standard female→male piece (connectable in a chain without adapters). */
function isStandard(p: TrackPieceDef): boolean {
  return p.ends.length < 2 || (p.ends[0] === 'female' && p.ends[1] === 'male');
}

// ---------------------------------------------------------------- presets

export interface TrackPreset {
  id: string;
  label: string;
  description: string;
  items: TrackLayoutItem[];
  elevation: number;
  /** curated examples carry their tags and build options; computed presets do not */
  tags?: string[];
  closed?: boolean;
  supports?: boolean;
  vehicle?: boolean;
  curated?: boolean;
}

/** Curated examples of the catalogue as presets (verified on the server: closure, floor, crossings). */
export function curatedPresets(fam: TrackFamilyCatalog): TrackPreset[] {
  return (fam.examples ?? []).map((e) => ({
    id: e.id,
    label: e.label,
    description: e.description,
    items: e.items.map((i) => ({ ...i, options: { ...(i.options ?? {}) } })),
    elevation: e.elevation ?? 0,
    tags: [...(e.tags ?? [])],
    closed: e.closed,
    supports: e.supports,
    vehicle: e.vehicle,
    curated: true
  }));
}

/** Examples to offer for a family: the curated ones, or presets computed from the catalogue as a fallback. */
export function familyPresets(fam: TrackFamilyCatalog): TrackPreset[] {
  const curated = curatedPresets(fam);
  return curated.length ? curated : buildPresets(fam);
}

/** Default circuit of a new draft: the first oval (curated or computed), else the first example. */
export function defaultPreset(fam: TrackFamilyCatalog): TrackPreset | undefined {
  const list = familyPresets(fam);
  return list.find((p) => p.tags?.includes('ovale') || p.id === 'oval') ?? list[0];
}

export interface PresetSummary {
  pieces: number;
  closed: boolean;
  /** highest point in height levels (0 = flat on the floor) */
  levels: number;
  /** short chips: chiuso/aperto, livelli, special elements */
  chips: string[];
}

/** Piece count, closure and chips of a preset, from its local plan and tags. */
export function presetSummary(p: TrackPreset, pieces: TrackPieceDef[], step: number): PresetSummary {
  const plan = localPlan(p.items, pieces, p.elevation);
  const closed = p.closed ?? plan?.closed ?? false;
  const zMax = Math.max(0, ...(plan?.pieces ?? []).flatMap((x) => x.points.map((q) => q[2])));
  const levels = step > 0 ? Math.round(zMax / step) : 0;
  const chips = [closed ? 'chiuso' : 'aperto'];
  for (const t of p.tags ?? []) if (!chips.includes(t) && t !== 'chiuso' && t !== 'aperto') chips.push(t);
  if (!p.tags?.length) chips.push(levels ? `${levels} ${levels === 1 ? 'livello' : 'livelli'}` : 'a terra');
  return { pieces: p.items.length, closed, levels, chips };
}

const item = (piece: string): TrackLayoutItem => ({ piece, options: {} });
const repeat = (piece: string, n: number) => Array.from({ length: n }, () => item(piece));

/**
 * Example circuits computed from catalogue data (no hard-coded piece ids):
 * full circle, oval, oval with a climb/descent pair, long oval, and an
 * "explorer" open run. Only presets whose pieces exist are returned.
 */
export function buildPresets(fam: TrackFamilyCatalog): TrackPreset[] {
  const std = fam.pieces.filter(isStandard);
  const traits = new Map(std.map((p) => [p.id, pieceTraits(p)]));
  const straights = std
    .filter((p) => isPlain(p) && traits.get(p.id)!.straight && traits.get(p.id)!.flat && Math.abs(p.end[0]) > EPS)
    .sort((a, b) => a.end[0] - b.end[0]);
  // left curves whose angle divides 360 into an even count, smallest radius first
  const curves = std
    .filter((p) => {
      const t = traits.get(p.id)!;
      const yaw = normalizeYaw(p.end[3]);
      if (!t.curve || yaw <= EPS || !isPlain(p)) return false;
      const n = 360 / yaw;
      return Math.abs(n - Math.round(n)) < 1e-3 && Math.round(n) >= 2;
    })
    .sort((a, b) => (a.path.radius - b.path.radius) || (b.end[3] - a.end[3]));
  const presets: TrackPreset[] = [];
  const curve = curves[0];
  const straight = straights[Math.floor(straights.length / 2)] ?? straights[0];
  if (curve) {
    const n = Math.round(360 / normalizeYaw(curve.end[3]));
    presets.push({
      id: 'circle',
      label: 'Cerchio',
      description: `${n} × ${curve.label} (${normalizeYaw(curve.end[3])}° ciascuna = 360°)`,
      items: repeat(curve.id, n),
      elevation: 0
    });
    if (n % 2 === 0 && straight) {
      const half = repeat(curve.id, n / 2);
      presets.push({
        id: 'oval',
        label: 'Ovale',
        description: `${n} curve e 2 × ${straight.label}`,
        items: [item(straight.id), ...half, item(straight.id), ...half],
        elevation: 0
      });
      const longest = straights[straights.length - 1];
      presets.push({
        id: 'long-oval',
        label: 'Ovale lungo',
        description: `${n} curve e 6 rettilinei`,
        items: [...repeat(longest.id, 3), ...half, ...repeat(longest.id, 3), ...half],
        elevation: 0
      });
      // climb + descent of the same height and plan length on opposite sides
      const climbs = std.filter((p) => traits.get(p.id)!.climb && traits.get(p.id)!.straight);
      const pair = climbs
        .map((up) => ({
          up,
          down: std.find(
            (d) =>
              traits.get(d.id)!.descent &&
              traits.get(d.id)!.straight &&
              Math.abs(d.end[2] + up.end[2]) < EPS &&
              Math.abs(d.end[0] - up.end[0]) < 0.5
          )
        }))
        .find((x) => x.down);
      if (pair?.down) {
        presets.push({
          id: 'hill-oval',
          label: 'Ovale con collina',
          description: `Sale con ${pair.up.label}, curva in quota e scende con ${pair.down.label}`,
          items: [item(pair.up.id), ...half, item(pair.down.id), ...half],
          elevation: 0
        });
      }
    }
  }
  // open demo run: straight, climb, curve to the left, descent, straight
  if (straight) {
    const run: TrackLayoutItem[] = [item(straight.id)];
    const up = std.find((p) => traits.get(p.id)!.climb && traits.get(p.id)!.straight);
    const down = up && std.find((p) => traits.get(p.id)!.descent && Math.abs(p.end[2] + up.end[2]) < EPS);
    if (up) run.push(item(up.id));
    if (curve) run.push(item(curve.id), item(curve.id));
    if (down) run.push(item(down.id));
    run.push(item(straight.id));
    const loop = std.find((p) => traits.get(p.id)!.loop);
    if (loop) run.push(item(loop.id), item(straight.id));
    if (run.length > 2) {
      presets.push({
        id: 'explorer',
        label: 'Percorso esploratore',
        description: loop ? 'Aperto: salita, curva, discesa e giro della morte' : 'Aperto: salita, curva e discesa',
        items: run,
        elevation: 0
      });
    }
  }
  return presets;
}

/**
 * Lowest start elevation (multiple of the height step) that keeps the whole
 * circuit at or above the floor.
 */
export function minimumElevation(items: TrackLayoutItem[], pieces: TrackPieceDef[], step: number): number {
  const byId = new Map(pieces.map((p) => [p.id, p]));
  let z = 0;
  let low = 0;
  for (const it of items) {
    const def = byId.get(it.piece);
    if (!def) continue;
    const rise = it.path ? it.path.rise : def.end[2];
    low = Math.min(low, z + Math.min(0, rise));
    z += rise;
  }
  const need = -low;
  return step > 0 ? Math.ceil(need / step - 1e-6) * step : need;
}
