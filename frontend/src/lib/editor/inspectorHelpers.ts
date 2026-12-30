import type { BodyTimeline, EdgeSelector, Feature, Profile } from '../models/parametric';
import type { CadObject, Vec3 } from '../models/project';
import type { ModifierKind } from './studioMenu';

export type ResizeFeatureMode = 'fixed' | 'edge' | 'proportional';

export interface ResizePayload {
  id: string;
  axis: 0 | 1 | 2;
  sign: 1 | -1;
  deltaMm: number;
  sizeBeforeMm: number;
}

function remapCoord(coord: number, oldSize: number, newSize: number, mode: ResizeFeatureMode): number {
  if (mode === 'fixed' || oldSize < 0.01 || Math.abs(newSize - oldSize) < 1e-6) return coord;
  if (Math.abs(coord) < 1e-4) return 0;
  if (mode === 'proportional') {
    return Number((coord * (newSize / oldSize)).toFixed(2));
  }
  // 'edge': keep exact distance to the closer outer edge along this axis.
  const sign = coord >= 0 ? 1 : -1;
  const distFromEdge = oldSize / 2 - Math.abs(coord);
  return Number((sign * Math.max(0, newSize / 2 - distFromEdge)).toFixed(2));
}

export function adjustTimelineFeaturesOnResize(
  tl: BodyTimeline,
  axis: 0 | 1 | 2,
  oldSize: number,
  newSize: number,
  mode: ResizeFeatureMode
): BodyTimeline {
  if (mode === 'fixed' || !tl.features.length || oldSize < 0.01) return tl;
  const features = tl.features.map((f): Feature => {
    if (f.kind === 'hole' || f.kind === 'pocket' || f.kind === 'shaft_bore' || f.kind === 'boss') {
      const face = f.face ?? '+Z';
      if (axis === 0 && (face === '+Z' || face === '-Z' || face === '+Y' || face === '-Y')) {
        return { ...f, x: remapCoord(f.x, oldSize, newSize, mode) };
      }
      if (axis === 1 && (face === '+Z' || face === '-Z')) {
        return { ...f, y: remapCoord(f.y, oldSize, newSize, mode) };
      }
      if (axis === 1 && (face === '+X' || face === '-X')) {
        return { ...f, x: remapCoord(f.x, oldSize, newSize, mode) };
      }
      if (axis === 2 && (face === '+X' || face === '-X' || face === '+Y' || face === '-Y')) {
        return { ...f, y: remapCoord(f.y, oldSize, newSize, mode) };
      }
      return f;
    }
    if (f.kind === 'box_cut' || f.kind === 'box_add' || f.kind === 'cylinder_cut' || f.kind === 'cylinder_add') {
      if (axis === 0) return { ...f, x: remapCoord(f.x, oldSize, newSize, mode) };
      if (axis === 1) return { ...f, y: remapCoord(f.y, oldSize, newSize, mode) };
      return f;
    }
    return f;
  });
  return { ...tl, features };
}

const CAD_TYPE_LABELS: Record<string, string> = {
  box: 'Blocco',
  cylinder: 'Cilindro',
  sphere: 'Sfera',
  cone: 'Cono',
  parametric: 'Parametrico',
  extrusion: 'Estrusione',
  line: 'Linea',
  track_part: 'Pezzo del kit'
};

const EDGE_LABELS: Record<EdgeSelector, string> = {
  vertical: 'verticali',
  top: 'superiori',
  bottom: 'inferiori',
  all: 'tutti'
};

const SHAFT_LABELS: Record<string, string> = {
  round: 'tondo',
  d: 'D',
  double_d: 'doppia D',
  square: 'quadro',
  hex: 'esagono',
  keyed: 'chiavetta',
  spline: 'scanalato'
};

export interface ModifierCard {
  kind: ModifierKind;
  title: string;
  desc: string;
}

export interface ModifierCategory {
  id: string;
  title: string;
  items: ModifierCard[];
}

export const MODIFIER_CATEGORIES: ModifierCategory[] = [
  {
    id: 'holes',
    title: 'Fori e sedi',
    items: [
      { kind: 'hole', title: 'Foro circolare', desc: 'Su 6 facce · passante, cieco o simmetrico' },
      { kind: 'shaft_bore', title: 'Foro albero', desc: 'D, esagono, quadro o chiavetta su 6 facce' },
      { kind: 'thread_cut', title: 'Filetto interno', desc: 'Filettatura su asse Z' }
    ]
  },
  {
    id: 'cuts',
    title: 'Scavi e aggiunte',
    items: [
      { kind: 'pocket', title: 'Tasca / Guida', desc: 'Scavo su 6 facce, anche annidato o simm.' },
      { kind: 'boss', title: 'Supporto', desc: 'Colonnina in rilievo su 6 facce' },
      { kind: 'box_add', title: 'Aggiungi blocco XYZ', desc: 'Estrudi un nuovo volume 3D' },
      { kind: 'box_cut', title: 'Taglio blocco XYZ', desc: 'Rimuove un volume 3D' },
      { kind: 'shell', title: 'Svuotamento', desc: 'Pareti sottili con profondità regolabile' }
    ]
  },
  {
    id: 'edges',
    title: 'Bordi e finiture',
    items: [
      { kind: 'fillet', title: 'Raccordo (Fillet)', desc: 'Arrotonda gli spigoli' },
      { kind: 'chamfer', title: 'Smusso (Chamfer)', desc: 'Smussa gli spigoli a 45°' }
    ]
  }
];

export const QUICK_MODIFIER_KINDS: ReadonlySet<ModifierKind> = new Set(
  MODIFIER_CATEGORIES.flatMap((c) => c.items.map((i) => i.kind))
);

function fmt(n: number): string {
  return String(Number(n.toFixed(2)));
}

export function cadTypeLabel(type: string, recipeKind?: string | null): string {
  // track and castle kits share the 'track_part' object type: name the kit instead
  if (type === 'track_part' && recipeKind) {
    if (recipeKind === 'robot') return 'Robot';
    if (recipeKind === 'terrarium') return 'Terrario';
    if (recipeKind === 'scenery') return 'Paesaggio';
    if (recipeKind.startsWith('castle_')) return 'Castello';
    if (recipeKind.startsWith('track_') || recipeKind === 'modular_track') return 'Pista';
  }
  return CAD_TYPE_LABELS[type] ?? type;
}

export function getProfileBounds(profile: Profile): { width: number; length: number } | null {
  if (profile.kind === 'rectangle') {
    return { width: profile.width, length: profile.length };
  }
  if (profile.kind === 'circle') {
    const d = profile.radius * 2;
    return { width: d, length: d };
  }
  if (profile.kind === 'polygon') {
    if (profile.points.length < 2) return null;
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const [x, y] of profile.points) {
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
    return { width: maxX - minX, length: maxY - minY };
  }
  if (!profile.entities.length) return null;
  let minX = Infinity;
  let maxX = -Infinity;
  let minY = Infinity;
  let maxY = -Infinity;
  for (const e of profile.entities) {
    if (e.kind === 'segment') {
      minX = Math.min(minX, e.start[0], e.end[0]);
      maxX = Math.max(maxX, e.start[0], e.end[0]);
      minY = Math.min(minY, e.start[1], e.end[1]);
      maxY = Math.max(maxY, e.start[1], e.end[1]);
    } else {
      minX = Math.min(minX, e.center[0] - e.radius);
      maxX = Math.max(maxX, e.center[0] + e.radius);
      minY = Math.min(minY, e.center[1] - e.radius);
      maxY = Math.max(maxY, e.center[1] + e.radius);
    }
  }
  if (!Number.isFinite(minX)) return null;
  return { width: maxX - minX, length: maxY - minY };
}

export function summarizeProfile(timeline: BodyTimeline): string {
  const h = `H ${fmt(timeline.height)} mm`;
  const p = timeline.profile;
  if (p.kind === 'rectangle') {
    return `Rettangolo ${fmt(p.width)} × ${fmt(p.length)} mm · ${h}`;
  }
  if (p.kind === 'circle') {
    return `Cerchio Ø ${fmt(p.radius * 2)} mm · ${h}`;
  }
  if (p.kind === 'polygon') {
    const b = getProfileBounds(p);
    const size = b ? ` · ${fmt(b.width)} × ${fmt(b.length)} mm` : '';
    return `Poligono (${p.points.length} pt${size}) · ${h}`;
  }
  const b = getProfileBounds(p);
  const size = b ? ` · ${fmt(b.width)} × ${fmt(b.length)} mm` : '';
  return `Profilo misto (${p.entities.length} entità${size}) · ${h}`;
}

export function summarizeFeature(f: Feature): string {
  switch (f.kind) {
    case 'hole': {
      const faceTag = f.face && f.face !== '+Z' ? ` · ${f.face}` : '';
      const sym = (f.mirror_x ? 2 : 1) * (f.mirror_y ? 2 : 1);
      const symTag = sym > 1 ? ` · ×${sym}` : '';
      return `Ø ${fmt(f.diameter)} mm · ${f.through ? 'passante' : `prof. ${fmt(f.depth)} mm`}${faceTag}${symTag}`;
    }
    case 'pocket': {
      const faceTag = f.face && f.face !== '+Z' ? ` · ${f.face}` : '';
      const sym = (f.mirror_x ? 2 : 1) * (f.mirror_y ? 2 : 1);
      const symTag = sym > 1 ? ` · ×${sym}` : '';
      return `${fmt(f.width)}×${fmt(f.length)} mm · ${f.through ? 'passante' : `prof. ${fmt(f.depth)} mm`}${faceTag}${symTag}`;
    }
    case 'boss': {
      const faceTag = f.face && f.face !== '+Z' ? ` · ${f.face}` : '';
      const sym = (f.mirror_x ? 2 : 1) * (f.mirror_y ? 2 : 1);
      const symTag = sym > 1 ? ` · ×${sym}` : '';
      return `Ø ${fmt(f.diameter)} · H ${fmt(f.height)} mm${faceTag}${symTag}`;
    }
    case 'fillet':
      return `R ${fmt(f.radius)} mm · ${EDGE_LABELS[f.edges]}`;
    case 'chamfer':
      return `${fmt(f.distance)} mm · ${EDGE_LABELS[f.edges]}`;
    case 'shell':
      return `parete ${fmt(f.thickness)} mm${f.depth ? ` · prof. ${fmt(f.depth)} mm` : ''} · ${f.opening}`;
    case 'box_add':
    case 'box_cut':
      return `${fmt(f.width)}×${fmt(f.length)}×${fmt(f.height)} mm`;
    case 'cylinder_add':
    case 'cylinder_cut':
      return `Ø ${fmt(f.diameter)} · H ${fmt(f.height)} mm`;
    case 'shaft_bore': {
      const faceTag = f.face && f.face !== '+Z' ? ` · ${f.face}` : '';
      const sym = (f.mirror_x ? 2 : 1) * (f.mirror_y ? 2 : 1);
      const symTag = sym > 1 ? ` · ×${sym}` : '';
      return `${SHAFT_LABELS[f.shape] ?? f.shape} · Ø ${fmt(f.diameter)} mm${faceTag}${symTag}`;
    }
    case 'thread_add':
    case 'thread_cut':
      return `Ø ${fmt(f.diameter)} · passo ${fmt(f.pitch)} mm`;
    case 'polygon_cut':
      return `${f.points.length} pt · passante`;
    case 'prism_add':
    case 'prism_cut':
      return `${f.points.length} pt · H ${fmt(f.height)} mm`;
    case 'feature_pattern':
      return `${f.mode} · ×${f.count}`;
    case 'pattern_add':
    case 'pattern_cut':
      return `${f.mode} · ×${f.count} · H ${fmt(f.height)} mm`;
    case 'oriented_extrude_add':
    case 'oriented_extrude_cut':
      return `H ${fmt(f.height)} mm`;
    case 'revolve_add':
    case 'revolve_cut':
      return `${fmt(f.angle)}°`;
    case 'loft_add':
    case 'loft_cut':
      return `${f.sections.length} sezioni`;
    case 'sweep_add':
    case 'sweep_cut':
      return `${f.path.length} punti`;
    case 'face_coupling':
      return `coppia lato ${f.role.toUpperCase()}`;
    case 'face_joint': {
      const n = f.reference.normal;
      const ax = Math.abs(n[0]);
      const ay = Math.abs(n[1]);
      const az = Math.abs(n[2]);
      const faceTag = ax >= ay && ax >= az ? (n[0] >= 0 ? '+X' : '-X') : ay >= ax && ay >= az ? (n[1] >= 0 ? '+Y' : '-Y') : n[2] >= 0 ? '+Z' : '-Z';
      const sym = (f.mirror_x ? 2 : 1) * (f.mirror_y ? 2 : 1);
      const symTag = sym > 1 ? ` · ×${sym}` : '';
      return `${f.style} · ${f.role === 'a' ? 'maschio' : 'femmina'} · ${faceTag} · prof. ${fmt(f.depth)} mm${symTag}`;
    }
    case 'face_fastener': {
      const sym = (f.mirror_x ? 2 : 1) * (f.mirror_y ? 2 : 1);
      return `${f.style} · Ø ${fmt(f.diameter)} · prof. ${fmt(f.depth)} mm${sym > 1 ? ` · ×${sym}` : ''}`;
    }
    case 'face_grid':
      return `${f.pattern} · passo ${fmt(f.pitch)} · nerv. ${fmt(f.web)} mm`;
    case 'face_opening':
      return `${fmt(f.width)}×${fmt(f.length)} mm${f.through ? ' · passante' : ` · prof. ${fmt(f.depth)} mm`}`;
    case 'face_hatch':
      return `${fmt(f.opening_width)}×${fmt(f.opening_length)} mm · ${f.layout === 'open' ? 'aperta' : 'chiusa'}`;
    case 'face_cartridge':
      return `${fmt(f.opening_width)}×${fmt(f.opening_length)} mm · ${f.variant}`;
    default:
      return 'su faccia';
  }
}

export function isIdentityScale(scale: Vec3): boolean {
  return scale.every((v) => Math.abs(v - 1) < 1e-4);
}

export function isUniformScale(scale: Vec3): boolean {
  return Math.abs(scale[0] - scale[1]) < 1e-4 && Math.abs(scale[1] - scale[2]) < 1e-4;
}

export function applyScaleChange(
  scale: Vec3,
  axis: 0 | 1 | 2,
  value: number,
  uniform: boolean
): Vec3 {
  if (!Number.isFinite(value) || value < 0.05) return scale;
  if (uniform) return [value, value, value];
  const next: Vec3 = [scale[0], scale[1], scale[2]];
  next[axis] = value;
  return next;
}

const MIN_DIM_MM = 0.5;
const MIN_SCALE = 0.05;

export function applyResizeToCadObject(
  obj: CadObject,
  payload: Omit<ResizePayload, 'id'>,
  featureMode: ResizeFeatureMode = 'fixed'
): CadObject {
  const { axis, sign, deltaMm, sizeBeforeMm } = payload;
  if (!Number.isFinite(deltaMm) || Math.abs(deltaMm) < 1e-6) return obj;

  const scaleAxis = Math.max(MIN_SCALE, Math.abs(obj.scale[axis] ?? 1));
  const effDelta = deltaMm / scaleAxis;
  const isAxisAligned = obj.rotation.every((r) => {
    const mod = Math.abs(r) % (Math.PI * 2);
    return mod < 1e-3 || Math.abs(mod - Math.PI * 2) < 1e-3;
  });

  const shiftPosition = (actualVisualDelta: number): Vec3 => {
    const next: Vec3 = [obj.position[0], obj.position[1], obj.position[2]];
    next[axis] += sign * (actualVisualDelta / 2);
    return next;
  };

  if (isAxisAligned) {
    if (obj.type === 'box') {
      const key = axis === 0 ? 'width' : axis === 1 ? 'depth' : 'height';
      const oldVal = Number(obj.params[key]);
      if (Number.isFinite(oldVal) && oldVal > 0) {
        const nextVal = Math.max(MIN_DIM_MM, oldVal + effDelta);
        const actualVisualDelta = (nextVal - oldVal) * scaleAxis;
        return {
          ...obj,
          params: { ...obj.params, [key]: Number(nextVal.toFixed(3)) },
          position: shiftPosition(actualVisualDelta)
        };
      }
    }

    if (obj.type === 'parametric' && obj.timeline) {
      const tl = obj.timeline;
      if (axis === 2) {
        const oldH = tl.height;
        const nextH = Math.max(MIN_DIM_MM, oldH + effDelta);
        const actualVisualDelta = (nextH - oldH) * scaleAxis;
        const nextPos: Vec3 = [obj.position[0], obj.position[1], obj.position[2]];
        if (sign === -1) nextPos[2] -= actualVisualDelta;
        return {
          ...obj,
          position: nextPos,
          timeline: adjustTimelineFeaturesOnResize(
            { ...tl, height: Number(nextH.toFixed(3)) },
            axis,
            oldH,
            nextH,
            featureMode
          )
        };
      }
      if (tl.profile.kind === 'rectangle') {
        const key = axis === 0 ? 'width' : 'length';
        const oldVal = tl.profile[key];
        const nextVal = Math.max(MIN_DIM_MM, oldVal + effDelta);
        const actualVisualDelta = (nextVal - oldVal) * scaleAxis;
        return {
          ...obj,
          position: shiftPosition(actualVisualDelta),
          timeline: adjustTimelineFeaturesOnResize(
            {
              ...tl,
              profile: { ...tl.profile, [key]: Number(nextVal.toFixed(3)) }
            },
            axis,
            oldVal,
            nextVal,
            featureMode
          )
        };
      }
      if (tl.profile.kind === 'circle') {
        const oldDiam = tl.profile.radius * 2;
        const nextDiam = Math.max(MIN_DIM_MM, oldDiam + effDelta);
        const nextRadius = nextDiam / 2;
        const actualVisualDelta = (nextDiam - oldDiam) * scaleAxis;
        return {
          ...obj,
          position: shiftPosition(actualVisualDelta),
          timeline: {
            ...tl,
            profile: { ...tl.profile, radius: Number(nextRadius.toFixed(3)) }
          }
        };
      }
    }

    if (obj.type === 'cylinder' || obj.type === 'cone') {
      if (axis === 2) {
        const oldH = Number(obj.params.height);
        if (Number.isFinite(oldH) && oldH > 0) {
          const nextH = Math.max(MIN_DIM_MM, oldH + effDelta);
          const actualVisualDelta = (nextH - oldH) * scaleAxis;
          return {
            ...obj,
            params: { ...obj.params, height: Number(nextH.toFixed(3)) },
            position: shiftPosition(actualVisualDelta)
          };
        }
      } else {
        const oldR = Number(obj.params.radius);
        if (Number.isFinite(oldR) && oldR > 0) {
          const oldDiam = oldR * 2;
          const nextDiam = Math.max(MIN_DIM_MM, oldDiam + effDelta);
          const actualVisualDelta = (nextDiam - oldDiam) * scaleAxis;
          return {
            ...obj,
            params: { ...obj.params, radius: Number((nextDiam / 2).toFixed(3)) },
            position: shiftPosition(actualVisualDelta)
          };
        }
      }
    }

    if (obj.type === 'sphere') {
      const oldR = Number(obj.params.radius);
      if (Number.isFinite(oldR) && oldR > 0) {
        const oldDiam = oldR * 2;
        const nextDiam = Math.max(MIN_DIM_MM, oldDiam + effDelta);
        const actualVisualDelta = (nextDiam - oldDiam) * scaleAxis;
        return {
          ...obj,
          params: { ...obj.params, radius: Number((nextDiam / 2).toFixed(3)) },
          position: shiftPosition(actualVisualDelta)
        };
      }
    }

    if (obj.type === 'extrusion' && axis === 2) {
      const oldH = Number(obj.params.height);
      if (Number.isFinite(oldH) && oldH > 0) {
        const nextH = Math.max(MIN_DIM_MM, oldH + effDelta);
        const actualVisualDelta = (nextH - oldH) * scaleAxis;
        const nextPos: Vec3 = [obj.position[0], obj.position[1], obj.position[2]];
        if (sign === -1) nextPos[2] -= actualVisualDelta;
        return {
          ...obj,
          params: { ...obj.params, height: Number(nextH.toFixed(3)) },
          position: nextPos
        };
      }
    }
  }

  // Fallback: scale along axis anchored at opposite face
  const baseSize = Math.max(MIN_DIM_MM, sizeBeforeMm);
  const targetSize = Math.max(MIN_DIM_MM, baseSize + deltaMm);
  const ratio = targetSize / baseSize;
  const nextScaleAxis = Math.max(MIN_SCALE, obj.scale[axis] * ratio);
  const actualVisualDelta = baseSize * (nextScaleAxis / Math.max(MIN_SCALE, obj.scale[axis]) - 1);
  const nextScale: Vec3 = [obj.scale[0], obj.scale[1], obj.scale[2]];
  nextScale[axis] = Number(nextScaleAxis.toFixed(4));
  return {
    ...obj,
    scale: nextScale,
    position: shiftPosition(actualVisualDelta)
  };
}

export interface CadBoundsMm {
  width: number;
  length: number;
  height: number;
  cx: number;
  cy: number;
  minZ: number;
  maxZ: number;
}

export function getCadBoundsMm(obj: CadObject): CadBoundsMm | null {
  const sx = Math.max(MIN_SCALE, Math.abs(obj.scale[0] ?? 1));
  const sy = Math.max(MIN_SCALE, Math.abs(obj.scale[1] ?? 1));
  const sz = Math.max(MIN_SCALE, Math.abs(obj.scale[2] ?? 1));
  const [px, py, pz] = obj.position;

  if (obj.type === 'box') {
    const w = Number(obj.params.width) * sx;
    const l = Number(obj.params.depth) * sy;
    const h = Number(obj.params.height) * sz;
    if (!Number.isFinite(w) || !Number.isFinite(l) || !Number.isFinite(h)) return null;
    return { width: w, length: l, height: h, cx: px, cy: py, minZ: pz - h / 2, maxZ: pz + h / 2 };
  }

  if (obj.type === 'cylinder' || obj.type === 'cone') {
    const r = Number(obj.params.radius);
    const h = Number(obj.params.height) * sz;
    if (!Number.isFinite(r) || !Number.isFinite(h)) return null;
    const w = r * 2 * sx;
    const l = r * 2 * sy;
    return { width: w, length: l, height: h, cx: px, cy: py, minZ: pz - h / 2, maxZ: pz + h / 2 };
  }

  if (obj.type === 'sphere') {
    const r = Number(obj.params.radius);
    if (!Number.isFinite(r)) return null;
    const w = r * 2 * sx;
    const l = r * 2 * sy;
    const h = r * 2 * sz;
    return { width: w, length: l, height: h, cx: px, cy: py, minZ: pz - h / 2, maxZ: pz + h / 2 };
  }

  if (obj.type === 'parametric' && obj.timeline) {
    const b = getProfileBounds(obj.timeline.profile);
    const h = obj.timeline.height * sz;
    if (!b || !Number.isFinite(h)) return null;
    const p = obj.timeline.profile;
    let cxOff = 0;
    let cyOff = 0;
    if (p.kind === 'rectangle' || p.kind === 'circle') {
      cxOff = p.x * sx;
      cyOff = p.y * sy;
    } else if (p.kind === 'polygon' && p.points.length >= 2) {
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      for (const [x, y] of p.points) {
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
      cxOff = ((minX + maxX) / 2) * sx;
      cyOff = ((minY + maxY) / 2) * sy;
    }
    return {
      width: b.width * sx,
      length: b.length * sy,
      height: h,
      cx: px + cxOff,
      cy: py + cyOff,
      minZ: pz,
      maxZ: pz + h
    };
  }

  if (obj.type === 'extrusion') {
    const pts = obj.params.points;
    const h = Number(obj.params.height) * sz;
    if (!Array.isArray(pts) || pts.length < 3 || !Number.isFinite(h)) return null;
    let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
    for (const pt of pts) {
      if (pt[0] < minX) minX = pt[0];
      if (pt[0] > maxX) maxX = pt[0];
      if (pt[1] < minY) minY = pt[1];
      if (pt[1] > maxY) maxY = pt[1];
    }
    return {
      width: (maxX - minX) * sx,
      length: (maxY - minY) * sy,
      height: h,
      cx: px + ((minX + maxX) / 2) * sx,
      cy: py + ((minY + maxY) / 2) * sy,
      minZ: pz,
      maxZ: pz + h
    };
  }

  return null;
}

export function alignCadObjects(
  lower: CadObject,
  upper: CadObject,
  mode: 'stack' | 'center-xy' | 'side-by-side'
): CadObject {
  const lb = getCadBoundsMm(lower);
  const ub = getCadBoundsMm(upper);
  if (!lb || !ub) return upper;

  const dx = lb.cx - ub.cx;
  const dy = lb.cy - ub.cy;
  if (mode === 'center-xy') {
    return { ...upper, position: [upper.position[0] + dx, upper.position[1] + dy, upper.position[2]] };
  }
  if (mode === 'stack') {
    const dz = lb.maxZ - ub.minZ;
    return {
      ...upper,
      position: [upper.position[0] + dx, upper.position[1] + dy, upper.position[2] + dz]
    };
  }
  // side-by-side for 3D printing
  const targetCx = lb.cx + lb.width / 2 + 8 + ub.width / 2;
  const dz = lb.minZ - ub.minZ;
  return {
    ...upper,
    position: [upper.position[0] + (targetCx - ub.cx), upper.position[1] + dy, upper.position[2] + dz]
  };
}

export function suggestJointSettings(
  lower: CadObject,
  upper: CadObject,
  kind: 'peg' | 'screw' | 'tongue' | 'trapezoid'
): { width: number; length: number; diameter: number; depth: number; count: number } {
  const lb = getCadBoundsMm(lower);
  const ub = getCadBoundsMm(upper);
  if (!lb || !ub) {
    return { width: 4, length: 3, diameter: 2, depth: 2, count: 1 };
  }
  const minW = Math.min(lb.width, ub.width);
  const minL = Math.min(lb.length, ub.length);
  const minH = Math.min(lb.height, ub.height);
  const minXY = Math.min(minW, minL);
  const round1 = (v: number) => Math.max(0.5, Number(v.toFixed(1)));

  const depth = Math.max(0.5, Math.min(minH * 0.5, Math.max(0.5, minH - 0.8)));
  const diameter = Math.max(1.5, Math.min(20, round1(minXY * 0.4)));
  const width = Math.max(2, Math.min(40, round1(minW * 0.45)));
  const length = Math.max(2, Math.min(40, round1(minL * 0.45)));

  void kind;
  return { width, length, diameter, depth: round1(depth), count: 1 };
}

export function validateJointFit(
  lower: CadObject,
  upper: CadObject,
  settings: {
    kind: string;
    width: number;
    length: number;
    diameter: number;
    depth: number;
    clearance: number;
  }
): string | null {
  const lb = getCadBoundsMm(lower);
  const ub = getCadBoundsMm(upper);
  if (!lb || !ub) return null;

  const minW = Math.min(lb.width, ub.width);
  const minL = Math.min(lb.length, ub.length);
  const minH = Math.min(lb.height, ub.height);
  const isPoly = settings.kind === 'tongue' || settings.kind === 'trapezoid';
  const reqW = (isPoly ? settings.width : settings.diameter) + 2 * settings.clearance + 0.8;
  const reqL = (isPoly ? settings.length : settings.diameter) + 2 * settings.clearance + 0.8;
  const reqH = settings.depth + 0.4;

  const parts: string[] = [];
  if (reqW > minW || reqL > minL) {
    parts.push(
      `ingombro ${fmt(isPoly ? settings.width : settings.diameter)}×${fmt(isPoly ? settings.length : settings.diameter)} mm (+ gioco)`
    );
  }
  if (reqH > minH) {
    parts.push(`profondità ${fmt(settings.depth)} mm su altezza ${fmt(minH)} mm`);
  }
  if (!parts.length) return null;

  return `Il pezzo più piccolo misura ${fmt(minW)} × ${fmt(minL)} × ${fmt(minH)} mm: ${parts.join(' e ')} supera il materiale disponibile. Ingrandisci i pezzi o clicca "Adatta misure".`;
}
