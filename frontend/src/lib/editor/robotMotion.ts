// Moves the robots of the scene by their program. Pure geometry: no 3D library, no state of the page.
//
// Every part of a robot carries the joints between it and the body (`robot_rig`, written by backend/forma/cad/robot),
// in its own frame. A motor of the circuit says which joint it turns (`drives`). Robots with legs also stand on the
// ground: at every moment they rest on the feet that hold their weight, and those feet do not slip.
import type { DeviceStates, JointLink } from '../models/firmware';
import type { CadObject, Project, Vec3 } from '../models/project';

/** Rigid motion: rotation by rows, then translation. */
export interface Rigid { r: number[]; t: Vec3 }
export const STILL: Rigid = { r: [1, 0, 0, 0, 1, 0, 0, 0, 1], t: [0, 0, 0] };

export const way = (m: Rigid, v: Vec3): Vec3 => [0, 3, 6].map((i) => m.r[i] * v[0] + m.r[i + 1] * v[1] + m.r[i + 2] * v[2]) as Vec3;
export const at = (m: Rigid, p: Vec3): Vec3 => way(m, p).map((v, i) => v + m.t[i]) as Vec3;
export function mul(a: Rigid, b: Rigid): Rigid {
  const r: number[] = [];
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) r.push(a.r[3 * i] * b.r[j] + a.r[3 * i + 1] * b.r[3 + j] + a.r[3 * i + 2] * b.r[6 + j]);
  return { r, t: at(a, b.t) };
}
export function inverse(m: Rigid): Rigid {
  const r = [0, 3, 6, 1, 4, 7, 2, 5, 8].map((k) => m.r[k]);
  return { r, t: way({ r, t: [0, 0, 0] }, m.t).map((v) => -v) as Vec3 };
}
export function about(pivot: Vec3, axis: Vec3, deg: number): Rigid {
  const a = (deg * Math.PI) / 180, c = Math.cos(a), s = Math.sin(a), k = 1 - c, [x, y, z] = axis;
  const r = [c + x * x * k, x * y * k - z * s, x * z * k + y * s, y * x * k + z * s, c + y * y * k, y * z * k - x * s, z * x * k - y * s, z * y * k + x * s, c + z * z * k];
  const p = way({ r, t: [0, 0, 0] }, pivot);
  return { r, t: [pivot[0] - p[0], pivot[1] - p[1], pivot[2] - p[2]] };
}
/** Pose of a scene object: Rz·Ry·Rx, radians. */
export function poseOf(o: Pick<CadObject, 'position' | 'rotation'>): Rigid {
  const [x, y, z] = o.rotation.map((v) => (v * 180) / Math.PI);
  const m = mul(about([0, 0, 0], [0, 0, 1], z), mul(about([0, 0, 0], [0, 1, 0], y), about([0, 0, 0], [1, 0, 0], x)));
  return { r: m.r, t: [...o.position] as Vec3 };
}
const minus = (a: Vec3, b: Vec3): Vec3 => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a: Vec3, b: Vec3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: Vec3, b: Vec3): Vec3 => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

// ---------------------------------------------------------------- standing on the ground
export interface Rest { normal: Vec3; height: number; on: number[]; steady: boolean }
/** The three points that hold a weight at `mass`: the lowest face of their hull under it. */
export function rest(points: Vec3[], mass: Vec3): Rest | null {
  let best: { rest: Rest; margin: number } | null = null;
  for (let i = 0; i < points.length; i++) for (let j = i + 1; j < points.length; j++) for (let k = j + 1; k < points.length; k++) {
    const a = points[i];
    let n = cross(minus(points[j], a), minus(points[k], a));
    const size = Math.hypot(...n);
    if (size < 1) continue;                                       // in a row
    n = n.map((v) => v / size) as Vec3;
    if (n[2] < 0) n = n.map((v) => -v) as Vec3;
    if (n[2] < 0.2) continue;
    const h = dot(n, a);
    if (points.some((p) => dot(n, p) < h - 0.05)) continue;       // something would be under the ground
    // how far inside the triangle the weight falls: the smallest distance from its sides
    const tri = [a, points[j], points[k]];
    if (dot(cross(minus(tri[1], a), minus(tri[2], a)), n) < 0) tri.reverse();
    let margin = Infinity;
    for (let e = 0; e < 3; e++) {
      const p = tri[e], side = minus(tri[(e + 1) % 3], p), inward = cross(n, side);
      margin = Math.min(margin, dot(minus(mass, p), inward) / Math.hypot(...inward));
    }
    if (!best || margin > best.margin) best = { margin, rest: { normal: n, height: h, on: points.flatMap((p, q) => (dot(n, p) < h + 0.6 ? [q] : [])), steady: margin > -0.5 } };
  }
  return best?.rest ?? null;
}
/** Smallest turn that makes `n` point up. */
function upright(n: Vec3): Rigid {
  const s = Math.hypot(n[0], n[1]);
  return s < 1e-9 ? STILL : about([0, 0, 0], [n[1] / s, -n[0] / s, 0], (Math.atan2(s, n[2]) * 180) / Math.PI);
}
/** Turn about Z and shift that bring `from` closest to `to` (seen from above). */
export function flatFit(from: Vec3[], to: Vec3[]): { turn: number; shift: [number, number] } {
  const n = from.length, mean = (p: Vec3[], k: number) => p.reduce((s, v) => s + v[k], 0) / n;
  const [fx, fy, tx, ty] = [mean(from, 0), mean(from, 1), mean(to, 0), mean(to, 1)];
  let c = 0, s = 0;
  for (let i = 0; i < n; i++) {
    const [ax, ay, bx, by] = [from[i][0] - fx, from[i][1] - fy, to[i][0] - tx, to[i][1] - ty];
    c += ax * bx + ay * by;
    s += ax * by - ay * bx;
  }
  const a = n > 1 ? Math.atan2(s, c) : 0;
  return { turn: (a * 180) / Math.PI, shift: [tx - (fx * Math.cos(a) - fy * Math.sin(a)), ty - (fx * Math.sin(a) + fy * Math.cos(a))] };
}

// ---------------------------------------------------------------- robot
export interface Motor extends JointLink { device: string }
interface Part { id: string; pose: Rigid; back: Rigid; joints: { id: string; pivot: Vec3; axis: Vec3 }[]; mass: [number, Vec3]; touch: { p: Vec3; r: number }[] }

export class Robot {
  /** motion of the body from where it was drawn */
  body: Rigid = STILL;
  steady = true;
  readonly angles = new Map<string, number>();
  private readonly drawn = new Map<string, { angle: number; centre: number }>();
  private readonly parts: Part[] = [];
  private readonly moves = new Map<string, Rigid>();
  private readonly spun = new Map<string, number>();
  private readonly ground: number;
  readonly walks: boolean;
  private held = new Map<number, Vec3>();       // touching point -> where it stands
  private tipping = 0;

  constructor(objects: CadObject[], readonly motors: Motor[]) {
    for (const o of objects) {
      const rig = o.robot_rig;
      if (!rig) continue;
      const scale = o.scale ?? [1, 1, 1];
      const big = (v: number[]): Vec3 => [v[0] * scale[0], v[1] * scale[1], v[2] * scale[2]];
      for (const j of rig.joints) this.drawn.set(j.id, { angle: j.angle, centre: j.centre });
      const pose = poseOf(o);
      this.parts.push({
        id: o.id, pose, back: inverse(pose), joints: rig.joints.map((j) => ({ id: j.id, pivot: big(j.pivot), axis: j.axis })),
        mass: [rig.mass[0], big(rig.mass.slice(1))], touch: (rig.touch ?? []).map((t) => ({ p: big(t), r: t[3] * scale[2] }))
      });
    }
    for (const [id, d] of this.drawn) this.angles.set(id, d.angle);
    const start = this.touching();
    this.ground = Math.min(...start.map((p) => p[2]));
    this.walks = this.parts.filter((p) => p.joints.length && p.touch.length).length >= 3;
  }
  ids() { return this.parts.map((p) => p.id); }
  /** Motion of a part from where it is drawn, in the scene. */
  move(id: string): Rigid { return mul(this.body, this.moves.get(id) ?? STILL); }

  private touching(): Vec3[] {
    return this.parts.flatMap((p) => p.touch.map((t) => { const q = at(mul(this.moves.get(p.id) ?? STILL, p.pose), t.p); return [q[0], q[1], q[2] - t.r] as Vec3; }));
  }
  /** One moment of the simulation. */
  step(states: DeviceStates, ms: number) {
    for (const m of this.motors) {
      const s = states[m.device], d = this.drawn.get(m.joint);
      if (!s || !d) continue;
      const sign = m.reverse ? -1 : 1;
      if (s.kind === 'servo') { if (s.angle != null) this.angles.set(m.joint, d.centre + sign * (s.angle - 90)); }
      else if (s.angle != null) this.angles.set(m.joint, d.angle + sign * s.angle);      // stepper: from where it was switched on
      else if (s.rpm != null) {
        // too fast for the eye: shown slower, or it would seem to stand still
        const spin = (this.spun.get(m.joint) ?? 0) + sign * Math.min(400, s.rpm / 12) * 6 * (ms / 1000);
        this.spun.set(m.joint, spin % 360);
        this.angles.set(m.joint, d.angle + (spin % 360));
      }
    }
    for (const p of this.parts) {
      if (!p.joints.length) continue;
      let m = STILL;
      for (const j of p.joints) m = mul(m, about(j.pivot, j.axis, this.angles.get(j.id)! - this.drawn.get(j.id)!.angle));
      this.moves.set(p.id, mul(p.pose, mul(m, p.back)));
    }
    if (this.walks) this.stand(ms);
  }
  private stand(ms: number) {
    let grams = 0;
    const mass: Vec3 = [0, 0, 0];
    for (const p of this.parts) {
      const c = at(mul(this.moves.get(p.id) ?? STILL, p.pose), p.mass[1]);
      grams += p.mass[0];
      for (let k = 0; k < 3; k++) mass[k] += c[k] * p.mass[0];
    }
    const points = this.touching();
    const r = rest(points, mass.map((v) => v / Math.max(grams, 1e-6)) as Vec3);
    if (!r) return;
    const up = upright(r.normal);
    const level: Rigid = { r: up.r, t: [0, 0, this.ground - r.height] };
    const now = points.map((p) => at(level, p));
    const both = r.on.filter((k) => this.held.has(k));
    let flat: Rigid;
    if (both.length) {                                            // feet on the ground stay where they are: the body moves
      const f = flatFit(both.map((k) => now[k]), both.map((k) => this.held.get(k)!));
      flat = { r: about([0, 0, 0], [0, 0, 1], f.turn).r, t: [f.shift[0], f.shift[1], 0] };
    } else flat = { r: this.heading, t: [this.body.t[0], this.body.t[1], 0] };
    this.heading = flat.r;
    this.body = mul(flat, level);
    this.held = new Map(r.on.map((k) => [k, at(flat, now[k])]));
    this.tipping = r.steady ? 0 : this.tipping + ms;
    this.steady = this.tipping < 150;
  }
  private heading: number[] = STILL.r;
}

// ---------------------------------------------------------------- project
export interface SceneRobot { group: string; name: string; joints: string[]; free: string[] }
const members = (project: Project) => {
  const by = new Map<string, CadObject[]>();
  for (const o of project.cad_objects) if (o.robot_rig && o.mechanical_group) by.set(o.mechanical_group, [...(by.get(o.mechanical_group) ?? []), o]);
  return by;
};
const motorsOf = (project: Project, group: string): Motor[] =>
  Object.entries(project.firmware?.devices ?? {}).flatMap(([device, b]) => (b.drives?.group === group && project.instances.some((i) => i.id === device) ? [{ device, ...b.drives }] : []));
const NAMES: Record<string, string> = { arm: 'Braccio robotico', turntable: 'Base rotante', walker: 'Robot con zampe', drone: 'Drone' };

/** Robots of the scene that can be moved, with the joints no motor of the circuit turns yet (`free`). */
export function sceneRobots(project: Project): SceneRobot[] {
  return [...members(project)].map(([group, parts]) => {
    const joints = [...new Set(parts.flatMap((o) => o.robot_rig!.joints.map((j) => j.id)))];
    const busy = new Set(motorsOf(project, group).map((m) => m.joint));
    return { group, name: NAMES[(parts[0].mechanical_recipe as { model?: string } | undefined)?.model ?? ''] ?? 'Robot', joints, free: joints.filter((j) => !busy.has(j)) };
  }).filter((r) => r.joints.length);
}
export function buildRobots(project: Project): Robot[] {
  return [...members(project)].flatMap(([group, parts]) => {
    const motors = motorsOf(project, group);
    return motors.length ? [new Robot(parts, motors)] : [];
  });
}
/** The circuit without the motors of the robots: they are already drawn in the robot, with no need to show them twice. */
export function withoutRobotMotors(project: Project): Project {
  const groups = new Set(members(project).keys());
  const gone = new Set(Object.entries(project.firmware?.devices ?? {}).flatMap(([id, b]) => (b.drives && groups.has(b.drives.group) ? [id] : [])));
  if (!gone.size) return project;
  const nets = project.nets.map((n) => ({ ...n, endpoints: n.endpoints.filter((e) => !gone.has(e.instance_id)) })).filter((n) => n.endpoints.length > 1);
  const poses = Object.fromEntries(Object.entries(project.package_poses ?? {}).filter(([id]) => !gone.has(id)));
  return { ...project, instances: project.instances.filter((i) => !gone.has(i.id)), nets, ...(project.package_poses ? { package_poses: poses } : {}) };
}
/** What the moving robots depend on: positions of their parts and links to the motors. */
export const robotsKey = (project: Project) =>
  JSON.stringify([...members(project)].map(([g, parts]) => [motorsOf(project, g), parts.map((o) => [o.id, o.position, o.rotation, o.scale])]));
