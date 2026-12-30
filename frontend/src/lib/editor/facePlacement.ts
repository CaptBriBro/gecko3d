import type { BodyTimeline, Feature, FeatureFace, Vec3 } from '../models/parametric';

export interface FaceOption {
  id: FeatureFace;
  label: string;
  shortLabel: string;
}

export const FEATURE_FACES: FaceOption[] = [
  { id: '+Z', label: 'Sopra (+Z)', shortLabel: '+Z' },
  { id: '-Z', label: 'Sotto (−Z)', shortLabel: '−Z' },
  { id: '+X', label: 'Destra (+X)', shortLabel: '+X' },
  { id: '-X', label: 'Sinistra (−X)', shortLabel: '−X' },
  { id: '+Y', label: 'Fronte (+Y)', shortLabel: '+Y' },
  { id: '-Y', label: 'Retro (−Y)', shortLabel: '−Y' }
];

export interface ShellInfo {
  thickness: number;
  opening: FeatureFace;
  depth?: number | null;
}

export interface TimelineBounds {
  xmin: number;
  xmax: number;
  ymin: number;
  ymax: number;
  zmin: number;
  zmax: number;
  xlen: number;
  ylen: number;
  zlen: number;
  shell: ShellInfo | null;
}

export interface Rect2D {
  uMin: number;
  uMax: number;
  vMin: number;
  vMax: number;
}

export interface FaceFrame {
  face: FeatureFace;
  width: number;
  height: number;
  depthSpan: number;
  uMin: number;
  uMax: number;
  vMin: number;
  vMax: number;
  origin: Vec3;
  xDir: Vec3;
  yDir: Vec3;
  normal: Vec3;
  /** True when the face itself is open (matches shell.opening) and cavityRect is empty air. */
  isShellOpening: boolean;
  /** Inner hollow projection (in face U/V coordinates), when a shell is active. */
  cavityRect: Rect2D | null;
  wallThickness: number | null;
  /** Non-null when the shell has an explicit blind depth (so the recessed floor is solid). */
  cavityDepth: number | null;
  uLabel: string;
  vLabel: string;
}

export interface FeatureFootprint {
  shape: 'rect' | 'circle';
  w: number;
  h: number;
  depth: number;
  through: boolean;
}

export interface FeatureMargins {
  uMin: number;
  uMax: number;
  vMin: number;
  vMax: number;
  left: number;
  right: number;
  bottom: number;
  top: number;
  minEdge: number;
  fitsOuter: boolean;
  insideCavity: boolean;
  overlapsRim: boolean;
  status: 'ok' | 'rim' | 'cavity' | 'outside';
  message: string;
}

export type PlacedFeature = Extract<Feature, { kind: 'hole' | 'pocket' | 'shaft_bore' | 'boss' }>;

export function isPlacedFeature(f: Feature): f is PlacedFeature {
  return f.kind === 'hole' || f.kind === 'pocket' || f.kind === 'shaft_bore' || f.kind === 'boss';
}

export function getFeatureFace(f: PlacedFeature): FeatureFace {
  return f.face ?? '+Z';
}

function getProfileXYBounds(profile: BodyTimeline['profile']): { xmin: number; xmax: number; ymin: number; ymax: number } {
  if (profile.kind === 'rectangle') {
    const cx = profile.x ?? 0;
    const cy = profile.y ?? 0;
    return {
      xmin: cx - profile.width / 2,
      xmax: cx + profile.width / 2,
      ymin: cy - profile.length / 2,
      ymax: cy + profile.length / 2
    };
  }
  if (profile.kind === 'circle') {
    const cx = profile.x ?? 0;
    const cy = profile.y ?? 0;
    return {
      xmin: cx - profile.radius,
      xmax: cx + profile.radius,
      ymin: cy - profile.radius,
      ymax: cy + profile.radius
    };
  }
  if (profile.kind === 'polygon' && profile.points.length >= 2) {
    let xmin = Infinity;
    let xmax = -Infinity;
    let ymin = Infinity;
    let ymax = -Infinity;
    for (const [x, y] of profile.points) {
      if (x < xmin) xmin = x;
      if (x > xmax) xmax = x;
      if (y < ymin) ymin = y;
      if (y > ymax) ymax = y;
    }
    return { xmin, xmax, ymin, ymax };
  }
  if (profile.kind === 'mixed' && profile.entities.length > 0) {
    let xmin = Infinity;
    let xmax = -Infinity;
    let ymin = Infinity;
    let ymax = -Infinity;
    for (const e of profile.entities) {
      if (e.kind === 'segment') {
        xmin = Math.min(xmin, e.start[0], e.end[0]);
        xmax = Math.max(xmax, e.start[0], e.end[0]);
        ymin = Math.min(ymin, e.start[1], e.end[1]);
        ymax = Math.max(ymax, e.start[1], e.end[1]);
      } else {
        xmin = Math.min(xmin, e.center[0] - e.radius);
        xmax = Math.max(xmax, e.center[0] + e.radius);
        ymin = Math.min(ymin, e.center[1] - e.radius);
        ymax = Math.max(ymax, e.center[1] + e.radius);
      }
    }
    if (Number.isFinite(xmin)) return { xmin, xmax, ymin, ymax };
  }
  return { xmin: -15, xmax: 15, ymin: -10, ymax: 10 };
}

export function getTimelineBounds(timeline: BodyTimeline, beforeFeatureId?: string): TimelineBounds {
  const xy = getProfileXYBounds(timeline.profile);
  let shell: ShellInfo | null = null;
  for (const f of timeline.features) {
    if (beforeFeatureId && f.id === beforeFeatureId) break;
    if (f.enabled && f.kind === 'shell') {
      shell = { thickness: f.thickness, opening: f.opening, depth: f.depth ?? null };
    }
  }
  const zmin = 0;
  const zmax = Math.max(0.01, timeline.height);
  return {
    xmin: xy.xmin,
    xmax: xy.xmax,
    ymin: xy.ymin,
    ymax: xy.ymax,
    zmin,
    zmax,
    xlen: Math.max(0.01, xy.xmax - xy.xmin),
    ylen: Math.max(0.01, xy.ymax - xy.ymin),
    zlen: Math.max(0.01, zmax - zmin),
    shell
  };
}

function getShellCavityRect(
  face: FeatureFace,
  uMin: number,
  uMax: number,
  vMin: number,
  vMax: number,
  shell: ShellInfo | null
): { isShellOpening: boolean; cavityRect: Rect2D | null; wallThickness: number | null; cavityDepth: number | null } {
  if (!shell) return { isShellOpening: false, cavityRect: null, wallThickness: null, cavityDepth: null };
  const t = shell.thickness;
  const op = shell.opening;
  const cavityDepth = shell.depth != null && shell.depth > 0 ? shell.depth : null;
  const isShellOpening = face === op;
  if (isShellOpening) {
    if (uMax - uMin <= 2 * t || vMax - vMin <= 2 * t) {
      return { isShellOpening: true, cavityRect: null, wallThickness: t, cavityDepth };
    }
    return {
      isShellOpening: true,
      cavityRect: { uMin: uMin + t, uMax: uMax - t, vMin: vMin + t, vMax: vMax - t },
      wallThickness: t,
      cavityDepth
    };
  }
  // Opposite or perpendicular walls: show inner cavity projection as dashed guide.
  const c: Rect2D = { uMin: uMin + t, uMax: uMax - t, vMin: vMin + t, vMax: vMax - t };
  if (face === '+X' || face === '-X') {
    if (op === '+Z') { c.vMax = vMax; if (cavityDepth != null) c.vMin = Math.max(c.vMin, vMax - cavityDepth); }
    else if (op === '-Z') { c.vMin = vMin; if (cavityDepth != null) c.vMax = Math.min(c.vMax, vMin + cavityDepth); }
    else if (op === '+Y') { c.uMax = uMax; if (cavityDepth != null) c.uMin = Math.max(c.uMin, uMax - cavityDepth); }
    else if (op === '-Y') { c.uMin = uMin; if (cavityDepth != null) c.uMax = Math.min(c.uMax, uMin + cavityDepth); }
  } else if (face === '+Y' || face === '-Y') {
    if (op === '+Z') { c.vMax = vMax; if (cavityDepth != null) c.vMin = Math.max(c.vMin, vMax - cavityDepth); }
    else if (op === '-Z') { c.vMin = vMin; if (cavityDepth != null) c.vMax = Math.min(c.vMax, vMin + cavityDepth); }
    else if (op === '+X') { c.uMax = uMax; if (cavityDepth != null) c.uMin = Math.max(c.uMin, uMax - cavityDepth); }
    else if (op === '-X') { c.uMin = uMin; if (cavityDepth != null) c.uMax = Math.min(c.uMax, uMin + cavityDepth); }
  } else if (face === '+Z' || face === '-Z') {
    if (op === '+X') { c.uMax = uMax; if (cavityDepth != null) c.uMin = Math.max(c.uMin, uMax - cavityDepth); }
    else if (op === '-X') { c.uMin = uMin; if (cavityDepth != null) c.uMax = Math.min(c.uMax, uMin + cavityDepth); }
    else if (op === '+Y') { c.vMax = vMax; if (cavityDepth != null) c.vMin = Math.max(c.vMin, vMax - cavityDepth); }
    else if (op === '-Y') { c.vMin = vMin; if (cavityDepth != null) c.vMax = Math.min(c.vMax, vMin + cavityDepth); }
  }
  const valid = c.uMax > c.uMin && c.vMax > c.vMin;
  return { isShellOpening: false, cavityRect: valid ? c : null, wallThickness: t, cavityDepth };
}

export function getFaceFrame(bounds: TimelineBounds, face: FeatureFace): FaceFrame {
  const cx = (bounds.xmin + bounds.xmax) / 2;
  const cy = (bounds.ymin + bounds.ymax) / 2;
  const cz = (bounds.zmin + bounds.zmax) / 2;

  if (face === '+Z' || face === '-Z') {
    const isTop = face === '+Z';
    const sh = getShellCavityRect(face, bounds.xmin, bounds.xmax, bounds.ymin, bounds.ymax, bounds.shell);
    return {
      face,
      width: bounds.xlen,
      height: bounds.ylen,
      depthSpan: bounds.zlen,
      uMin: bounds.xmin,
      uMax: bounds.xmax,
      vMin: bounds.ymin,
      vMax: bounds.ymax,
      origin: [0, 0, isTop ? bounds.zmax : bounds.zmin],
      xDir: [1, 0, 0],
      yDir: [0, 1, 0],
      normal: [0, 0, isTop ? 1 : -1],
      ...sh,
      uLabel: 'X',
      vLabel: 'Y'
    };
  }

  if (face === '+X' || face === '-X') {
    const isPos = face === '+X';
    const uMin = -bounds.ylen / 2;
    const uMax = bounds.ylen / 2;
    const vMin = -bounds.zlen / 2;
    const vMax = bounds.zlen / 2;
    const sh = getShellCavityRect(face, uMin, uMax, vMin, vMax, bounds.shell);
    return {
      face,
      width: bounds.ylen,
      height: bounds.zlen,
      depthSpan: bounds.xlen,
      uMin,
      uMax,
      vMin,
      vMax,
      origin: [isPos ? bounds.xmax : bounds.xmin, cy, cz],
      xDir: [0, 1, 0],
      yDir: [0, 0, 1],
      normal: [isPos ? 1 : -1, 0, 0],
      ...sh,
      uLabel: 'Y',
      vLabel: 'Z'
    };
  }

  const isPos = face === '+Y';
  const uMin = -bounds.xlen / 2;
  const uMax = bounds.xlen / 2;
  const vMin = -bounds.zlen / 2;
  const vMax = bounds.zlen / 2;
  const sh = getShellCavityRect(face, uMin, uMax, vMin, vMax, bounds.shell);
  return {
    face,
    width: bounds.xlen,
    height: bounds.zlen,
    depthSpan: bounds.ylen,
    uMin,
    uMax,
    vMin,
    vMax,
    origin: [cx, isPos ? bounds.ymax : bounds.ymin, cz],
    xDir: [1, 0, 0],
    yDir: [0, 0, 1],
    normal: [0, isPos ? 1 : -1, 0],
    ...sh,
    uLabel: 'X',
    vLabel: 'Z'
  };
}

export function computeFeatureFootprint(f: PlacedFeature, depthSpan: number): FeatureFootprint {
  if (f.kind === 'pocket') {
    return {
      shape: 'rect',
      w: Math.max(0.01, f.width),
      h: Math.max(0.01, f.length),
      depth: f.through ? depthSpan : Math.max(0.01, f.depth),
      through: f.through
    };
  }
  if (f.kind === 'hole') {
    const d = Math.max(0.01, f.diameter);
    return {
      shape: 'circle',
      w: d,
      h: d,
      depth: f.through ? depthSpan : Math.max(0.01, f.depth),
      through: f.through
    };
  }
  if (f.kind === 'boss') {
    const d = Math.max(0.01, f.diameter);
    return {
      shape: 'circle',
      w: d,
      h: d,
      depth: Math.max(0.01, f.height),
      through: false
    };
  }
  const d = Math.max(0.01, f.diameter + 2 * (f.clearance ?? 0));
  const through = f.blind_depth == null;
  return {
    shape: 'circle',
    w: d,
    h: d,
    depth: through ? depthSpan : Math.max(0.01, f.blind_depth ?? depthSpan),
    through
  };
}

const fmt = (n: number) => Number(n.toFixed(2)).toString();

export function computeFeatureMargins(frame: FaceFrame, f: PlacedFeature): FeatureMargins {
  const fp = computeFeatureFootprint(f, frame.depthSpan);
  const hw = fp.w / 2;
  const hh = fp.h / 2;
  const uMin = f.x - hw;
  const uMax = f.x + hw;
  const vMin = f.y - hh;
  const vMax = f.y + hh;
  const left = uMin - frame.uMin;
  const right = frame.uMax - uMax;
  const bottom = vMin - frame.vMin;
  const top = frame.vMax - vMax;
  const minEdge = Math.min(left, right, bottom, top);
  const eps = 1e-4;
  const fitsOuter = minEdge >= -eps;

  let insideCavity = false;
  let overlapsRim = false;
  if (frame.isShellOpening && frame.cavityRect) {
    const c = frame.cavityRect;
    insideCavity = uMin >= c.uMin - eps && uMax <= c.uMax + eps && vMin >= c.vMin - eps && vMax <= c.vMax + eps;
    const completelyOutsideFace =
      uMax <= frame.uMin + eps || uMin >= frame.uMax - eps || vMax <= frame.vMin + eps || vMin >= frame.vMax - eps;
    overlapsRim = !insideCavity && !completelyOutsideFace;
  }

  let status: FeatureMargins['status'] = 'ok';
  let message = `Ci sta · margine min ${fmt(Math.max(0, minEdge))} mm`;

  if (!fitsOuter) {
    const completelyOutside =
      uMax <= frame.uMin + eps || uMin >= frame.uMax - eps || vMax <= frame.vMin + eps || vMin >= frame.vMax - eps;
    if (completelyOutside) {
      status = 'outside';
      message = `Fuori dalla faccia di ${fmt(Math.abs(minEdge))} mm`;
    } else if (overlapsRim) {
      status = 'rim';
      message = `Sul bordo esterno · sporge ${fmt(Math.abs(minEdge))} mm (taglio parziale OK)`;
    } else {
      status = 'outside';
      message = `Sporge oltre il bordo di ${fmt(Math.abs(minEdge))} mm`;
    }
  } else if (insideCavity) {
    if (frame.cavityDepth != null && frame.cavityDepth > 0) {
      status = 'ok';
      message = `Sul fondo svuotato (prof. ${fmt(frame.cavityDepth)} mm)`;
    } else if (fp.through) {
      status = 'ok';
      message = 'Passante: fora la parete opposta/fondo';
    } else if (frame.wallThickness != null && fp.depth >= frame.depthSpan - frame.wallThickness - eps) {
      status = 'ok';
      message = 'Raggiunge il fondo della cavità';
    } else {
      status = 'cavity';
      message = 'Nel vuoto interno: attiva Passante, sposta sul bordo o scegli un’altra faccia';
    }
  } else if (overlapsRim) {
    status = 'rim';
    message = 'Taglia il bordo della parete svuotata';
  }

  return {
    uMin,
    uMax,
    vMin,
    vMax,
    left,
    right,
    bottom,
    top,
    minEdge,
    fitsOuter,
    insideCavity,
    overlapsRim,
    status,
    message
  };
}

export function getFloorInsetAt(frame: FaceFrame, shell: ShellInfo | null | undefined, u: number, v: number): number {
  if (!shell || shell.depth == null || shell.depth <= 0) return 0;
  if (!frame.isShellOpening || !frame.cavityRect) return 0;
  const c = frame.cavityRect;
  if (u >= c.uMin && u <= c.uMax && v >= c.vMin && v <= c.vMax) {
    return shell.depth;
  }
  return 0;
}

export function faceLocalToVec3(frame: FaceFrame, u: number, v: number, nOffset = 0): Vec3 {
  return [
    frame.origin[0] + frame.xDir[0] * u + frame.yDir[0] * v + frame.normal[0] * nOffset,
    frame.origin[1] + frame.xDir[1] * u + frame.yDir[1] * v + frame.normal[1] * nOffset,
    frame.origin[2] + frame.xDir[2] * u + frame.yDir[2] * v + frame.normal[2] * nOffset
  ];
}

export function normalToAxisFace(n: Vec3): FeatureFace {
  const ax = Math.abs(n[0]);
  const ay = Math.abs(n[1]);
  const az = Math.abs(n[2]);
  if (ax >= ay && ax >= az) return n[0] >= 0 ? '+X' : '-X';
  if (ay >= ax && ay >= az) return n[1] >= 0 ? '+Y' : '-Y';
  return n[2] >= 0 ? '+Z' : '-Z';
}

export function referenceToFaceLocal(
  bounds: TimelineBounds,
  ref: { fractions: Vec3; normal: Vec3 }
): { face: FeatureFace; x: number; y: number } {
  const face = normalToAxisFace(ref.normal);
  const frame = getFaceFrame(bounds, face);
  const px = bounds.xmin + ref.fractions[0] * bounds.xlen;
  const py = bounds.ymin + ref.fractions[1] * bounds.ylen;
  const pz = bounds.zmin + ref.fractions[2] * bounds.zlen;
  const rx = px - frame.origin[0];
  const ry = py - frame.origin[1];
  const rz = pz - frame.origin[2];
  const x = rx * frame.xDir[0] + ry * frame.xDir[1] + rz * frame.xDir[2];
  const y = rx * frame.yDir[0] + ry * frame.yDir[1] + rz * frame.yDir[2];
  return { face, x: Number(x.toFixed(2)), y: Number(y.toFixed(2)) };
}

export function faceLocalToReference(
  bounds: TimelineBounds,
  face: FeatureFace,
  x: number,
  y: number
): { fractions: Vec3; normal: Vec3; x_dir: Vec3; anchor: null } {
  const frame = getFaceFrame(bounds, face);
  const floorInset = getFloorInsetAt(frame, bounds.shell, x, y);
  const localPt = faceLocalToVec3(frame, x, y, -floorInset);
  const clamp01 = (v: number) => Math.max(0, Math.min(1, Number(v.toFixed(6))));
  return {
    fractions: [
      clamp01((localPt[0] - bounds.xmin) / bounds.xlen),
      clamp01((localPt[1] - bounds.ymin) / bounds.ylen),
      clamp01((localPt[2] - bounds.zmin) / bounds.zlen)
    ],
    normal: [...frame.normal] as Vec3,
    x_dir: [...frame.xDir] as Vec3,
    anchor: null
  };
}

export function snapFaceCenterOnRim(
  frame: FaceFrame,
  f: PlacedFeature,
  side: 'left' | 'right' | 'top' | 'bottom'
): { x: number; y: number } {
  const fp = computeFeatureFootprint(f, frame.depthSpan);
  const wall = frame.wallThickness ?? Math.min(fp.w, fp.h);
  const insetU = Math.min(fp.w / 2, wall / 2);
  const insetV = Math.min(fp.h / 2, wall / 2);
  if (side === 'left') return { x: Number((frame.uMin + insetU).toFixed(2)), y: 0 };
  if (side === 'right') return { x: Number((frame.uMax - insetU).toFixed(2)), y: 0 };
  if (side === 'bottom') return { x: 0, y: Number((frame.vMin + insetV).toFixed(2)) };
  return { x: 0, y: Number((frame.vMax - insetV).toFixed(2)) };
}

export function getSymmetricPositions(
  x: number,
  y: number,
  mirrorX = false,
  mirrorY = false
): [number, number][] {
  const xs = [x];
  if (mirrorX && Math.abs(x) > 1e-6) xs.push(-x);
  const ys = [y];
  if (mirrorY && Math.abs(y) > 1e-6) ys.push(-y);
  const out: [number, number][] = [];
  for (const px of xs) {
    for (const py of ys) out.push([px, py]);
  }
  return out;
}

export type MarginEdge = 'left' | 'right' | 'top' | 'bottom';

/** Convert a desired mm distance from one face edge into the updated feature center (x or y). */
export function applyEdgeMargin(
  frame: FaceFrame,
  f: PlacedFeature,
  edge: MarginEdge,
  distanceMm: number
): { x?: number; y?: number } {
  const fp = computeFeatureFootprint(f, frame.depthSpan);
  const hw = fp.w / 2;
  const hh = fp.h / 2;
  if (edge === 'left') return { x: Number((frame.uMin + distanceMm + hw).toFixed(2)) };
  if (edge === 'right') return { x: Number((frame.uMax - distanceMm - hw).toFixed(2)) };
  if (edge === 'bottom') return { y: Number((frame.vMin + distanceMm + hh).toFixed(2)) };
  return { y: Number((frame.vMax - distanceMm - hh).toFixed(2)) };
}
