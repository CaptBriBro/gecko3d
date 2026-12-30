import type { Point, PolygonProfile, Profile } from '../models/parametric';

export interface SketchViewBox {
  cx: number;
  cy: number;
  halfW: number;
  halfH: number;
}

export type RectHandle = 'e' | 'w' | 'n' | 's' | 'ne' | 'nw' | 'se' | 'sw';

const MIN_HALF_W = 0.5;
const MAX_HALF_W = 2000;
const MIN_RECT_DIM = 0.2;

function round3(n: number): number {
  return Number(n.toFixed(3));
}

export function getProfileExtents(
  profile: Profile
): { minX: number; maxX: number; minY: number; maxY: number } | null {
  if (profile.kind === 'rectangle') {
    const hw = profile.width / 2;
    const hl = profile.length / 2;
    return {
      minX: profile.x - hw,
      maxX: profile.x + hw,
      minY: profile.y - hl,
      maxY: profile.y + hl
    };
  }
  if (profile.kind === 'circle') {
    return {
      minX: profile.x - profile.radius,
      maxX: profile.x + profile.radius,
      minY: profile.y - profile.radius,
      maxY: profile.y + profile.radius
    };
  }
  if (profile.kind === 'polygon') {
    if (!profile.points.length) return null;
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
    return { minX, maxX, minY, maxY };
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
  return { minX, maxX, minY, maxY };
}

export function computeFitView(profile: Profile, aspect = 1.45): SketchViewBox {
  const safeAspect = Number.isFinite(aspect) && aspect > 0.2 ? aspect : 1.45;
  const ext = getProfileExtents(profile);
  if (!ext) {
    return { cx: 0, cy: 0, halfW: 25, halfH: 25 / safeAspect };
  }
  const cx = (ext.minX + ext.maxX) / 2;
  const cy = (ext.minY + ext.maxY) / 2;
  const w = Math.max(0.5, ext.maxX - ext.minX);
  const h = Math.max(0.5, ext.maxY - ext.minY);
  const pad = 1.45;
  const halfWFromW = (w / 2) * pad;
  const halfWFromH = (h / 2) * pad * safeAspect;
  const halfW = Math.min(MAX_HALF_W, Math.max(2.2, halfWFromW, halfWFromH));
  return { cx, cy, halfW, halfH: halfW / safeAspect };
}

export function zoomViewAt(
  view: SketchViewBox,
  worldX: number,
  worldY: number,
  factor: number
): SketchViewBox {
  if (!Number.isFinite(factor) || factor <= 0) return view;
  const aspect = view.halfW / Math.max(1e-6, view.halfH);
  const nextHalfW = Math.min(MAX_HALF_W, Math.max(MIN_HALF_W, view.halfW * factor));
  const ratio = nextHalfW / Math.max(1e-6, view.halfW);
  const nextHalfH = nextHalfW / aspect;
  return {
    cx: worldX + (view.cx - worldX) * ratio,
    cy: worldY + (view.cy - worldY) * ratio,
    halfW: nextHalfW,
    halfH: nextHalfH
  };
}

export function adaptiveGridSteps(halfW: number): { minor: number; major: number } {
  const span = Math.max(0.5, halfW * 2);
  if (span <= 6) return { minor: 0.1, major: 0.5 };
  if (span <= 14) return { minor: 0.25, major: 1 };
  if (span <= 30) return { minor: 0.5, major: 2.5 };
  if (span <= 70) return { minor: 1, major: 5 };
  if (span <= 160) return { minor: 2, major: 10 };
  if (span <= 380) return { minor: 5, major: 25 };
  if (span <= 900) return { minor: 10, major: 50 };
  if (span <= 2000) return { minor: 25, major: 100 };
  return { minor: 50, major: 250 };
}

export function snapPoint(x: number, y: number, step: number, enabled = true): Point {
  if (!enabled || !Number.isFinite(step) || step <= 0) {
    return [round3(x), round3(y)];
  }
  return [round3(Math.round(x / step) * step), round3(Math.round(y / step) * step)];
}

export function regularPolygon(sides: number, radius: number, cx = 0, cy = 0): Point[] {
  const n = Math.max(3, Math.round(sides));
  const r = Math.max(0.5, radius);
  const pts: Point[] = [];
  for (let i = 0; i < n; i++) {
    const a = (i * 2 * Math.PI) / n;
    pts.push([round3(cx + r * Math.cos(a)), round3(cy + r * Math.sin(a))]);
  }
  return pts;
}

export function lShapePolygon(width: number, length: number, leg: number): Point[] {
  const w = Math.max(2, width);
  const l = Math.max(2, length);
  const t = Math.max(0.5, Math.min(leg, Math.min(w, l) * 0.75));
  const hw = w / 2;
  const hl = l / 2;
  return [
    [round3(-hw), round3(-hl)],
    [round3(hw), round3(-hl)],
    [round3(hw), round3(-hl + t)],
    [round3(-hw + t), round3(-hl + t)],
    [round3(-hw + t), round3(hl)],
    [round3(-hw), round3(hl)]
  ];
}

export function translateProfile(profile: Profile, dx: number, dy: number): Profile {
  if (profile.kind === 'rectangle' || profile.kind === 'circle') {
    return { ...profile, x: round3(profile.x + dx), y: round3(profile.y + dy) };
  }
  if (profile.kind === 'polygon') {
    return {
      ...profile,
      points: profile.points.map(([x, y]) => [round3(x + dx), round3(y + dy)] as Point)
    };
  }
  return profile;
}

export function centerProfile(profile: Profile): Profile {
  const ext = getProfileExtents(profile);
  if (!ext) return profile;
  const cx = (ext.minX + ext.maxX) / 2;
  const cy = (ext.minY + ext.maxY) / 2;
  return translateProfile(profile, -cx, -cy);
}

export function rotateProfile90(profile: Profile): Profile {
  if (profile.kind === 'rectangle') {
    return { ...profile, width: profile.length, length: profile.width };
  }
  if (profile.kind === 'polygon') {
    const ext = getProfileExtents(profile);
    if (!ext) return profile;
    const cx = (ext.minX + ext.maxX) / 2;
    const cy = (ext.minY + ext.maxY) / 2;
    return {
      ...profile,
      points: profile.points.map(
        ([x, y]) => [round3(cx - (y - cy)), round3(cy + (x - cx))] as Point
      )
    };
  }
  return profile;
}

export function resizeRectangleHandle(
  profile: Extract<Profile, { kind: 'rectangle' }>,
  handle: RectHandle,
  targetX: number,
  targetY: number
): Extract<Profile, { kind: 'rectangle' }> {
  let left = profile.x - profile.width / 2;
  let right = profile.x + profile.width / 2;
  let bottom = profile.y - profile.length / 2;
  let top = profile.y + profile.length / 2;

  if (handle.includes('e')) right = Math.max(left + MIN_RECT_DIM, targetX);
  if (handle.includes('w')) left = Math.min(right - MIN_RECT_DIM, targetX);
  if (handle.includes('n')) top = Math.max(bottom + MIN_RECT_DIM, targetY);
  if (handle.includes('s')) bottom = Math.min(top - MIN_RECT_DIM, targetY);

  return {
    kind: 'rectangle',
    x: round3((left + right) / 2),
    y: round3((bottom + top) / 2),
    width: round3(right - left),
    length: round3(top - bottom)
  };
}

export function updatePolygonVertex(
  profile: PolygonProfile,
  idx: number,
  pt: Point
): PolygonProfile {
  if (idx < 0 || idx >= profile.points.length) return profile;
  return {
    ...profile,
    points: profile.points.map((p, i) => (i === idx ? [round3(pt[0]), round3(pt[1])] : p))
  };
}

export function insertPolygonMidpoint(profile: PolygonProfile, edgeIdx: number): PolygonProfile {
  const n = profile.points.length;
  if (edgeIdx < 0 || edgeIdx >= n) return profile;
  const a = profile.points[edgeIdx];
  const b = profile.points[(edgeIdx + 1) % n];
  const mid: Point = [round3((a[0] + b[0]) / 2), round3((a[1] + b[1]) / 2)];
  const next = [...profile.points];
  next.splice(edgeIdx + 1, 0, mid);
  return { ...profile, points: next };
}

export function removePolygonVertex(profile: PolygonProfile, idx: number): PolygonProfile {
  if (profile.points.length <= 3 || idx < 0 || idx >= profile.points.length) return profile;
  return {
    ...profile,
    points: profile.points.filter((_, i) => i !== idx)
  };
}

export function profileMetrics(
  profile: Profile
): { width: number; length: number; area: number; perimeter: number } | null {
  if (profile.kind === 'rectangle') {
    return {
      width: round3(profile.width),
      length: round3(profile.length),
      area: round3(profile.width * profile.length),
      perimeter: round3(2 * (profile.width + profile.length))
    };
  }
  if (profile.kind === 'circle') {
    const d = profile.radius * 2;
    return {
      width: round3(d),
      length: round3(d),
      area: round3(Math.PI * profile.radius * profile.radius),
      perimeter: round3(2 * Math.PI * profile.radius)
    };
  }
  if (profile.kind === 'polygon' && profile.points.length >= 3) {
    const ext = getProfileExtents(profile)!;
    let sum = 0;
    let perim = 0;
    const pts = profile.points;
    for (let i = 0; i < pts.length; i++) {
      const [x1, y1] = pts[i];
      const [x2, y2] = pts[(i + 1) % pts.length];
      sum += x1 * y2 - x2 * y1;
      perim += Math.hypot(x2 - x1, y2 - y1);
    }
    return {
      width: round3(ext.maxX - ext.minX),
      length: round3(ext.maxY - ext.minY),
      area: round3(Math.abs(sum) / 2),
      perimeter: round3(perim)
    };
  }
  return null;
}
