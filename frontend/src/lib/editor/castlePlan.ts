// Pure helpers for the "Castelli" builder: catalogue loading (defensive),
// catalogue defaults → commands, plan footprints, grid snapping, quick-build
// perimeters and moat ring for the 2D plans. Illustrative only: the geometry
// is produced by the backend castle kernel.
import { api } from '$lib/services/api';
import { normalizeCastleStyles } from './castleStyles';
import {
  STONE_MODIFIER_FALLBACK,
  defaultStructureCommand,
  type CastleBrickCommand,
  type CastleBrickSet,
  type CastleCatalog,
  type CastleCatalogEntry,
  type CastleFootprint,
  type CastleLayoutCommand,
  type CastlePlacement,
  type CastleServices,
  type CastleStructureCommand,
  type Masonry,
  type Moat,
  type StoneModifier,
  type StoneModifierDef,
  type StoneModifierPreset
} from '$lib/models/castle';

export type Pt2 = [number, number];

// ---------------------------------------------------------------- catalogue

let catalogPromise: Promise<CastleCatalog> | null = null;

function asRecord(v: unknown): Record<string, unknown> | null {
  return v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, unknown>) : null;
}

function num(v: unknown, fallback: number): number {
  return typeof v === 'number' && Number.isFinite(v) ? v : fallback;
}

function normalizeEntries(raw: unknown): CastleCatalogEntry[] {
  if (!Array.isArray(raw)) return [];
  const out: CastleCatalogEntry[] = [];
  const seen = new Set<string>();
  for (const r of raw) {
    const o = asRecord(r);
    if (!o) continue;
    const id = typeof o.id === 'string' ? o.id : '';
    if (!id || seen.has(id)) continue;
    seen.add(id);
    const defaults = asRecord(o.defaults) ?? {};
    const fp = o.footprint ?? defaults.footprint;
    out.push({
      id,
      label: typeof o.label === 'string' && o.label ? o.label : prettyId(id),
      group: typeof o.group === 'string' && o.group ? o.group : 'Altro',
      description: typeof o.description === 'string' ? o.description : '',
      defaults,
      footprint: fp === 'round' || fp === 'square' || fp === 'linear' ? fp : undefined,
      preset: typeof o.preset === 'string' && o.preset ? o.preset : null
    });
  }
  return out;
}

function normalizeModifiers(raw: unknown): StoneModifierDef[] {
  if (!Array.isArray(raw) || !raw.length) return STONE_MODIFIER_FALLBACK;
  const out: StoneModifierDef[] = [];
  for (const r of raw) {
    const o = asRecord(r);
    if (!o || typeof o.kind !== 'string') continue;
    const fb = STONE_MODIFIER_FALLBACK.find((f) => f.kind === o.kind);
    const a = asRecord(o.amount);
    out.push({
      kind: o.kind,
      label: typeof o.label === 'string' && o.label ? o.label : fb?.label ?? prettyId(o.kind),
      description: typeof o.description === 'string' ? o.description : fb?.description ?? '',
      amount: {
        min: num(a?.min, fb?.amount.min ?? 0),
        max: num(a?.max, fb?.amount.max ?? 3),
        step: num(a?.step, fb?.amount.step ?? 0.1),
        unit: typeof a?.unit === 'string' ? a.unit : fb?.amount.unit ?? 'mm',
        default: typeof a?.default === 'number' ? a.default : undefined
      },
      count: typeof o.count === 'boolean' ? o.count : fb?.count ?? false
    });
  }
  return out.length ? out : STONE_MODIFIER_FALLBACK;
}

export function normalizeCatalog(raw: unknown): CastleCatalog {
  const o = asRecord(raw) ?? {};
  return {
    bricks: normalizeEntries(o.bricks),
    structures: normalizeEntries(o.structures),
    presets: normalizeEntries(o.presets),
    modifiers: normalizeModifiers(o.modifiers),
    modifier_presets: normalizeModifierPresets(o.modifier_presets),
    brick_sets: normalizeBrickSets(o.brick_sets),
    styles: normalizeCastleStyles(o.styles)
  };
}

export function emptyCastleCatalog(): CastleCatalog {
  return { bricks: [], structures: [], presets: [], modifiers: STONE_MODIFIER_FALLBACK, modifier_presets: [], brick_sets: [], styles: [] };
}

const FACES = ['visible', 'front', 'top', 'all'];

function normalizeModifierPresets(raw: unknown): StoneModifierPreset[] {
  if (!Array.isArray(raw)) return [];
  const out: StoneModifierPreset[] = [];
  for (const r of raw) {
    const o = asRecord(r);
    if (!o || typeof o.id !== 'string' || !Array.isArray(o.modifiers)) continue;
    const modifiers: StoneModifier[] = [];
    for (const mr of o.modifiers) {
      const m = asRecord(mr);
      if (!m || typeof m.kind !== 'string') continue;
      modifiers.push({
        kind: m.kind as StoneModifier['kind'],
        enabled: m.enabled !== false,
        amount: num(m.amount, 0),
        randomness: num(m.randomness, 0.5),
        count: Math.max(0, Math.round(num(m.count, 0))),
        faces: (typeof m.faces === 'string' && FACES.includes(m.faces) ? m.faces : 'visible') as StoneModifier['faces'],
        seed_offset: Math.max(0, Math.round(num(m.seed_offset, 0)))
      });
    }
    out.push({ id: o.id, label: typeof o.label === 'string' && o.label ? o.label : prettyId(o.id), description: typeof o.description === 'string' ? o.description : '', modifiers });
  }
  return out;
}

function normalizeBrickSets(raw: unknown): CastleBrickSet[] {
  if (!Array.isArray(raw)) return [];
  const out: CastleBrickSet[] = [];
  for (const r of raw) {
    const o = asRecord(r);
    if (!o || typeof o.id !== 'string' || typeof o.brick !== 'string') continue;
    const items = (Array.isArray(o.items) ? o.items : [])
      .map((i) => asRecord(i))
      .filter((i): i is Record<string, unknown> => !!i && typeof i.shape === 'string')
      .map((i) => ({
        shape: i.shape as string,
        ...(typeof i.length === 'number' ? { length: i.length } : {}),
        ...(typeof i.height === 'number' ? { height: i.height } : {}),
        ...(typeof i.radius === 'number' ? { radius: i.radius } : {})
      }));
    out.push({
      id: o.id,
      brick: o.brick,
      label: typeof o.label === 'string' && o.label ? o.label : prettyId(o.id),
      description: typeof o.description === 'string' ? o.description : '',
      color: typeof o.color === 'string' ? o.color : '#d9c3a0',
      preset: typeof o.preset === 'string' ? o.preset : null,
      items
    });
  }
  return out;
}

/** Castle catalogue, fetched once per session (retry on failure). */
export function loadCastleCatalog(force = false): Promise<CastleCatalog> {
  if (!catalogPromise || force) {
    catalogPromise = api
      .castleCatalog()
      .then(normalizeCatalog)
      .catch((e) => {
        catalogPromise = null;
        throw e;
      });
  }
  return catalogPromise;
}

export function prettyId(id: string): string {
  const s = id.replace(/[_-]+/g, ' ').trim();
  return s ? s[0].toUpperCase() + s.slice(1) : id;
}

/** Entries grouped by `group`, preserving catalogue order. */
export function groupEntries(entries: CastleCatalogEntry[]): { group: string; entries: CastleCatalogEntry[] }[] {
  const out: { group: string; entries: CastleCatalogEntry[] }[] = [];
  const byGroup = new Map<string, CastleCatalogEntry[]>();
  for (const e of entries) {
    let list = byGroup.get(e.group);
    if (!list) {
      list = [];
      byGroup.set(e.group, list);
      out.push({ group: e.group, entries: list });
    }
    list.push(e);
  }
  return out;
}

// ---------------------------------------------------------------- defaults → commands

/** Copy scalar values of `src` onto keys of `target` that already exist with the same type. */
function mergeScalars<T extends object>(target: T, src: Record<string, unknown>, skip: string[] = []): T {
  const out = { ...target } as Record<string, unknown>;
  for (const [k, v] of Object.entries(src)) {
    if (skip.includes(k) || !(k in out)) continue;
    const cur = out[k];
    if (Array.isArray(cur)) {
      if (Array.isArray(v) && v.length === cur.length && v.every((x) => typeof x === 'number')) out[k] = [...v];
    } else if (cur !== null && typeof cur === 'object') {
      continue;
    } else if (typeof v === typeof cur) {
      out[k] = v;
    }
  }
  return out as T;
}

export function mergeServices(base: CastleServices, src: unknown): CastleServices {
  const r = asRecord(src);
  return r ? mergeScalars(base, r) : base;
}

export function mergeMoat(base: Moat, src: unknown): Moat {
  const r = asRecord(src);
  return r ? mergeScalars(base, r) : base;
}

function mergeOptions(src: unknown) {
  const r = asRecord(src);
  const out: Record<string, number | boolean | string> = {};
  if (!r) return out;
  for (const [k, v] of Object.entries(r)) if (typeof v === 'number' || typeof v === 'boolean' || typeof v === 'string') out[k] = v;
  return out;
}

/** Plan outline of a catalogue shape, if it declares one (`defaults.outline`). */
export function entryOutline(entry: CastleCatalogEntry | undefined): Pt2[] | null {
  const raw = entry?.defaults.outline;
  if (!Array.isArray(raw)) return null;
  const pts = raw.filter((p): p is Pt2 => Array.isArray(p) && p.length >= 2 && p.every((v) => typeof v === 'number')).map((p) => [p[0], p[1]] as Pt2);
  return pts.length >= 3 ? pts : null;
}

/** Brick command for a catalogue shape (keeps masonry, modifiers and print settings). */
/**
 * Brick command for a catalogue shape: the entry's full `defaults` (length,
 * depth, height, radius, interlock, variants, per-shape `options`) win over the
 * generic ones; masonry and print settings are kept. A shape with its own
 * modifier preset goes back to the automatic look (`modifiers: null`) so the
 * backend applies that preset.
 */
export function brickFromEntry(base: CastleBrickCommand, entry: CastleCatalogEntry): CastleBrickCommand {
  const merged = mergeScalars(base, entry.defaults, ['kind', 'shape', 'layout', 'replace_group', 'clearance', 'masonry', 'modifiers', 'outline']);
  if (typeof entry.defaults.variants !== 'number') merged.variants = base.variants;
  // interlock belongs to the shape (pins for wall stones, none for cobbles/tiles)
  if (typeof entry.defaults.interlock !== 'string') merged.interlock = 'pins';
  return {
    ...merged,
    shape: entry.id,
    outline: null,
    radius: typeof entry.defaults.radius === 'number' ? entry.defaults.radius : 0,
    options: mergeOptions(entry.defaults.options),
    modifiers: entry.preset ? null : base.modifiers
  };
}

/** Structure command for a catalogue structure (keeps masonry, services and build choices). */
export function structureFromEntry(base: CastleStructureCommand, entry: CastleCatalogEntry | undefined, id?: string): CastleStructureCommand {
  const d = entry?.defaults ?? {};
  const merged = mergeScalars(base, d, ['kind', 'structure', 'layout', 'replace_group', 'build', 'connector', 'clearance']);
  return {
    ...merged,
    structure: entry?.id ?? id ?? base.structure,
    services: mergeServices(base.services, d.services),
    moat: mergeMoat(base.moat, d.moat),
    options: mergeOptions(d.options)
  };
}

/** Placements declared by a preset (if the backend exposes them in `defaults.items`). */
export function placementsFromPreset(entry: CastleCatalogEntry, structures: CastleCatalogEntry[], masonry: Masonry): CastlePlacement[] {
  const raw = entry.defaults.items;
  if (!Array.isArray(raw)) return [];
  const out: CastlePlacement[] = [];
  for (const r of raw.slice(0, 40)) {
    const o = asRecord(r);
    if (!o) continue;
    const s = o.structure;
    let structure: CastleStructureCommand;
    if (typeof s === 'string') {
      const def = structures.find((x) => x.id === s);
      structure = structureFromEntry(defaultStructureCommand(s, masonry), def, s);
      structure = mergeScalars(structure, o, ['kind', 'structure', 'x', 'y', 'rotation', 'masonry']);
    } else {
      const so = asRecord(s);
      if (!so || typeof so.structure !== 'string') continue;
      const def = structures.find((x) => x.id === so.structure);
      structure = structureFromEntry(defaultStructureCommand(so.structure, masonry), def, so.structure);
      structure = { ...mergeScalars(structure, so, ['kind', 'structure', 'masonry']), services: mergeServices(structure.services, so.services), moat: mergeMoat(structure.moat, so.moat) };
    }
    out.push({ structure, x: num(o.x, 0), y: num(o.y, 0), rotation: num(o.rotation, 0) });
  }
  return out;
}

/** Apply the top-level defaults of a preset to a layout command. */
export function layoutFromPreset(base: CastleLayoutCommand, entry: CastleCatalogEntry, structures: CastleCatalogEntry[]): CastleLayoutCommand {
  const d = entry.defaults;
  return {
    ...base,
    preset: entry.id,
    quick: null,
    size: num(d.size, base.size),
    items: placementsFromPreset(entry, structures, base.masonry),
    moat: typeof d.moat === 'boolean' ? d.moat : base.moat,
    moat_settings: mergeMoat(base.moat_settings, d.moat_settings),
    services: mergeServices(base.services, d.services),
    options: mergeOptions(d.options)
  };
}

// ---------------------------------------------------------------- classification

export type StructureGlyphKind =
  | 'wall'
  | 'tower_round'
  | 'tower_square'
  | 'keep'
  | 'gate'
  | 'drawbridge'
  | 'bridge'
  | 'moat'
  | 'moat_corner'
  | 'stairs'
  | 'corner'
  | 'house'
  | 'low_wall'
  | 'arch_wall'
  | 'rock'
  | 'generic';

const has = (s: string, re: RegExp) => re.test(s.toLowerCase());

export function isMoatId(id: string): boolean {
  return /^moat/i.test(id) || has(id, /fossat/);
}

export function structureGlyphKind(id: string, group = ''): StructureGlyphKind {
  const s = `${id} ${group}`;
  if (isMoatId(id) || has(group, /fossat/)) return has(id, /corner|angol|curve|turn/) ? 'moat_corner' : 'moat';
  if (id === 'garden_wall') return 'low_wall';
  if (id === 'wall_arch') return 'arch_wall';
  if (id === 'rock_base') return 'rock';
  if (has(s, /drawbridge|levatoi/)) return 'drawbridge';
  if (has(s, /gate|porta|portal|barbican/)) return 'gate';
  if (has(s, /bridge|ponte/)) return 'bridge';
  if (has(s, /stair|scal|step/)) return 'stairs';
  if (has(s, /keep|mastio|donjon/)) return 'keep';
  if (has(s, /round|tond|circ|cylind|turret|octag|polyg/)) return 'tower_round';
  if (has(s, /tower|torre/)) return 'tower_square';
  if (has(s, /corner|angol/)) return 'corner';
  if (has(s, /wall|mura|muro|curtain|palisad|battlement|merl/)) return 'wall';
  if (has(s, /house|casa|hall|chapel|well|pozzo|stable/)) return 'house';
  return 'generic';
}

export function isTowerEntry(e: CastleCatalogEntry): boolean {
  const k = structureGlyphKind(e.id, e.group);
  return k === 'tower_round' || k === 'tower_square';
}

export function structureFootprint(id: string, entry?: CastleCatalogEntry): CastleFootprint {
  if (entry?.footprint) return entry.footprint;
  const k = structureGlyphKind(id, entry?.group ?? '');
  if (k === 'tower_round') return 'round';
  if (k === 'wall' || k === 'drawbridge' || k === 'bridge' || k === 'moat' || k === 'stairs') return 'linear';
  return 'square';
}

/** Which dimension fields a structure uses (drives the inspector). */
export function structureDims(id: string, entry?: CastleCatalogEntry) {
  const fp = structureFootprint(id, entry);
  const k = structureGlyphKind(id, entry?.group ?? '');
  const moat = k === 'moat' || k === 'moat_corner';
  return {
    kind: k,
    footprint: fp,
    moat,
    length: moat ? k === 'moat' : fp === 'linear',
    width: !moat && (fp === 'square' || k === 'bridge' || k === 'drawbridge'),
    radius: fp === 'round',
    thickness: k === 'wall' || k === 'corner' || k === 'gate' || k === 'stairs' || k === 'generic' || k === 'low_wall' || k === 'arch_wall',
    tower: (fp === 'round' && k !== 'rock') || k === 'tower_square' || k === 'keep' || k === 'gate',
    flat: k === 'bridge' || k === 'drawbridge' || moat
  };
}

// ---------------------------------------------------------------- plan geometry

export type Outline = { kind: 'circle'; r: number } | { kind: 'rect'; w: number; h: number };

/** Local plan outline of a placed structure, centred on its origin (illustrative). */
export function placementOutline(p: CastlePlacement, masonry: Masonry, entry?: CastleCatalogEntry): Outline {
  const s = p.structure;
  const k = structureGlyphKind(s.structure, entry?.group ?? '');
  const fp = structureFootprint(s.structure, entry);
  const wall = Math.max(1, s.thickness) * masonry.module;
  if (k === 'moat' || k === 'moat_corner') {
    const w = s.moat.width + 2 * Math.max(masonry.module, s.moat.floor * 2);
    return k === 'moat_corner' ? { kind: 'rect', w, h: w } : { kind: 'rect', w: s.length, h: w };
  }
  if (fp === 'round') return { kind: 'circle', r: s.radius };
  if (fp === 'linear') return { kind: 'rect', w: s.length, h: k === 'bridge' || k === 'drawbridge' ? s.width : wall };
  return { kind: 'rect', w: s.width, h: s.width };
}

export interface Pt {
  x: number;
  y: number;
}

/** World-plan extreme points of a placement (Y up, rotation CCW in degrees). */
export function placementCorners(p: CastlePlacement, o: Outline): Pt[] {
  if (o.kind === 'circle') {
    return [
      { x: p.x - o.r, y: p.y - o.r },
      { x: p.x + o.r, y: p.y + o.r }
    ];
  }
  const a = (p.rotation * Math.PI) / 180;
  const c = Math.cos(a);
  const s = Math.sin(a);
  return [
    [-o.w / 2, -o.h / 2],
    [o.w / 2, -o.h / 2],
    [o.w / 2, o.h / 2],
    [-o.w / 2, o.h / 2]
  ].map(([x, y]) => ({ x: p.x + x * c - y * s, y: p.y + x * s + y * c }));
}

export interface Bounds2D {
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
}

export function boundsOfPoints(points: Pt[], pad = 0): Bounds2D {
  if (!points.length) return { minX: -60 - pad, minY: -60 - pad, maxX: 60 + pad, maxY: 60 + pad };
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const q of points) {
    minX = Math.min(minX, q.x);
    minY = Math.min(minY, q.y);
    maxX = Math.max(maxX, q.x);
    maxY = Math.max(maxY, q.y);
  }
  return { minX: minX - pad, minY: minY - pad, maxX: maxX + pad, maxY: maxY + pad };
}

export function snap(v: number, step: number): number {
  const r = step > 0 ? Math.round(v / step) * step : v;
  return Math.round(r * 1000) / 1000;
}

export function normalizeAngle(deg: number): number {
  let a = ((deg % 360) + 360) % 360;
  if (a > 180) a -= 360;
  return Math.round(a * 1000) / 1000;
}

export function clamp(v: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, v));
}

/** Centre-line rectangle of a moat ring around a bounding box (layout moat toggle). */
export function moatRing(b: Bounds2D, moat: Moat, module: number) {
  const gap = Math.max(module * 2, 8);
  const off = gap + moat.width / 2;
  return { x: b.minX - off, y: b.minY - off, w: b.maxX - b.minX + 2 * off, h: b.maxY - b.minY + 2 * off, r: Math.min(moat.width, 40) + off / 2, stroke: moat.width };
}

/** Polygon offset outward by `d` (miter, for convex-ish perimeters: illustrative moat path). */
export function offsetPolygon(pts: Pt2[], d: number): Pt2[] {
  const n = pts.length;
  if (n < 3) return pts;
  const ccw = polygonArea(pts) > 0 ? 1 : -1;
  const out: Pt2[] = [];
  for (let i = 0; i < n; i++) {
    const p0 = pts[(i - 1 + n) % n];
    const p1 = pts[i];
    const p2 = pts[(i + 1) % n];
    const n1 = edgeNormal(p0, p1, ccw);
    const n2 = edgeNormal(p1, p2, ccw);
    let bx = n1[0] + n2[0];
    let by = n1[1] + n2[1];
    const bl = Math.hypot(bx, by) || 1;
    bx /= bl;
    by /= bl;
    const cos = Math.max(0.35, bx * n1[0] + by * n1[1]);
    out.push([p1[0] + (bx * d) / cos, p1[1] + (by * d) / cos]);
  }
  return out;
}

function edgeNormal(a: Pt2, b: Pt2, ccw: number): Pt2 {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const l = Math.hypot(dx, dy) || 1;
  return [(dy / l) * ccw, (-dx / l) * ccw];
}

export function polygonArea(pts: Pt2[]): number {
  let a = 0;
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i];
    const q = pts[(i + 1) % pts.length];
    a += p[0] * q[1] - q[0] * p[1];
  }
  return a / 2;
}

export function centroid(pts: Pt2[]): Pt2 {
  if (!pts.length) return [0, 0];
  const s = pts.reduce((acc, p) => [acc[0] + p[0], acc[1] + p[1]] as Pt2, [0, 0] as Pt2);
  return [s[0] / pts.length, s[1] / pts.length];
}

export function edgeLength(a: Pt2, b: Pt2): number {
  return Math.hypot(b[0] - a[0], b[1] - a[1]);
}

/** Edges of a perimeter as [start, end] index pairs. */
export function perimeterEdges(n: number, closed: boolean): [number, number][] {
  const out: [number, number][] = [];
  for (let i = 0; i < n - 1; i++) out.push([i, i + 1]);
  if (closed && n >= 3) out.push([n - 1, 0]);
  return out;
}

/** Distance of a point from a segment and the projection parameter. */
export function segmentDistance(p: Pt2, a: Pt2, b: Pt2): { d: number; t: number } {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const l2 = dx * dx + dy * dy || 1;
  const t = clamp(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2, 0, 1);
  return { d: Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy)), t };
}

// ---------------------------------------------------------------- quick-build templates

export type PerimeterTemplateId = 'rectangle' | 'l_shape' | 'pentagon' | 'hexagon' | 'irregular';

export const PERIMETER_TEMPLATES: { id: PerimeterTemplateId; label: string; hint: string }[] = [
  { id: 'rectangle', label: 'Rettangolo', hint: 'Quattro mura e quattro torri: il castello classico' },
  { id: 'l_shape', label: 'A forma di L', hint: 'Sei lati, con un cortile più riparato' },
  { id: 'pentagon', label: 'Pentagono', hint: 'Cinque torri, come una fortezza stellata semplice' },
  { id: 'hexagon', label: 'Esagono', hint: 'Sei torri ben distribuite' },
  { id: 'irregular', label: 'Irregolare', hint: 'Mura che seguono un terreno immaginario, aspetto medievale' }
];

/** Perimeter of a template, about `size` mm across, snapped to the module grid (CCW). */
export function perimeterTemplate(id: PerimeterTemplateId, size: number, module: number): Pt2[] {
  const h = size / 2;
  const sn = (p: Pt2): Pt2 => [snap(p[0], module), snap(p[1], module)];
  let pts: Pt2[];
  if (id === 'rectangle') {
    pts = [
      [-h, -h * 0.75],
      [h, -h * 0.75],
      [h, h * 0.75],
      [-h, h * 0.75]
    ];
  } else if (id === 'l_shape') {
    pts = [
      [-h, -h],
      [h, -h],
      [h, 0],
      [0, 0],
      [0, h],
      [-h, h]
    ];
  } else if (id === 'irregular') {
    pts = [
      [-h, -h * 0.7],
      [h * 0.3, -h],
      [h, -h * 0.4],
      [h * 0.85, h * 0.5],
      [h * 0.1, h],
      [-h * 0.8, h * 0.6]
    ];
  } else {
    const n = id === 'pentagon' ? 5 : 6;
    pts = Array.from({ length: n }, (_, i) => {
      const a = -Math.PI / 2 - Math.PI / n + (i * 2 * Math.PI) / n; // flat bottom edge (edge 0 = gate)
      return [Math.cos(a) * h, Math.sin(a) * h] as Pt2;
    });
  }
  return pts.map(sn);
}

// ---------------------------------------------------------------- formatting

export function formatMm(v: number, digits = 0): string {
  const n = Number(v.toFixed(digits));
  return `${Object.is(n, -0) ? 0 : n} mm`;
}

/** "3 moduli · 24 mm" */
export function unitsText(mm: number, unit: number, one = 'modulo', many = 'moduli'): string {
  const n = unit > 0 ? mm / unit : 0;
  const r = Math.round(n * 10) / 10;
  return `${r} ${r === 1 ? one : many} · ${formatMm(mm, 1)}`;
}

// ---------------------------------------------------------------- decor & habitat

export type DecorKind = 'roof' | 'door' | 'light' | 'heraldry' | 'wood' | 'garden' | 'habitat';

export const DECOR_GROUP_META: Record<DecorKind, { label: string; hint: string }> = {
  roof: { label: 'Tetti e bandiere', hint: 'Tetti a punta in coppi rossi, pinnacoli e bandierine' },
  door: { label: 'Porte e finestre', hint: 'Portoni in legno, grate, finestre ad arco e rosoni' },
  light: { label: 'Luci', hint: 'Lanterne e torce con la sede per un LED' },
  heraldry: { label: 'Araldica', hint: 'Stendardi e scudi con il leone' },
  wood: { label: 'Legno e balconi', hint: 'Passerelle, ringhiere e balconi in legno' },
  garden: { label: 'Giardino e acqua', hint: 'Fioriere, rocce, cascate e vasche' },
  habitat: { label: 'Habitat e tunnel', hint: 'Prese per tubi trasparenti, ruote, casette e rampe per piccoli animali' }
};

export function isDecorEntry(e: Pick<CastleCatalogEntry, 'id' | 'group'>): boolean {
  return /^(decor|habitat)_/i.test(e.id) || decorKind(e.id, e.group) !== null;
}

export function decorKind(id: string, group = ''): DecorKind | null {
  const g = group.toLowerCase();
  if (/tett|bandier|roof|flag/.test(g)) return 'roof';
  if (/port|finestr|door|window/.test(g)) return 'door';
  if (/luci|light|lantern/.test(g)) return 'light';
  if (/araldic|herald/.test(g)) return 'heraldry';
  if (/legno|balcon|wood/.test(g)) return 'wood';
  if (/giardin|acqua|garden|water/.test(g)) return 'garden';
  if (/habitat|tunnel/.test(g)) return 'habitat';
  if (!/^(decor|habitat)_/i.test(id)) return null;
  const s = id.toLowerCase();
  if (/^habitat_|tube|tunnel|wheel|ruota/.test(s)) return 'habitat';
  if (/roof|flag|banner_pole|spire|pinnac/.test(s)) return 'roof';
  if (/door|window|grate|portcullis|rose/.test(s)) return 'door';
  if (/lantern|torch|light|lamp/.test(s)) return 'light';
  if (/banner|shield|crest|herald/.test(s)) return 'heraldry';
  if (/balcon|wood|bridge|rail|walk/.test(s)) return 'wood';
  if (/plant|flower|garden|rock|water|fall|pond/.test(s)) return 'garden';
  return 'heraldry';
}

// ---------------------------------------------------------------- starter layout

function findStructure(structures: CastleCatalogEntry[], kinds: StructureGlyphKind[]): CastleCatalogEntry | undefined {
  for (const k of kinds) {
    const hit = structures.find((e) => !isDecorEntry(e) && structureGlyphKind(e.id, e.group) === k);
    if (hit) return hit;
  }
  return undefined;
}

/**
 * Simple square castle from the available structures (4 towers, walls, gatehouse)
 * snapped to the module grid: a starting point for custom layouts.
 */
export function starterLayout(structures: CastleCatalogEntry[], masonry: Masonry, size = 240): CastlePlacement[] {
  const m = masonry.module;
  const tower = findStructure(structures, ['tower_round', 'tower_square']);
  const wall = findStructure(structures, ['wall']);
  const gate = findStructure(structures, ['gate']);
  if (!wall && !tower) return [];
  const half = snap(size / 2, m);
  const make = (e: CastleCatalogEntry | undefined, x: number, y: number, rotation: number, patch: Partial<CastleStructureCommand> = {}): CastlePlacement | null => {
    if (!e) return null;
    const s = structureFromEntry(defaultStructureCommand(e.id, masonry), e);
    return { structure: { ...s, ...patch }, x, y, rotation };
  };
  const out: (CastlePlacement | null)[] = [];
  const r = snap(Math.max(3 * m, size / 9), m);
  if (tower) {
    for (const [x, y] of [[-half, -half], [half, -half], [half, half], [-half, half]]) out.push(make(tower, x, y, 0, { radius: r, width: 2 * r }));
  }
  if (wall) {
    const len = 2 * half;
    out.push(make(wall, 0, half, 180, { length: len }));
    out.push(make(wall, half, 0, 90, { length: len }));
    out.push(make(wall, -half, 0, -90, { length: len }));
    if (gate) {
      const gw = snap(Math.max(4 * m, size / 5), m);
      const side = snap(Math.max(m, (len - gw) / 2), m);
      out.push(make(wall, -half + side / 2, -half, 0, { length: side }));
      out.push(make(wall, half - side / 2, -half, 0, { length: side }));
      out.push(make(gate, 0, -half, 0, { width: gw }));
    } else {
      out.push(make(wall, 0, -half, 0, { length: len }));
    }
  } else if (gate) {
    out.push(make(gate, 0, -half, 0));
  }
  return out.filter((p): p is CastlePlacement => !!p);
}
