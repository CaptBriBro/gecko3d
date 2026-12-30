import type { NestPathWall } from '$lib/models/mechanical';

export interface GateBox {
  side: 'left' | 'right' | 'top' | 'bottom';
  x0: number;
  x1: number;
  y0: number;
  y1: number;
}

export interface NestGeometryLike {
  width: number;
  length: number;
  wall: number;
  clearance: number;
  overlap_depth: number;
  collar: number;
  opening_width: number;
  gate_thickness: number;
  gate_overlap: number;
  gate_rail: number;
  left_enabled?: boolean;
  right_enabled?: boolean;
  top_enabled?: boolean;
  bottom_enabled?: boolean;
  left_offset: number;
  right_offset: number;
  top_offset?: number;
  bottom_offset?: number;
}

/** Exact inboard gate-guide keepout rectangles (with clearance margin) in XY mm. */
export function getGateGuideBoxes(s: NestGeometryLike, margin = 0.8): GateBox[] {
  const w = s.width;
  const l = s.length;
  const t = s.wall;
  const g = s.clearance;
  const thick = s.gate_thickness + 2 * g + 2 * s.gate_rail;
  const len = s.opening_width + 2 * s.gate_overlap + 2 * g + 2 * s.gate_rail;
  const ext = t + s.overlap_depth + s.collar + g;
  const boxes: GateBox[] = [];
  if (s.left_enabled ?? true) {
    const x0 = -w / 2 + ext;
    boxes.push({
      side: 'left',
      x0: x0 - margin,
      x1: x0 + thick + margin,
      y0: s.left_offset - len / 2 - margin,
      y1: s.left_offset + len / 2 + margin
    });
  }
  if (s.right_enabled ?? true) {
    const x1 = w / 2 - t;
    boxes.push({
      side: 'right',
      x0: x1 - thick - margin,
      x1: x1 + margin,
      y0: s.right_offset - len / 2 - margin,
      y1: s.right_offset + len / 2 + margin
    });
  }
  if (s.top_enabled) {
    const y1 = l / 2 - t;
    boxes.push({
      side: 'top',
      x0: (s.top_offset ?? 0) - len / 2 - margin,
      x1: (s.top_offset ?? 0) + len / 2 + margin,
      y0: y1 - thick - margin,
      y1: y1 + margin
    });
  }
  if (s.bottom_enabled) {
    const y0 = -l / 2 + ext;
    boxes.push({
      side: 'bottom',
      x0: (s.bottom_offset ?? 0) - len / 2 - margin,
      x1: (s.bottom_offset ?? 0) + len / 2 + margin,
      y0: y0 - margin,
      y1: y0 + thick + margin
    });
  }
  return boxes;
}

/** Trim a horizontal or vertical line segment so it never collides with any active gate guide. */
export function trimWallForGateGuides(
  wall: NestPathWall,
  guides: GateBox[]
): NestPathWall | null {
  if (wall.kind !== 'line' || !guides.length) return wall;
  let [x0, y0] = wall.start;
  let [x1, y1] = wall.end;
  const halfT = wall.thickness / 2;
  const horiz = Math.abs(y1 - y0) < 0.05;
  const vert = Math.abs(x1 - x0) < 0.05;
  if (!horiz && !vert) return wall;

  if (horiz) {
    if (x0 > x1) [x0, x1] = [x1, x0];
    const y = (y0 + y1) / 2;
    for (const gb of guides) {
      if (y + halfT <= gb.y0 || y - halfT >= gb.y1) continue;
      if (x0 < gb.x1 && x1 > gb.x0) {
        if (gb.side === 'left' || x0 >= gb.x0) x0 = Math.max(x0, gb.x1);
        else if (gb.side === 'right' || x1 <= gb.x1) x1 = Math.min(x1, gb.x0);
        else return null;
      }
    }
    if (x1 - x0 < 3.4) return null;
    const newLen = x1 - x0;
    const r1 = (n: number) => Number(n.toFixed(1));
    const entrances = wall.entrances
      .filter((e) => newLen >= e.width + 2.4)
      .map((e) => ({
        ...e,
        position: r1(Math.max(e.width / 2 + 1.2, Math.min(newLen - e.width / 2 - 1.2, e.position)))
      }));
    return { ...wall, start: [r1(x0), r1(y)], end: [r1(x1), r1(y)], entrances };
  }

  if (vert) {
    if (y0 > y1) [y0, y1] = [y1, y0];
    const x = (x0 + x1) / 2;
    for (const gb of guides) {
      if (x + halfT <= gb.x0 || x - halfT >= gb.x1) continue;
      if (y0 < gb.y1 && y1 > gb.y0) {
        if (gb.side === 'bottom' || y0 >= gb.y0) y0 = Math.max(y0, gb.y1);
        else if (gb.side === 'top' || y1 <= gb.y1) y1 = Math.min(y1, gb.y0);
        else return null;
      }
    }
    if (y1 - y0 < 3.4) return null;
    const newLen = y1 - y0;
    const r1 = (n: number) => Number(n.toFixed(1));
    const entrances = wall.entrances
      .filter((e) => newLen >= e.width + 2.4)
      .map((e) => ({
        ...e,
        position: r1(Math.max(e.width / 2 + 1.2, Math.min(newLen - e.width / 2 - 1.2, e.position)))
      }));
    return { ...wall, start: [r1(x), r1(y0)], end: [r1(x), r1(y1)], entrances };
  }

  return wall;
}

export interface MazeOptions {
  width: number;
  length: number;
  wall: number;
  height: number;
  floor: number;
  rimThickness: number;
  chamberWall: number;
  passageWidth: number;
  passageHeight: number;
  cols: number;
  rows: number;
  seed: number;
  trimLeft?: number;
  trimRight?: number;
  gateGuides?: GateBox[];
}

function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * Generates a real connected DFS spanning-tree labyrinth (twisting corridors + dead ends)
 * as clean NestPathWall segments. Consecutive collinear wall segments are merged so OCCT
 * stays fast and the user can easily drag/delete/add doors on any wall.
 */
export function generateTrueMaze(opts: MazeOptions): NestPathWall[] {
  const cols = Math.max(2, Math.min(7, Math.round(opts.cols)));
  const rows = Math.max(2, Math.min(5, Math.round(opts.rows)));
  const hw = opts.width / 2 - opts.wall - 0.5;
  const hh = opts.length / 2 - opts.wall - 0.5;
  const t = Math.max(1, Math.min(5, opts.chamberWall));
  const trimL = opts.trimLeft ?? 0;
  const trimR = opts.trimRight ?? 0;

  const xs = Array.from({ length: cols + 1 }, (_, i) => -hw + (2 * hw * i) / cols);
  const ys = Array.from({ length: rows + 1 }, (_, j) => -hh + (2 * hh * j) / rows);

  // Track carved passages between adjacent cells:
  // vOpen[i][j] = passage between (i, j) and (i+1, j) (removes vertical wall at xs[i+1])
  // hOpen[i][j] = passage between (i, j) and (i, j+1) (removes horizontal wall at ys[j+1])
  const vOpen = Array.from({ length: cols - 1 }, () => Array<boolean>(rows).fill(false));
  const hOpen = Array.from({ length: cols }, () => Array<boolean>(rows - 1).fill(false));
  const visited = Array.from({ length: cols }, () => Array<boolean>(rows).fill(false));

  const rand = mulberry32(opts.seed);
  const stack: [number, number][] = [[0, Math.floor(rows / 2)]];
  visited[0][Math.floor(rows / 2)] = true;

  while (stack.length) {
    const [cx, cy] = stack[stack.length - 1];
    const neighbors: [number, number, 'v' | 'h', number, number][] = [];
    if (cx > 0 && !visited[cx - 1][cy]) neighbors.push([cx - 1, cy, 'v', cx - 1, cy]);
    if (cx < cols - 1 && !visited[cx + 1][cy]) neighbors.push([cx + 1, cy, 'v', cx, cy]);
    if (cy > 0 && !visited[cx][cy - 1]) neighbors.push([cx, cy - 1, 'h', cx, cy - 1]);
    if (cy < rows - 1 && !visited[cx][cy + 1]) neighbors.push([cx, cy + 1, 'h', cx, cy]);
    if (!neighbors.length) {
      stack.pop();
      continue;
    }
    const [nx, ny, kind, wi, wj] = neighbors[Math.floor(rand() * neighbors.length)];
    if (kind === 'v') vOpen[wi][wj] = true;
    else hOpen[wi][wj] = true;
    visited[nx][ny] = true;
    stack.push([nx, ny]);
  }

  const r1 = (n: number) => Number(n.toFixed(1));
  const out: NestPathWall[] = [];

  // Merge consecutive closed vertical wall segments along each internal X column.
  for (let i = 0; i < cols - 1; i++) {
    const x = r1(xs[i + 1]);
    let j = 0;
    while (j < rows) {
      if (vOpen[i][j]) {
        j++;
        continue;
      }
      const startJ = j;
      while (j < rows && !vOpen[i][j]) j++;
      const endJ = j - 1;
      const y0 = startJ === 0 ? ys[0] : ys[startJ] + t / 2 + 0.35;
      const y1 = endJ === rows - 1 ? ys[rows] : ys[endJ + 1] - t / 2 - 0.35;
      if (y1 - y0 >= 3.2) {
        out.push({ kind: 'line', start: [x, r1(y0)], end: [x, r1(y1)], thickness: t, entrances: [] });
      }
    }
  }

  // Merge consecutive closed horizontal wall segments along each internal Y row.
  for (let j = 0; j < rows - 1; j++) {
    const y = r1(ys[j + 1]);
    const nearCenterY = Math.abs(y) < t + 1;
    let i = 0;
    while (i < cols) {
      if (hOpen[i][j]) {
        i++;
        continue;
      }
      const startI = i;
      while (i < cols && !hOpen[i][j]) i++;
      const endI = i - 1;
      const extraL = startI === 0 && nearCenterY ? trimL : 0;
      const extraR = endI === cols - 1 && nearCenterY ? trimR : 0;
      const x0 = startI === 0 ? xs[0] + extraL : xs[startI] + t / 2 + 0.35;
      const x1 = endI === cols - 1 ? xs[cols] - extraR : xs[endI + 1] - t / 2 - 0.35;
      if (x1 - x0 >= 3.2) {
        out.push({ kind: 'line', start: [r1(x0), y], end: [r1(x1), y], thickness: t, entrances: [] });
      }
    }
  }

  const guides = opts.gateGuides ?? [];
  const trimmed = guides.length
    ? out.map((w) => trimWallForGateGuides(w, guides)).filter((w): w is NestPathWall => w !== null)
    : out;
  return trimmed.slice(0, 24);
}
