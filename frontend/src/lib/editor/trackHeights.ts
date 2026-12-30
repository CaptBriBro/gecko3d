// Height editing of a track circuit: joint list, selection and the request for
// POST /api/tracks/heights. The backend (forma/cad/track/heights.py) does the real
// planning (rises, grade limits, crossings); this file only builds data for the UI.

export interface HeightPlanPiece {
  start: number[]; // [x, y, z, yaw]
  end: number[];
}

export interface HeightPlan {
  pieces: HeightPlanPiece[];
  closed: boolean;
}

export interface TrackJoint {
  /** joint index for the backend (0 = start of piece 1, n = end of the last piece) */
  index: number;
  z: number;
  levels: number;
  label: string;
}

export type HeightOp = { kind: 'delta'; delta: number } | { kind: 'level'; levels: number };

export interface HeightsRequest {
  family: string;
  items: unknown[];
  elevation: number;
  joints: number[] | null;
  delta: number;
  level: number | null;
  base: number;
}

/** Joints of a planned circuit; a closed circuit lists its start/end joint once. */
export function trackJoints(plan: HeightPlan | null, step: number): TrackJoint[] {
  if (!plan || !plan.pieces.length) return [];
  const zs = plan.pieces.map((p) => p.start[2]);
  if (!plan.closed) zs.push(plan.pieces[plan.pieces.length - 1].end[2]);
  return zs.map((z, i) => {
    const levels = step > 0 ? Math.round(z / step) : 0;
    const label = i === 0 ? (plan.closed ? 'Partenza / arrivo' : 'Partenza') : !plan.closed && i === zs.length - 1 ? 'Arrivo' : `Giunto ${i + 1}`;
    return { index: i, z, levels, label };
  });
}

/** Click on a joint: single selection, or toggle it in the selection with ``multi`` (Shift/Ctrl). */
export function toggleJoint(selection: number[], index: number, multi: boolean): number[] {
  if (!multi) return selection.length === 1 && selection[0] === index ? [] : [index];
  return selection.includes(index) ? selection.filter((j) => j !== index) : [...selection, index].sort((a, b) => a - b);
}

/** Can the selected joints (all when empty) go down by ``steps`` without passing the floor / plinth? */
export function canLower(joints: TrackJoint[], selection: number[], step: number, base = 0, steps = 1): boolean {
  const chosen = selection.length ? joints.filter((j) => selection.includes(j.index)) : joints;
  return chosen.length > 0 && chosen.every((j) => j.z - steps * step >= base - 1e-6);
}

/** Snap a height in mm to the nearest whole number of levels (never below the plinth). */
export function snapLevels(mm: number, step: number, base = 0): number {
  if (step <= 0) return 0;
  return Math.max(Math.ceil(base / step - 1e-9), Math.round(mm / step));
}

/** Body of POST /api/tracks/heights for a selection (empty = whole circuit). */
export function heightsRequest(
  family: string,
  items: unknown[],
  elevation: number,
  selection: number[],
  op: HeightOp,
  step: number,
  base = 0
): HeightsRequest {
  return {
    family,
    items,
    elevation,
    joints: selection.length ? [...selection] : null,
    delta: op.kind === 'delta' ? Math.trunc(op.delta) : 0,
    level: op.kind === 'level' ? Math.max(0, Math.round(op.levels)) * step : null,
    base
  };
}

/** Short Italian summary of a selection, for buttons and hints. */
export function selectionLabel(joints: TrackJoint[], selection: number[]): string {
  if (!selection.length) return 'tutto il circuito';
  if (selection.length === 1) return joints.find((j) => j.index === selection[0])?.label.toLowerCase() ?? `giunto ${selection[0] + 1}`;
  return `${selection.length} giunti`;
}

/** True when some part of the circuit is above the floor (supports needed). */
export function isRaised(plan: HeightPlan | null, base = 0): boolean {
  return !!plan && plan.pieces.some((p) => p.start[2] > base + 1e-6 || p.end[2] > base + 1e-6);
}
