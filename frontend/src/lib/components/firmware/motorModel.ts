/** Realistic look of servos, steppers and small motors in the 3D scene, shaped by the real measures of
 *  cad/robot/parts.py (sent by the catalogue as ``visual.shape``). Only visual, millimetres, resting on z = 0.
 *  Each builder returns the part that turns, so the scene can follow the simulated angle. */
import * as THREE from 'three';
import { box, paperTexture, put, rod, std, text } from './meshKit';

export type Shape = Record<string, number>;
const v = (s: Shape | null | undefined, k: string, d: number) => (s && Number.isFinite(s[k]) ? s[k] : d);

/** label facing +x, text left to right along +y */
function sideLabel(parent: THREE.Object3D, l: number, h: number, x: number, z: number, lines: string[], bg: string, ink: string) {
  const map = paperTexture(l, h, Math.min(40, 700 / l), (c) => {
    c.fillStyle = bg;
    c.fillRect(-l / 2, -h / 2, l, h);
    const k = Math.min(h / (lines.length + 0.8), (l * 1.6) / Math.max(...lines.map((s) => s.length), 4));
    lines.forEach((s, i) => text(c, s, 0, ((lines.length - 1) / 2 - i) * k * 1.2, k, ink, 'center', i ? 500 : 800));
  });
  const g = new THREE.PlaneGeometry(l, h);
  g.rotateX(Math.PI / 2);
  g.rotateZ(Math.PI / 2);
  put(parent, g, new THREE.MeshStandardMaterial({ map, roughness: 0.5 }), x, 0, z);
}

function wires(parent: THREE.Object3D, colors: string[], from: THREE.Vector3, dir: THREE.Vector3, len: number, r = 0.45) {
  colors.forEach((c, i) => {
    const off = (i - (colors.length - 1) / 2) * r * 2.05;
    const side = new THREE.Vector3(-dir.y, dir.x, 0).multiplyScalar(off);
    const a = from.clone().add(side);
    const pts = [a, a.clone().addScaledVector(dir, len * 0.4).setZ(Math.max(r, from.z * 0.6)), a.clone().addScaledVector(dir, len).setZ(r)];
    put(parent, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 20, r, 8, false), std(c, { roughness: 0.5 }));
  });
}

/** Two-arm horn, long side along local x, lying on z = 0. */
function horn(len: number, w: number, t: number) {
  const s = new THREE.Shape(), r1 = w / 2, r2 = w * 0.3, x = len / 2 - r2;
  s.moveTo(-x, -r2);
  s.lineTo(-r1 * 0.9, -r1);
  s.lineTo(r1 * 0.9, -r1);
  s.lineTo(x, -r2);
  s.absarc(x, 0, r2, -Math.PI / 2, Math.PI / 2, false);
  s.lineTo(r1 * 0.9, r1);
  s.lineTo(-r1 * 0.9, r1);
  s.lineTo(-x, r2);
  s.absarc(-x, 0, r2, Math.PI / 2, Math.PI * 1.5, false);
  return new THREE.ExtrudeGeometry(s, { depth: t, bevelEnabled: false, curveSegments: 12 });
}

/** Hobby servo: body along y, shaft near the +y end. Returns the horn, which turns about z. */
export function buildServo(group: THREE.Group, size: [number, number, number], color: string, s: Shape | null | undefined, label: string) {
  const width = v(s, 'width', size[0]), length = v(s, 'length', size[1] * 0.69), total = v(s, 'total', size[2]);
  const earZ = v(s, 'ear_z', total * 0.52), earT = v(s, 'ear_t', 2.5), ears = v(s, 'ears', size[1]), kase = v(s, 'case', total * 0.73);
  const shaftX = v(s, 'shaft_x', width / 2), holeX = v(s, 'hole_x', ears - 4.7), holeY = v(s, 'hole_y', 0), pilot = v(s, 'pilot', 1.8);
  const hornLen = v(s, 'horn_len', length * 1.4), hornW = v(s, 'horn_w', width * 0.6), hornT = v(s, 'horn_t', 2);
  const clear = length < 30;                          // micro servos: tinted see-through plastic
  const body = std(color, clear ? { transparent: true, opacity: 0.9, roughness: 0.25 } : { roughness: 0.5 });
  put(group, box(width, length, earZ), body, 0, 0, earZ / 2);
  put(group, box(width, ears, earT), body, 0, 0, earZ + earT / 2);
  const dark = std('#0b0c0e', { roughness: 0.9 });
  for (const sy of [-1, 1]) for (const sx of holeY ? [-1, 1] : [0]) put(group, rod(pilot / 2, earT + 0.04), dark, (sx * holeY) / 2, (sy * holeX) / 2, earZ + earT / 2);
  const upper = kase - earZ - earT;
  put(group, box(width, length, upper), body, 0, 0, earZ + earT + upper / 2);
  const sy = length / 2 - shaftX;
  const tower = Math.max(1.2, total - kase - hornT - 1.2);
  put(group, rod(width / 2, tower, width / 2, 40), body, 0, sy, kase + tower / 2);
  put(group, rod(width * 0.28, tower * 0.7, width * 0.28, 28), body, 0, sy - width * 0.55, kase + tower * 0.35);
  sideLabel(group, length * 0.86, Math.max(3, earZ * 0.55), width / 2 + 0.02, earZ * 0.5, [label, length < 30 ? 'MICRO SERVO' : 'DIGITAL SERVO'], clear ? '#e9eef7' : '#1b1d21', clear ? '#1c2a44' : '#e8e8e2');
  const turning = new THREE.Group();
  turning.position.set(0, sy, kase + tower);
  put(turning, rod(2.3, 1.2), std('#f1efe6', { roughness: 0.5 }), 0, 0, 0.6);
  const arm = put(turning, horn(hornLen, hornW, hornT), std('#f4f3ee', { roughness: 0.55 }), 0, 0, 1.2);
  arm.rotation.z = Math.PI / 2;
  put(turning, rod(hornW * 0.55, hornT + 0.6), std('#f4f3ee', { roughness: 0.55 }), 0, 0, 1.2 + (hornT + 0.6) / 2);
  put(turning, rod(0.9, 0.1), dark, 0, 0, 1.2 + hornT + 0.62);
  for (let i = 1; i <= 4; i++) for (const k of [-1, 1]) put(turning, rod(0.45, 0.06), dark, 0, k * (hornW * 0.55 + i * ((hornLen / 2 - hornW * 0.55 - 1.5) / 4)), 1.2 + hornT + 0.03);
  group.add(turning);
  wires(group, ['#6b3f22', '#d63a32', '#f29a1d'], new THREE.Vector3(0, -length / 2, earZ * 0.3), new THREE.Vector3(0, -1, 0), 18);
  return turning;
}

/** Stepper motor, shaft up. 28BYJ-48 (round can, off-centre shaft, blue cap) or NEMA 17 (square). */
export function buildStepper(group: THREE.Group, model: string | undefined, size: [number, number, number], s: Shape | null | undefined) {
  const turning = new THREE.Group();
  const steel = std('#c9ced4', { metalness: 0.5, roughness: 0.35 }), dark = std('#0b0c0e', { roughness: 0.9 });
  if (model === 'stepper_nema17') {
    const side = v(s, 'length', size[0]), h = v(s, 'height', size[2]), boss = v(s, 'boss', 22), pattern = v(s, 'pattern', 31), hole = v(s, 'hole', 3.2);
    const c = side * 0.12, half = side / 2, shape = new THREE.Shape();
    shape.moveTo(-half + c, -half);
    for (const [x, y] of [[half - c, -half], [half, -half + c], [half, half - c], [half - c, half], [-half + c, half], [-half, half - c], [-half, -half + c]]) shape.lineTo(x, y);
    const slab = (z0: number, z1: number, m: THREE.Material) => put(group, new THREE.ExtrudeGeometry(shape, { depth: z1 - z0, bevelEnabled: false }), m, 0, 0, z0);
    const alu = std('#d8dcdf', { metalness: 0.45, roughness: 0.4 });
    slab(0, h * 0.2, alu);
    slab(h * 0.2, h * 0.8, std('#1b1c1f', { roughness: 0.45 }));
    slab(h * 0.8, h, alu);
    put(group, rod(boss / 2, 2), alu, 0, 0, h + 1);
    for (const [x, y] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) put(group, rod(hole / 2, 0.1), dark, (x * pattern) / 2, (y * pattern) / 2, h + 0.05);
    put(group, box(10, 5.5, 6), std('#efece2', { roughness: 0.55 }), 0, -half - 2.2, 4);
    turning.position.set(0, 0, h + 2);
  } else {
    const d = v(s, 'diameter', size[0]), h = v(s, 'height', size[2]), offset = v(s, 'offset', 8), pattern = v(s, 'pattern', 35), hole = v(s, 'hole', 4.2), boss = v(s, 'boss', 9);
    const cy = size[1] / 2 - d / 2;
    put(group, rod(d / 2, h, d / 2, 48), steel, 0, cy, h / 2);
    const ear = new THREE.Shape();
    ear.moveTo(-pattern / 2, -3.5);
    ear.lineTo(pattern / 2, -3.5);
    ear.absarc(pattern / 2, 0, 3.5, -Math.PI / 2, Math.PI / 2, false);
    ear.lineTo(-pattern / 2, 3.5);
    ear.absarc(-pattern / 2, 0, 3.5, Math.PI / 2, Math.PI * 1.5, false);
    put(group, new THREE.ExtrudeGeometry(ear, { depth: 0.8, bevelEnabled: false, curveSegments: 16 }), steel, 0, cy, h - 0.8);
    for (const k of [-1, 1]) put(group, rod(hole / 2, 0.9), dark, (k * pattern) / 2, cy, h - 0.4);
    put(group, rod(boss / 2, 1.5), steel, 0, cy + offset, h + 0.75);
    put(group, box(15, 6, h * 0.85), std('#2f63c4', { roughness: 0.5 }), 0, cy - d / 2 - 1.2, (h * 0.85) / 2);
    wires(group, ['#2f63c4', '#e45b9a', '#f2c230', '#f29a1d', '#d63a32'], new THREE.Vector3(0, cy - d / 2 - 4.2, 3), new THREE.Vector3(0, -1, 0), 16, 0.4);
    turning.position.set(0, cy + offset, h + 1.5);
  }
  const sd = v(s, 'shaft_d', 5), len = v(s, 'shaft_len', 10);
  put(turning, rod(sd / 2, len, sd / 2, 24), steel, 0, 0, len / 2);
  put(turning, box(sd * 0.9, 0.6, len * 0.6), std('#ffcf6b', { roughness: 0.4 }), 0, sd * 0.25, len * 0.65);
  group.add(turning);
  return turning;
}

/** Brushless outrunner or small brushed motor with its propeller. Returns the propeller, which spins. */
export function buildPropMotor(group: THREE.Group, model: string | undefined, size: [number, number, number], color: string, s: Shape | null | undefined) {
  const d = v(s, 'diameter', size[0]), h = v(s, 'height', size[2] * 0.6), prop = v(s, 'propeller', size[0] * 3), shaftLen = v(s, 'shaft_len', 6);
  const turning = new THREE.Group();
  if (model === 'motor_coreless') {
    put(group, rod(d / 2, h, d / 2, 32), std('#c9ced4', { metalness: 0.5, roughness: 0.35 }), 0, 0, h / 2);
    put(group, rod(d * 0.3, 1, d * 0.3, 24), std('#b98a3a', { metalness: 0.4 }), 0, 0, h + 0.5);
    wires(group, ['#d63a32', '#1b1c1f'], new THREE.Vector3(0, 0, 1), new THREE.Vector3(1, 0, 0), 14, 0.35);
    turning.position.z = h + 1 + shaftLen * 0.5;
  } else {
    put(group, rod(d / 2, h * 0.22, d / 2, 40), std('#1b1c1f', { roughness: 0.5 }), 0, 0, h * 0.11);
    const bell = std(color || '#d04848', { metalness: 0.55, roughness: 0.3 });
    put(group, rod(d / 2, h * 0.7, d / 2, 40), bell, 0, 0, h * 0.22 + h * 0.35);
    put(group, rod(d * 0.42, h * 0.08, d * 0.42, 40), std('#2a2c30', { roughness: 0.5 }), 0, 0, h * 0.92 + h * 0.04);
    for (let i = 0; i < 12; i++) {
      const a = (i / 12) * Math.PI * 2;
      put(group, box(d * 0.05, 0.6, h * 0.42), std('#7a1f1f'), Math.cos(a) * (d / 2 + 0.01), Math.sin(a) * (d / 2 + 0.01), h * 0.5).rotation.z = a;
    }
    wires(group, ['#1b1c1f', '#1b1c1f', '#1b1c1f'], new THREE.Vector3(0, -d / 2, 1.5), new THREE.Vector3(0, -1, 0), 20, 0.5);
    turning.position.z = h + 1;
  }
  put(turning, rod(v(s, 'shaft_d', 2) / 2, shaftLen), std('#c9ced4', { metalness: 0.5 }), 0, 0, shaftLen / 2);
  const blades = new THREE.Group();
  blades.position.z = shaftLen * 0.55;
  const blade = std('#8fb7d8', { roughness: 0.35, transparent: true, opacity: 0.92 });
  for (const a of [0, Math.PI]) {
    const b = put(blades, box(prop / 2, prop * 0.09, 0.8), blade, 0, 0, 0);
    b.geometry.translate(prop / 4, 0, 0);
    b.rotation.set(0.25, 0, a);
  }
  put(blades, rod(prop * 0.06, 3), blade, 0, 0, 0);
  turning.add(blades);
  group.add(turning);
  return turning;
}
