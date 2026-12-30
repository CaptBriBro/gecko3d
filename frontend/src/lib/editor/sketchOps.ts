import type { MixedEntity, MixedProfile, Point, PolygonProfile, Profile } from '../models/parametric';

export type SketchCombineMode = 'union' | 'cut' | 'replace';

export type SketchOpResult =
  | { ok: true; profile: Profile; notice?: string }
  | { ok: false; error: string };

const EPS = 1e-6;
const MIN_DIM = 0.2;

function r3(n: number): number {
  return Number(n.toFixed(3));
}

function signedArea(pts: Point[]): number {
  let s = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x1, y1] = pts[i];
    const [x2, y2] = pts[(i + 1) % pts.length];
    s += x1 * y2 - x2 * y1;
  }
  return s / 2;
}

function ensureCCW(pts: Point[]): Point[] {
  return signedArea(pts) < 0 ? [...pts].reverse() : pts;
}

function cleanPolygon(raw: Point[]): Point[] {
  const out: Point[] = [];
  for (const [x, y] of raw) {
    const p: Point = [r3(x), r3(y)];
    if (!out.length || Math.hypot(p[0] - out[out.length - 1][0], p[1] - out[out.length - 1][1]) > 0.005) {
      out.push(p);
    }
  }
  while (
    out.length > 2 &&
    Math.hypot(out[0][0] - out[out.length - 1][0], out[0][1] - out[out.length - 1][1]) <= 0.005
  ) {
    out.pop();
  }
  // Remove strictly collinear intermediate vertices
  let changed = true;
  while (changed && out.length > 3) {
    changed = false;
    for (let i = 0; i < out.length; i++) {
      const a = out[(i - 1 + out.length) % out.length];
      const b = out[i];
      const c = out[(i + 1) % out.length];
      const abx = b[0] - a[0];
      const aby = b[1] - a[1];
      const bcx = c[0] - b[0];
      const bcy = c[1] - b[1];
      const cross = abx * bcy - aby * bcx;
      const dot = abx * bcx + aby * bcy;
      if (Math.abs(cross) < 1e-4 && dot >= 0) {
        out.splice(i, 1);
        changed = true;
        break;
      }
    }
  }
  // Guarantee unique rounded coordinates for backend validator
  const seen = new Set<string>();
  const uniq: Point[] = [];
  for (const p of out) {
    const key = `${p[0]},${p[1]}`;
    if (!seen.has(key)) {
      seen.add(key);
      uniq.push(p);
    }
  }
  return ensureCCW(uniq);
}

export function profileToPoints(profile: Profile, circleSegs = 40): Point[] | null {
  if (profile.kind === 'rectangle') {
    const hw = profile.width / 2;
    const hl = profile.length / 2;
    return ensureCCW([
      [profile.x - hw, profile.y - hl],
      [profile.x + hw, profile.y - hl],
      [profile.x + hw, profile.y + hl],
      [profile.x - hw, profile.y + hl]
    ]);
  }
  if (profile.kind === 'circle') {
    const pts: Point[] = [];
    for (let i = 0; i < circleSegs; i++) {
      const a = (i * 2 * Math.PI) / circleSegs;
      pts.push([r3(profile.x + profile.radius * Math.cos(a)), r3(profile.y + profile.radius * Math.sin(a))]);
    }
    return pts;
  }
  if (profile.kind === 'polygon' && profile.points.length >= 3) {
    return cleanPolygon(profile.points);
  }
  return null;
}

function pointInPoly(pt: Point, poly: Point[]): boolean {
  let inside = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, yi] = poly[i];
    const [xj, yj] = poly[j];
    const hit = yi > pt[1] !== yj > pt[1] && pt[0] < ((xj - xi) * (pt[1] - yi)) / (yj - yi) + xi;
    if (hit) inside = !inside;
  }
  return inside;
}

function pointToSegDist(p: Point, a: Point, b: Point): number {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const lenSq = dx * dx + dy * dy;
  if (lenSq < EPS) return Math.hypot(p[0] - a[0], p[1] - a[1]);
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / lenSq));
  return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
}

function segIntersect(a1: Point, a2: Point, b1: Point, b2: Point): { t: number; u: number; pt: Point } | null {
  const dax = a2[0] - a1[0];
  const day = a2[1] - a1[1];
  const dbx = b2[0] - b1[0];
  const dby = b2[1] - b1[1];
  const denom = dax * dby - day * dbx;
  if (Math.abs(denom) < 1e-10) return null;
  const t = ((b1[0] - a1[0]) * dby - (b1[1] - a1[1]) * dbx) / denom;
  const u = ((b1[0] - a1[0]) * day - (b1[1] - a1[1]) * dax) / denom;
  if (t >= -EPS && t <= 1 + EPS && u >= -EPS && u <= 1 + EPS) {
    return {
      t: Math.max(0, Math.min(1, t)),
      u: Math.max(0, Math.min(1, u)),
      pt: [a1[0] + t * dax, a1[1] + t * day]
    };
  }
  return null;
}

function polyStrictlyInside(inner: Point[], outer: Point[]): boolean {
  for (const p of inner) {
    if (!pointInPoly(p, outer)) return false;
    for (let i = 0; i < outer.length; i++) {
      if (pointToSegDist(p, outer[i], outer[(i + 1) % outer.length]) < 0.05) return false;
    }
  }
  for (let i = 0; i < inner.length; i++) {
    const a1 = inner[i];
    const a2 = inner[(i + 1) % inner.length];
    const mid: Point = [(a1[0] + a2[0]) / 2, (a1[1] + a2[1]) / 2];
    if (!pointInPoly(mid, outer)) return false;
    for (let j = 0; j < outer.length; j++) {
      if (segIntersect(a1, a2, outer[j], outer[(j + 1) % outer.length])) return false;
    }
  }
  return true;
}

function polygonsOverlapOrTouch(a: Point[], b: Point[]): boolean {
  if (a.some((p) => pointInPoly(p, b)) || b.some((p) => pointInPoly(p, a))) return true;
  for (let i = 0; i < a.length; i++) {
    const a1 = a[i];
    const a2 = a[(i + 1) % a.length];
    for (let j = 0; j < b.length; j++) {
      if (segIntersect(a1, a2, b[j], b[(j + 1) % b.length])) return true;
    }
  }
  return false;
}

// Segment-splitting boundary-selection boolean for simple CCW polygons.
function splitPolygonEdges(poly: Point[], other: Point[]): { a: Point; b: Point; mid: Point }[] {
  const segs: { a: Point; b: Point; mid: Point }[] = [];
  for (let i = 0; i < poly.length; i++) {
    const a1 = poly[i];
    const a2 = poly[(i + 1) % poly.length];
    const ts: number[] = [0, 1];
    for (let j = 0; j < other.length; j++) {
      const b1 = other[j];
      const b2 = other[(j + 1) % other.length];
      const hit = segIntersect(a1, a2, b1, b2);
      if (hit && hit.t > EPS && hit.t < 1 - EPS) ts.push(hit.t);
      // Also split when vertex of `other` lies on edge `a1-a2`
      if (pointToSegDist(b1, a1, a2) < 1e-5) {
        const dx = a2[0] - a1[0];
        const dy = a2[1] - a1[1];
        const t = ((b1[0] - a1[0]) * dx + (b1[1] - a1[1]) * dy) / Math.max(EPS, dx * dx + dy * dy);
        if (t > EPS && t < 1 - EPS) ts.push(t);
      }
    }
    ts.sort((x, y) => x - y);
    const uniq: number[] = [];
    for (const t of ts) {
      if (!uniq.length || Math.abs(t - uniq[uniq.length - 1]) > 1e-5) uniq.push(t);
    }
    for (let k = 0; k < uniq.length - 1; k++) {
      const t0 = uniq[k];
      const t1 = uniq[k + 1];
      const p0: Point = [a1[0] + (a2[0] - a1[0]) * t0, a1[1] + (a2[1] - a1[1]) * t0];
      const p1: Point = [a1[0] + (a2[0] - a1[0]) * t1, a1[1] + (a2[1] - a1[1]) * t1];
      if (Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) > 1e-4) {
        segs.push({ a: p0, b: p1, mid: [(p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2] });
      }
    }
  }
  return segs;
}

function pointOnBoundary(p: Point, poly: Point[]): boolean {
  for (let i = 0; i < poly.length; i++) {
    if (pointToSegDist(p, poly[i], poly[(i + 1) % poly.length]) < 1e-4) return true;
  }
  return false;
}

function edgeMatchesDirection(seg: { a: Point; b: Point; mid: Point }, poly: Point[]): 'same' | 'opp' | 'none' {
  for (let i = 0; i < poly.length; i++) {
    const p1 = poly[i];
    const p2 = poly[(i + 1) % poly.length];
    if (pointToSegDist(seg.mid, p1, p2) < 1e-4) {
      const dot = (seg.b[0] - seg.a[0]) * (p2[0] - p1[0]) + (seg.b[1] - seg.a[1]) * (p2[1] - p1[1]);
      return dot >= 0 ? 'same' : 'opp';
    }
  }
  return 'none';
}

function stitchSegments(segs: { a: Point; b: Point }[]): Point[][] {
  const used = new Array(segs.length).fill(false);
  const loops: Point[][] = [];
  for (let i = 0; i < segs.length; i++) {
    if (used[i]) continue;
    used[i] = true;
    const loop: Point[] = [segs[i].a];
    let cur = segs[i].b;
    let guard = 0;
    while (guard++ < segs.length + 5) {
      if (Math.hypot(cur[0] - loop[0][0], cur[1] - loop[0][1]) < 1e-3 && loop.length >= 3) {
        loops.push(cleanPolygon(loop));
        break;
      }
      loop.push(cur);
      let nextIdx = -1;
      let bestDist = 5e-3;
      for (let j = 0; j < segs.length; j++) {
        if (used[j]) continue;
        const d = Math.hypot(segs[j].a[0] - cur[0], segs[j].a[1] - cur[1]);
        if (d < bestDist) {
          bestDist = d;
          nextIdx = j;
        }
      }
      if (nextIdx === -1) break;
      used[nextIdx] = true;
      cur = segs[nextIdx].b;
    }
  }
  return loops.filter((l) => l.length >= 3 && Math.abs(signedArea(l)) > 0.01);
}

export function polygonBoolean(subjRaw: Point[], clipRaw: Point[], op: 'union' | 'diff'): Point[] | null {
  const A = ensureCCW(cleanPolygon(subjRaw));
  const B = ensureCCW(cleanPolygon(clipRaw));
  if (A.length < 3 || B.length < 3) return null;

  const segsA = splitPolygonEdges(A, B);
  const segsB = splitPolygonEdges(B, A);
  const keep: { a: Point; b: Point }[] = [];

  if (op === 'union') {
    for (const s of segsA) {
      const dir = edgeMatchesDirection(s, B);
      if (dir === 'same') keep.push({ a: s.a, b: s.b });
      else if (dir === 'none' && !pointInPoly(s.mid, B)) keep.push({ a: s.a, b: s.b });
    }
    for (const s of segsB) {
      if (!pointOnBoundary(s.mid, A) && !pointInPoly(s.mid, A)) {
        keep.push({ a: s.a, b: s.b });
      }
    }
  } else {
    for (const s of segsA) {
      const dir = edgeMatchesDirection(s, B);
      if (dir === 'opp') keep.push({ a: s.a, b: s.b });
      else if (dir === 'none' && !pointInPoly(s.mid, B)) keep.push({ a: s.a, b: s.b });
    }
    for (const s of segsB) {
      if (!pointOnBoundary(s.mid, A) && pointInPoly(s.mid, A)) {
        keep.push({ a: s.b, b: s.a });
      }
    }
  }

  const loops = stitchSegments(keep);
  if (loops.length !== 1) return null;
  if (loops[0].length > 780) return null;
  return loops[0];
}

function profileToLoopEntities(profile: Profile, prefix: string): MixedEntity[] | null {
  if (profile.kind === 'circle') {
    return [{ kind: 'circle', id: `${prefix}_c`, center: [r3(profile.x), r3(profile.y)], radius: r3(profile.radius) }];
  }
  if (profile.kind === 'rectangle') {
    const hw = profile.width / 2;
    const hl = profile.length / 2;
    const pts: Point[] = [
      [r3(profile.x - hw), r3(profile.y - hl)],
      [r3(profile.x + hw), r3(profile.y - hl)],
      [r3(profile.x + hw), r3(profile.y + hl)],
      [r3(profile.x - hw), r3(profile.y + hl)]
    ];
    return pts.map((p, i) => ({
      kind: 'segment',
      id: `${prefix}_s${i}`,
      start: p,
      end: pts[(i + 1) % pts.length]
    }));
  }
  if (profile.kind === 'polygon' && profile.points.length <= 16) {
    const pts = cleanPolygon(profile.points);
    return pts.map((p, i) => ({
      kind: 'segment',
      id: `${prefix}_s${i}`,
      start: p,
      end: pts[(i + 1) % pts.length]
    }));
  }
  return null;
}

export function combineProfiles(
  base: Profile,
  added: Profile,
  mode: SketchCombineMode
): SketchOpResult {
  if (mode === 'replace') return { ok: true, profile: added };

  if (mode === 'cut' && base.kind === 'mixed') {
    const holes = base.holes ?? [];
    const holeLoop = profileToLoopEntities(added, `h${holes.length + 1}_${Date.now() % 10000}`);
    if (!holeLoop) return { ok: false, error: 'Forma del foro troppo complessa per il profilo misto (usa rettangolo o cerchio).' };
    const total = base.entities.length + holes.reduce((n, h) => n + h.length, 0) + holeLoop.length;
    if (holes.length >= 8 || total > 24) {
      return { ok: false, error: 'Limite di 24 entità raggiunto nello schizzo misto: usa il modificatore Foro/Tasca.' };
    }
    const next: MixedProfile = { ...base, holes: [...holes, holeLoop] };
    return { ok: true, profile: next, notice: 'Foro interno aggiunto allo schizzo.' };
  }

  const ptsA = profileToPoints(base);
  const ptsB = profileToPoints(added);
  if (!ptsA || !ptsB) {
    return { ok: false, error: 'Passa a un profilo semplice (rettangolo, cerchio o poligono) per unire o tagliare.' };
  }

  if (mode === 'union') {
    if (polyStrictlyInside(ptsB, ptsA)) {
      return { ok: true, profile: base, notice: 'La nuova figura è già interamente dentro quella esistente.' };
    }
    if (polyStrictlyInside(ptsA, ptsB)) {
      return { ok: true, profile: added, notice: 'La nuova figura ingloba completamente quella precedente.' };
    }
    if (!polygonsOverlapOrTouch(ptsA, ptsB)) {
      return { ok: false, error: 'Le due figure non si toccano: sovrapponile per unirle, oppure scegli "Sostituisci".' };
    }
    const merged = polygonBoolean(ptsA, ptsB, 'union');
    if (!merged) {
      return { ok: false, error: 'Impossibile unire queste due forme in un contorno unico (evita sovrapposizioni solo su un punto).' };
    }
    return { ok: true, profile: { kind: 'polygon', points: merged }, notice: 'Figure unite in un unico profilo.' };
  }

  // mode === 'cut'
  if (polyStrictlyInside(ptsB, ptsA)) {
    const outerLoop = profileToLoopEntities(base, 'o');
    const holeLoop = profileToLoopEntities(added, 'h1');
    if (!outerLoop || !holeLoop || outerLoop.length + holeLoop.length > 24) {
      return {
        ok: false,
        error: 'Per un foro interno su un profilo con molti vertici usa il modificatore Foro/Tasca dopo lo schizzo.'
      };
    }
    return {
      ok: true,
      profile: { kind: 'mixed', entities: outerLoop, holes: [holeLoop], constraints: [] },
      notice: 'Foro interno ricavato nello schizzo.'
    };
  }
  if (!polygonsOverlapOrTouch(ptsA, ptsB)) {
    return { ok: false, error: 'La figura di taglio non tocca il profilo esistente.' };
  }
  const cut = polygonBoolean(ptsA, ptsB, 'diff');
  if (!cut) {
    return { ok: false, error: 'Il taglio divide il profilo in più pezzi separati: riduci o sposta la forma di taglio.' };
  }
  return { ok: true, profile: { kind: 'polygon', points: cut }, notice: 'Profilo tagliato.' };
}

export function offsetProfile(profile: Profile, distance: number): SketchOpResult {
  if (!Number.isFinite(distance) || Math.abs(distance) < 1e-4) {
    return { ok: false, error: 'Inserisci un offset diverso da 0 mm.' };
  }
  if (profile.kind === 'rectangle') {
    const w = r3(profile.width + 2 * distance);
    const l = r3(profile.length + 2 * distance);
    if (w < MIN_DIM || l < MIN_DIM) return { ok: false, error: 'Offset negativo troppo grande: il rettangolo si annulla.' };
    return { ok: true, profile: { ...profile, width: w, length: l } };
  }
  if (profile.kind === 'circle') {
    const r = r3(profile.radius + distance);
    if (r < MIN_DIM) return { ok: false, error: 'Offset negativo troppo grande: il cerchio si annulla.' };
    return { ok: true, profile: { ...profile, radius: r } };
  }
  if (profile.kind === 'polygon') {
    const pts = ensureCCW(cleanPolygon(profile.points));
    if (pts.length < 3) return { ok: false, error: 'Poligono non valido.' };
    const n = pts.length;
    const normals: Point[] = [];
    for (let i = 0; i < n; i++) {
      const a = pts[i];
      const b = pts[(i + 1) % n];
      const dx = b[0] - a[0];
      const dy = b[1] - a[1];
      const len = Math.hypot(dx, dy);
      if (len < EPS) return { ok: false, error: 'Lato nullo nel poligono.' };
      // Outward normal for CCW polygon is (dy, -dx) / len
      normals.push([dy / len, -dx / len]);
    }
    const out: Point[] = [];
    for (let i = 0; i < n; i++) {
      const n1 = normals[(i - 1 + n) % n];
      const n2 = normals[i];
      const pPrev = pts[(i - 1 + n) % n];
      const pCur = pts[i];
      const pNext = pts[(i + 1) % n];
      const l1a: Point = [pPrev[0] + n1[0] * distance, pPrev[1] + n1[1] * distance];
      const l1b: Point = [pCur[0] + n1[0] * distance, pCur[1] + n1[1] * distance];
      const l2a: Point = [pCur[0] + n2[0] * distance, pCur[1] + n2[1] * distance];
      const l2b: Point = [pNext[0] + n2[0] * distance, pNext[1] + n2[1] * distance];
      const d1x = l1b[0] - l1a[0];
      const d1y = l1b[1] - l1a[1];
      const d2x = l2b[0] - l2a[0];
      const d2y = l2b[1] - l2a[1];
      const denom = d1x * d2y - d1y * d2x;
      if (Math.abs(denom) < 1e-6) {
        out.push([r3(l2a[0]), r3(l2a[1])]);
      } else {
        const t = ((l2a[0] - l1a[0]) * d2y - (l2a[1] - l1a[1]) * d2x) / denom;
        let ix = l1a[0] + t * d1x;
        let iy = l1a[1] + t * d1y;
        const maxMiter = Math.abs(distance) * 3.5;
        const distFromVert = Math.hypot(ix - pCur[0], iy - pCur[1]);
        if (distFromVert > maxMiter) {
          ix = pCur[0] + ((ix - pCur[0]) / distFromVert) * maxMiter;
          iy = pCur[1] + ((iy - pCur[1]) / distFromVert) * maxMiter;
        }
        out.push([r3(ix), r3(iy)]);
      }
    }
    const cleaned = cleanPolygon(out);
    if (cleaned.length < 3 || Math.abs(signedArea(cleaned)) < 0.05) {
      return { ok: false, error: 'Offset troppo grande: il profilo si annulla o si auto-interseca.' };
    }
    return { ok: true, profile: { kind: 'polygon', points: cleaned } };
  }
  return { ok: false, error: 'Offset diretto disponibile per rettangoli, cerchi e poligoni.' };
}

export function chamferProfileCorners(profile: Profile, dist: number): SketchOpResult {
  if (!Number.isFinite(dist) || dist < 0.1) return { ok: false, error: 'Inserisci uno smusso ≥ 0.1 mm.' };
  const pts = profile.kind === 'rectangle' || profile.kind === 'polygon' ? profileToPoints(profile) : null;
  if (!pts) return { ok: false, error: 'Smusso disponibile su rettangoli e poligoni.' };
  const out: Point[] = [];
  const n = pts.length;
  for (let i = 0; i < n; i++) {
    const prev = pts[(i - 1 + n) % n];
    const cur = pts[i];
    const next = pts[(i + 1) % n];
    const l1 = Math.hypot(cur[0] - prev[0], cur[1] - prev[1]);
    const l2 = Math.hypot(next[0] - cur[0], next[1] - cur[1]);
    const d = Math.min(dist, l1 * 0.45, l2 * 0.45);
    out.push([r3(cur[0] - ((cur[0] - prev[0]) / l1) * d), r3(cur[1] - ((cur[1] - prev[1]) / l1) * d)]);
    out.push([r3(cur[0] + ((next[0] - cur[0]) / l2) * d), r3(cur[1] + ((next[1] - cur[1]) / l2) * d)]);
  }
  return { ok: true, profile: { kind: 'polygon', points: cleanPolygon(out) } };
}

export function roundProfileCorners(profile: Profile, radius: number, segs = 5): SketchOpResult {
  if (!Number.isFinite(radius) || radius < 0.1) return { ok: false, error: 'Inserisci un raccordo ≥ 0.1 mm.' };
  const pts = profile.kind === 'rectangle' || profile.kind === 'polygon' ? profileToPoints(profile) : null;
  if (!pts) return { ok: false, error: 'Raccordo angoli disponibile su rettangoli e poligoni.' };
  const out: Point[] = [];
  const n = pts.length;
  for (let i = 0; i < n; i++) {
    const prev = pts[(i - 1 + n) % n];
    const cur = pts[i];
    const next = pts[(i + 1) % n];
    const v1x = prev[0] - cur[0];
    const v1y = prev[1] - cur[1];
    const v2x = next[0] - cur[0];
    const v2y = next[1] - cur[1];
    const l1 = Math.hypot(v1x, v1y);
    const l2 = Math.hypot(v2x, v2y);
    const u1x = v1x / l1;
    const u1y = v1y / l1;
    const u2x = v2x / l2;
    const u2y = v2y / l2;
    const dot = Math.max(-0.999, Math.min(0.999, u1x * u2x + u1y * u2y));
    const angle = Math.acos(dot);
    if (angle > Math.PI - 0.05) {
      out.push(cur);
      continue;
    }
    const maxT = Math.min(l1, l2) * 0.45;
    const t = Math.min(maxT, radius / Math.tan(angle / 2));
    const rad = t * Math.tan(angle / 2);
    const p1: Point = [cur[0] + u1x * t, cur[1] + u1y * t];
    const p2: Point = [cur[0] + u2x * t, cur[1] + u2y * t];
    const bisX = u1x + u2x;
    const bisY = u1y + u2y;
    const bisLen = Math.hypot(bisX, bisY);
    if (bisLen < EPS) {
      out.push(cur);
      continue;
    }
    const cDist = rad / Math.sin(angle / 2);
    const cx = cur[0] + (bisX / bisLen) * cDist;
    const cy = cur[1] + (bisY / bisLen) * cDist;
    const a1 = Math.atan2(p1[1] - cy, p1[0] - cx);
    let a2 = Math.atan2(p2[1] - cy, p2[0] - cx);
    let delta = a2 - a1;
    while (delta > Math.PI) delta -= 2 * Math.PI;
    while (delta < -Math.PI) delta += 2 * Math.PI;
    for (let k = 0; k <= segs; k++) {
      const a = a1 + (delta * k) / segs;
      out.push([r3(cx + rad * Math.cos(a)), r3(cy + rad * Math.sin(a))]);
    }
  }
  const cleaned = cleanPolygon(out);
  if (cleaned.length < 3 || cleaned.length > 780) return { ok: false, error: 'Impossibile raccordare con questo raggio.' };
  return { ok: true, profile: { kind: 'polygon', points: cleaned } };
}

export function mirrorProfile(profile: Profile, axis: 'x' | 'y'): Profile {
  if (profile.kind === 'rectangle' || profile.kind === 'circle') return profile;
  if (profile.kind === 'polygon') {
    const xs = profile.points.map((p) => p[0]);
    const ys = profile.points.map((p) => p[1]);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
    const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    const pts = profile.points.map(([x, y]): Point =>
      axis === 'x' ? [r3(2 * cx - x), y] : [x, r3(2 * cy - y)]
    );
    return { ...profile, points: ensureCCW(pts) };
  }
  return profile;
}

export function scaleProfile(profile: Profile, factor: number): SketchOpResult {
  if (!Number.isFinite(factor) || factor <= 0.05 || factor > 20) {
    return { ok: false, error: 'Fattore di scala fuori intervallo.' };
  }
  if (profile.kind === 'rectangle') {
    const w = r3(profile.width * factor);
    const l = r3(profile.length * factor);
    if (w < MIN_DIM || l < MIN_DIM) return { ok: false, error: 'Dimensione risultante troppo piccola.' };
    return { ok: true, profile: { ...profile, width: w, length: l } };
  }
  if (profile.kind === 'circle') {
    const r = r3(profile.radius * factor);
    if (r < MIN_DIM) return { ok: false, error: 'Raggio risultante troppo piccolo.' };
    return { ok: true, profile: { ...profile, radius: r } };
  }
  if (profile.kind === 'polygon') {
    const xs = profile.points.map((p) => p[0]);
    const ys = profile.points.map((p) => p[1]);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
    const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
    const pts = profile.points.map(([x, y]): Point => [r3(cx + (x - cx) * factor), r3(cy + (y - cy) * factor)]);
    return { ok: true, profile: { kind: 'polygon', points: cleanPolygon(pts) } };
  }
  return { ok: false, error: 'Scala rapida disponibile per rettangoli, cerchi e poligoni.' };
}
