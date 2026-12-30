import type { MechanicalCommand } from '$lib/models/mechanical';

type ModularCmd = Extract<MechanicalCommand, { kind: 'modular_nest' }>;
export type NestPortSide = 'left' | 'right' | 'top' | 'bottom';

export type NestSelection =
  | { kind: 'box' }
  | { kind: 'wall'; index: number }
  | { kind: 'entry'; wallIdx: number; entryIdx: number }
  | { kind: 'port'; side: NestPortSide }
  | { kind: 'screw'; index: number }
  | { kind: 'lid' }
  | { kind: 'magnets' };

export interface PortBounds {
  side: NestPortSide;
  label: string;
  rotated: boolean;
  isMale: boolean;
  halfWidth: number;
  halfHeight: number;
  minOffset: number;
  maxOffset: number;
  zMin: number;
  zMax: number;
  minBottom: number;
  maxBottom: number;
  currentOffset: number;
  currentBottom: number;
  offsetValid: boolean;
  bottomValid: boolean;
}

const PORT_LABELS: Record<NestPortSide, string> = {
  left: 'Sinistra (−X)',
  right: 'Destra (+X)',
  top: 'Alto (+Y)',
  bottom: 'Basso (−Y)'
};

export function getPortBounds(s: ModularCmd, side: NestPortSide): PortBounds {
  const isMale = side === 'right' || side === 'top';
  const rotated = side === 'top' || side === 'bottom';
  const w = s.width;
  const l = s.length;
  const h = s.height;
  const t = s.wall;
  const f = s.floor;
  const g = s.clearance;
  const p = s.opening_width;
  const q = s.opening_height;
  const c = s.collar;
  const ov = s.gate_overlap;
  const rail = s.gate_rail;
  const gt = s.gate_thickness;
  const sw = gt + 2 * g;
  const gw = p + 2 * ov;
  const sl = gw + 2 * g;
  const outerW = p + 2 * c;
  const outerH = q + 2 * c;
  const sockW = outerW + 2 * g;
  const sockH = outerH + 2 * g;
  const rw = sockW + 2 * c;
  const rh = sockH + 2 * c;
  const portHalf = Math.max(isMale ? outerW : rw, sl + 2 * rail) / 2 + 0.5;
  const hPort = isMale ? outerH : rh;
  const cross = rotated ? w : l;
  const ro = Math.min(s.corner_radius ?? 0, Math.min(w, l) / 2);

  let maxOff = cross / 2 - t - (rotated ? 0 : s.rim_width) - portHalf;
  if (ro > 0) {
    maxOff = Math.min(maxOff, cross / 2 - ro - portHalf);
  }
  const safeMax = Number(maxOff.toFixed(2));
  const minBottom = Math.max(f + 0.5 + ov, f + hPort / 2 - q / 2);
  const maxBottom = h - s.rim_thickness - hPort / 2 - q / 2;

  const currentOffset =
    side === 'left'
      ? s.left_offset
      : side === 'right'
        ? s.right_offset
        : side === 'top'
          ? (s.top_offset ?? 0)
          : (s.bottom_offset ?? 0);
  const currentBottom =
    side === 'left'
      ? s.left_bottom
      : side === 'right'
        ? s.right_bottom
        : side === 'top'
          ? (s.top_bottom ?? 8)
          : (s.bottom_bottom ?? 8);

  const zc = currentBottom + q / 2;
  const z0 = currentBottom - ov;
  const offsetValid = safeMax >= 0 && Math.abs(currentOffset) <= safeMax + 1e-6;
  const bottomValid =
    minBottom <= maxBottom + 1e-6 &&
    z0 >= f + 0.5 - 1e-6 &&
    zc - hPort / 2 >= f - 1e-6 &&
    zc + hPort / 2 <= h - s.rim_thickness + 1e-6;

  void sw;
  return {
    side,
    label: PORT_LABELS[side],
    rotated,
    isMale,
    halfWidth: portHalf,
    halfHeight: hPort / 2,
    minOffset: safeMax >= 0 ? -safeMax : 0,
    maxOffset: safeMax >= 0 ? safeMax : 0,
    zMin: zc - hPort / 2,
    zMax: zc + hPort / 2,
    minBottom: Number(minBottom.toFixed(2)),
    maxBottom: Number(maxBottom.toFixed(2)),
    currentOffset,
    currentBottom,
    offsetValid,
    bottomValid
  };
}

export function isPortEnabled(s: ModularCmd, side: NestPortSide): boolean {
  if (side === 'left') return s.left_enabled ?? true;
  if (side === 'right') return s.right_enabled ?? true;
  if (side === 'top') return s.top_enabled ?? false;
  return s.bottom_enabled ?? false;
}

export function clampAllPortsToBounds(s: ModularCmd): Partial<ModularCmd> {
  const patch: Partial<ModularCmd> = {};
  const clamp = (v: number, lo: number, hi: number) =>
    lo > hi ? 0 : Number(Math.max(lo, Math.min(hi, v)).toFixed(1));
  for (const side of ['left', 'right', 'top', 'bottom'] as const) {
    if (!isPortEnabled(s, side)) continue;
    const b = getPortBounds(s, side);
    const nextOff = clamp(b.currentOffset, b.minOffset, b.maxOffset);
    const nextBot = clamp(b.currentBottom, b.minBottom, b.maxBottom);
    if (side === 'left') {
      if (nextOff !== s.left_offset) patch.left_offset = nextOff;
      if (nextBot !== s.left_bottom) patch.left_bottom = nextBot;
    } else if (side === 'right') {
      if (nextOff !== s.right_offset) patch.right_offset = nextOff;
      if (nextBot !== s.right_bottom) patch.right_bottom = nextBot;
    } else if (side === 'top') {
      if (nextOff !== (s.top_offset ?? 0)) patch.top_offset = nextOff;
      if (nextBot !== (s.top_bottom ?? 8)) patch.top_bottom = nextBot;
    } else {
      if (nextOff !== (s.bottom_offset ?? 0)) patch.bottom_offset = nextOff;
      if (nextBot !== (s.bottom_bottom ?? 8)) patch.bottom_bottom = nextBot;
    }
  }
  return patch;
}

export function getInvalidPorts(s: ModularCmd): PortBounds[] {
  return (['left', 'right', 'top', 'bottom'] as const)
    .filter((side) => isPortEnabled(s, side))
    .map((side) => getPortBounds(s, side))
    .filter((b) => !b.offsetValid || !b.bottomValid);
}
