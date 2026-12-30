// "Appoggia": lay any scene part or 3D model on a surface of a generated kit.
// Surfaces are declared by the backend on the parts themselves (snap_faces), so they
// follow the kit when it is moved. Pure functions on bounding boxes.
import type { CadObject, Mesh, Project, Vec3 } from '../models/project';
import type { Aabb3D } from './snap3d';
import { getGroupKey, getGroupLabel } from './groupHelpers';
import { movePlacement, placements, glbViewportId, placementIdFromViewport } from './organicPlacements';

export type SnapFaceId = '+X' | '-X' | '+Y' | '-Y' | '+Z' | '-Z';
export type SnapPlace = 'start' | 'center' | 'end' | 'keep';

export interface SnapSurface {
  id: string;
  label: string;
  objectId: string;
  axis: 0 | 1 | 2;
  sign: 1 | -1;
  /** usable rectangle: ranges on the two other axes, in axis order */
  axes: [0 | 1 | 2, 0 | 1 | 2];
  ranges: [[number, number], [number, number]];
  plane: number;
}
export interface SnapTarget {
  id: string;
  label: string;
  /** scene ids whose boxes make up the target */
  ids: string[];
}

export function meshBoxes(meshes: Mesh[]): Map<string, Aabb3D> {
  const out = new Map<string, Aabb3D>();
  for (const m of meshes) {
    if (!m.vertices?.length) continue;
    const id = m.id.split('::')[0];
    const b = out.get(id) ?? { min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity] };
    for (const v of m.vertices) {
      for (let i = 0; i < 3; i++) {
        if (v[i] < b.min[i]) b.min[i] = v[i];
        if (v[i] > b.max[i]) b.max[i] = v[i];
      }
    }
    out.set(id, b);
  }
  return out;
}

export function unionBox(boxes: (Aabb3D | undefined)[]): Aabb3D | null {
  const ok = boxes.filter((b): b is Aabb3D => !!b);
  if (!ok.length) return null;
  const pick = (f: (...n: number[]) => number, k: 'min' | 'max') => [0, 1, 2].map((i) => f(...ok.map((b) => b[k][i]))) as Vec3;
  return { min: pick(Math.min, 'min'), max: pick(Math.max, 'max') };
}

/** Surfaces offered by visible, unrotated kit parts. */
export function sceneSurfaces(objects: CadObject[], boxes: Map<string, Aabb3D>): SnapSurface[] {
  const out: SnapSurface[] = [];
  const kits = [...new Set(objects.filter((o) => o.snap_faces?.length).map((o) => getGroupKey(o) ?? o.id))];
  for (const o of objects) {
    const which = kits.length > 1 ? `${kits.indexOf(getGroupKey(o) ?? o.id) + 1}. ` : '';
    const box = boxes.get(o.id);
    if (!o.visible || !box || o.rotation.some((r) => Math.abs(r) > 1e-6)) continue;
    for (const [n, f] of (o.snap_faces ?? []).entries()) {
      const axis = 'XYZ'.indexOf(f.face[1]) as 0 | 1 | 2;
      const sign = f.face[0] === '+' ? 1 : -1;
      const axes = [0, 1, 2].filter((a) => a !== axis) as [0 | 1 | 2, 0 | 1 | 2];
      const ranges = axes.map((a) => [box.min[a] + f.inset, box.max[a] - f.inset]) as SnapSurface['ranges'];
      if (f.area) {
        // a rectangle of the surface, in the frame of the part (flat places on a hill, a square)
        const [x0, x1, y0, y1] = f.area;
        const [px, py, pz] = o.position;
        out.push({ id: `${o.id}|${f.face}|${n}`, label: which + f.label, objectId: o.id, axis, sign, axes, ranges: [[px + x0, px + x1], [py + y0, py + y1]], plane: pz + (f.level ?? 0) });
        continue;
      }
      out.push({ id: `${o.id}|${f.face}`, label: which + f.label, objectId: o.id, axis, sign, axes, ranges, plane: (sign > 0 ? box.max[axis] : box.min[axis]) - sign * (f.depth ?? 0) });
    }
  }
  return out;
}

/** Surface proposed first: a floor or a shelf (the only surface of its part), else anything facing up. */
export function mainSurface(surfaces: SnapSurface[]): SnapSurface | undefined {
  const up = surfaces.filter((s) => s.axis === 2 && s.sign > 0);
  return up.find((s) => surfaces.filter((x) => x.objectId === s.objectId).length === 1) ?? up[0] ?? surfaces[0];
}

/** Everything that can be laid down: loose parts, whole groups and imported 3D models; kits with surfaces excluded. */
export function snapTargets(project: Project): SnapTarget[] {
  // scenery can hold other pieces and also be laid on something else
  const hosts = new Set(project.cad_objects.filter((o) => o.snap_faces?.length && !o.ground).map((o) => getGroupKey(o) ?? o.id));
  const groups = new Map<string, CadObject[]>();
  for (const o of project.cad_objects) {
    if (!o.visible || o.type === 'line') continue;
    const key = getGroupKey(o) ?? o.id;
    if (!hosts.has(key)) groups.set(key, [...(groups.get(key) ?? []), o]);
  }
  const cad = [...groups].map(([id, parts]) => ({ id, label: parts.length > 1 ? `${getGroupLabel(parts)} (${parts.length} pezzi)` : parts[0].name, ids: parts.map((p) => p.id) }));
  const glb = placements(project).filter((p) => p.visible).map((p) => ({ id: glbViewportId(p.id), label: `${p.name} (modello 3D)`, ids: [glbViewportId(p.id)] }));
  return [...cad, ...glb];
}

/** Ids of the kit parts: a piece dragged onto a kit follows its surfaces, not the edges of every part. */
export function kitIds(objects: CadObject[]): Set<string> {
  const hosts = new Set(objects.filter((o) => o.snap_faces?.length).map((o) => getGroupKey(o) ?? o.id));
  return new Set(objects.filter((o) => hosts.has(getGroupKey(o) ?? o.id)).map((o) => o.id));
}

/** While dragging: on each axis, the nearest surface the box is in front of, within `reach`. */
export function dragToSurfaces(box: Aabb3D, surfaces: SnapSurface[], reach: number): { delta: Vec3; hits: (SnapSurface | null)[] } {
  const delta: Vec3 = [0, 0, 0];
  const hits: (SnapSurface | null)[] = [null, null, null];
  for (const s of surfaces) {
    if (!s.axes.every((a, i) => box.min[a] < s.ranges[i][1] && box.max[a] > s.ranges[i][0])) continue;
    const d = s.plane - (s.sign > 0 ? box.min[s.axis] : box.max[s.axis]);
    if (Math.abs(d) > reach || (hits[s.axis] && Math.abs(d) >= Math.abs(delta[s.axis]))) continue;
    delta[s.axis] = d;
    hits[s.axis] = s;
  }
  return { delta, hits };
}

/** Parts of a new group moved beside what is in the scene when they would end up inside it. */
export function besideScene(parts: CadObject[], own: Aabb3D | null, scene: Aabb3D | null, gap = 50): CadObject[] {
  if (!own || !scene || [0, 1, 2].some((i) => own.min[i] >= scene.max[i] || own.max[i] <= scene.min[i])) return parts;
  const dx = scene.max[0] + gap - own.min[0];
  const move = (p: Vec3): Vec3 => [p[0] + dx, p[1], p[2]];
  return parts.map((p) => ({ ...p, position: move(p.position), ...(p.assembly_pose ? { assembly_pose: { ...p.assembly_pose, position: move(p.assembly_pose.position) } } : {}) }));
}

export interface SnapFit {
  delta: Vec3;
  /** mm by which the part is larger than the surface on each of its two axes (0 = it fits) */
  excess: [number, number];
}

/** Translation that brings `box` in contact with the surface at one of its nine points, plus an offset. */
export function snapToSurface(box: Aabb3D, s: SnapSurface, place: [SnapPlace, SnapPlace], offset: [number, number] = [0, 0], gap = 0): SnapFit {
  const delta: Vec3 = [0, 0, 0];
  delta[s.axis] = s.plane + s.sign * gap - (s.sign > 0 ? box.min[s.axis] : box.max[s.axis]);
  const excess: [number, number] = [0, 0];
  s.axes.forEach((a, i) => {
    const [lo, hi] = s.ranges[i];
    const size = box.max[a] - box.min[a];
    excess[i] = Math.max(0, size - (hi - lo));
    if (place[i] === 'keep') {      // stay where it is, but inside the surface when it fits
      const at = box.min[a] + offset[i];
      const inside = excess[i] ? (lo + hi - size) / 2 : Math.min(hi - size, Math.max(lo, at));
      delta[a] = inside - box.min[a];
      return;
    }
    const to = place[i] === 'start' ? lo : place[i] === 'end' ? hi - size : (lo + hi - size) / 2;
    delta[a] = to + offset[i] - box.min[a];
  });
  return { delta, excess };
}

/** Vertical move that lets a piece rest on uneven ground, straight below or above where it is; null = no ground there. */
export function dropOnGround(piece: Vec3[], ground: Mesh[]): number | null {
  if (!piece.length) return null;
  const lo = Math.min(...piece.map((p) => p[2]));
  // the points near the bottom are the ones that can touch, a grid keeps them few
  const seen = new Map<string, Vec3>();
  const size = Math.max(...[0, 1].map((i) => Math.max(...piece.map((p) => p[i])) - Math.min(...piece.map((p) => p[i]))), 1) / 24;
  for (const p of piece) {
    const key = `${Math.round(p[0] / size)}|${Math.round(p[1] / size)}`;
    const old = seen.get(key);
    if (!old || p[2] < old[2]) seen.set(key, p);
  }
  const points = [...seen.values()];
  const box = [0, 1].map((i) => [Math.min(...points.map((p) => p[i])), Math.max(...points.map((p) => p[i]))]);
  const top = new Array<number>(points.length).fill(-Infinity);
  for (const m of ground) {
    const V = m.vertices ?? [];
    for (const [a, b, c] of m.triangles ?? []) {
      const A = V[a], B = V[b], C = V[c];
      if ([0, 1].some((i) => Math.min(A[i], B[i], C[i]) > box[i][1] || Math.max(A[i], B[i], C[i]) < box[i][0])) continue;
      const det = (B[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (B[1] - A[1]);
      if (Math.abs(det) < 1e-9) continue;
      points.forEach((p, i) => {
        const u = ((p[0] - A[0]) * (C[1] - A[1]) - (C[0] - A[0]) * (p[1] - A[1])) / det;
        const v = ((B[0] - A[0]) * (p[1] - A[1]) - (p[0] - A[0]) * (B[1] - A[1])) / det;
        if (u < -1e-6 || v < -1e-6 || u + v > 1 + 1e-6) return;
        top[i] = Math.max(top[i], A[2] + u * (B[2] - A[2]) + v * (C[2] - A[2]));
      });
    }
  }
  const gaps = points.flatMap((p, i) => (top[i] > -Infinity ? [p[2] - top[i]] : []));
  return gaps.length && Number.isFinite(lo) ? -Math.min(...gaps) : null;
}

/** Move a target (whole group, single part or 3D model) by `delta`. */
export function moveTarget(project: Project, target: SnapTarget, delta: Vec3): Project {
  const add = (p: Vec3): Vec3 => [p[0] + delta[0], p[1] + delta[1], p[2] + delta[2]];
  const glb = placementIdFromViewport(target.id);
  if (glb) {
    const cur = placements(project).find((p) => p.id === glb);
    return cur ? movePlacement(project, glb, add(cur.location)) : project;
  }
  const ids = new Set(target.ids);
  return {
    ...project,
    cad_objects: project.cad_objects.map((o) =>
      ids.has(o.id) ? { ...o, position: add(o.position), ...(o.assembly_pose ? { assembly_pose: { ...o.assembly_pose, position: add(o.assembly_pose.position) } } : {}) } : o
    )
  };
}
