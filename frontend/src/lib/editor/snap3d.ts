export interface Aabb3D {
  min: [number, number, number];
  max: [number, number, number];
}

export interface SnapOptions {
  enabled: boolean;
  contact: boolean;
  align: boolean;
  center: boolean;
  grid: boolean;
  gridStep: number;
  threshold: number;
}

export type SnapKind = 'contact' | 'align' | 'center' | 'floor' | 'grid';

export interface AxisSnapHit {
  axis: 0 | 1 | 2;
  kind: SnapKind;
  delta: number;
  /** World coordinate along `axis` where the snap locked. */
  value: number;
  /** Optional target bounding box that caused this snap (null for floor/origin/grid). */
  target: Aabb3D | null;
  label: string;
}

export interface SnapResult {
  offset: [number, number, number];
  hits: AxisSnapHit[];
  summary: string;
}

export const DEFAULT_SNAP_OPTIONS: SnapOptions = {
  enabled: false,
  contact: true,
  align: true,
  center: true,
  grid: false,
  gridStep: 1,
  threshold: 1.8
};

const AXIS_NAMES: readonly string[] = ['X', 'Y', 'Z'];

function priority(kind: SnapKind): number {
  if (kind === 'contact' || kind === 'floor') return 0;
  if (kind === 'center') return 1;
  if (kind === 'align') return 2;
  return 3;
}

/**
 * Compute per-axis snap deltas so `moving` locks onto target faces (contact),
 * target edges (align), target centers / world origin (center), floor Z=0, or grid.
 */
export function computeSnapOffset(
  moving: Aabb3D,
  targets: Aabb3D[],
  opts: SnapOptions,
  allowZ = true
): SnapResult {
  const offset: [number, number, number] = [0, 0, 0];
  const hits: AxisSnapHit[] = [];
  if (!opts.enabled) return { offset, hits, summary: '' };

  const threshold = Math.max(0.05, opts.threshold);

  for (let axis = 0 as 0 | 1 | 2; axis < 3; axis = (axis + 1) as 0 | 1 | 2) {
    if (axis === 2 && !allowZ) continue;
    const mMin = moving.min[axis];
    const mMax = moving.max[axis];
    const mMid = (mMin + mMax) * 0.5;
    let best: AxisSnapHit | null = null;
    let bestAbs = threshold + 1e-9;

    const consider = (kind: SnapKind, delta: number, value: number, target: Aabb3D | null, label: string) => {
      const ad = Math.abs(delta);
      if (ad > threshold) return;
      if (
        !best ||
        ad < bestAbs - 1e-4 ||
        (Math.abs(ad - bestAbs) <= 1e-4 && priority(kind) < priority(best.kind))
      ) {
        best = { axis, kind, delta, value, target, label };
        bestAbs = ad;
      }
    };

    // Floor Z = 0 contact
    if (axis === 2 && opts.contact) {
      consider('floor', -mMin, 0, null, 'Piano Z=0');
    }

    // World origin X=0 / Y=0 center snap
    if (axis < 2 && opts.center) {
      consider('center', -mMid, 0, null, `Origine ${AXIS_NAMES[axis]}=0`);
    }

    // Target object snaps
    for (const t of targets) {
      const tMin = t.min[axis];
      const tMax = t.max[axis];
      const tMid = (tMin + tMax) * 0.5;

      if (opts.contact) {
        consider('contact', tMax - mMin, tMax, t, `Contatto ${AXIS_NAMES[axis]}`);
        consider('contact', tMin - mMax, tMin, t, `Contatto ${AXIS_NAMES[axis]}`);
      }
      if (opts.align) {
        consider('align', tMin - mMin, tMin, t, `Allinea ${AXIS_NAMES[axis]}`);
        consider('align', tMax - mMax, tMax, t, `Allinea ${AXIS_NAMES[axis]}`);
      }
      if (opts.center) {
        consider('center', tMid - mMid, tMid, t, `Centro ${AXIS_NAMES[axis]}`);
      }
    }

    if (best) {
      offset[axis] = (best as AxisSnapHit).delta;
      hits.push(best as AxisSnapHit);
    } else if (opts.grid && opts.gridStep > 0) {
      const step = opts.gridStep;
      const snappedCenter = Math.round(mMid / step) * step;
      const delta = snappedCenter - mMid;
      if (Math.abs(delta) > 1e-5) {
        offset[axis] = delta;
      }
      hits.push({
        axis,
        kind: 'grid',
        delta,
        value: snappedCenter,
        target: null,
        label: `Griglia ${AXIS_NAMES[axis]}`
      });
    }
  }

  const meaningful = hits.filter((h) => h.kind !== 'grid');
  const summary = meaningful.length
    ? `Snap: ${meaningful.map((h) => h.label).join(' · ')}`
    : opts.grid
      ? `Snap: Griglia ${opts.gridStep} mm`
      : 'Snap 3D attivo';

  return { offset, hits, summary };
}

export function shiftAabb(box: Aabb3D, delta: [number, number, number]): Aabb3D {
  return {
    min: [box.min[0] + delta[0], box.min[1] + delta[1], box.min[2] + delta[2]],
    max: [box.max[0] + delta[0], box.max[1] + delta[1], box.max[2] + delta[2]]
  };
}
