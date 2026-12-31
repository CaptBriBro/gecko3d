/** Realistic look of small modules and batteries in the 3D scene: DC/DC converters, lithium charger, PCA9685 servo driver, cells.
 *  Only visual (millimetres, resting on z = 0): never part of solids, prints or exports. */
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import type { ParamValue } from '$lib/models/firmware';
import type { Vec3 } from '$lib/models/project';
import { Assembly, SILK, printedBoard, type BoardLed, type Pin } from './boardModel';
import { box, paintedBox, paperTexture, put, rod, std, text } from './meshKit';

/** ``power``: lit whenever the module is on, whatever colour it reports */
export interface ModuleParts { leds: (BoardLed & { power?: boolean })[] }

const BLUE = { mask: '#163f86', pour: '#1b4a99', track: '#2559b0' };
const GREEN = { mask: '#1c5a3a', pour: '#216844', track: '#2a7a51' };

/** Big solder pads at the corners of a module, labelled inward. */
function pads(w: number, l: number, list: [string, number, number][]): Pin[] {
  return list.map(([label, sx, sy]) => ({ x: sx * (w / 2 - 1.6), y: sy * (l / 2 - 1.6), label }));
}

function mt3608(a: Assembly): ModuleParts {
  const w = 17, l = 36;
  a.trimmer(0, 9.5, 0, true);
  a.inductor(-3.2, -2.0, 0, 5.8, 5.2, 4.5, '220');
  a.sot(3.6, -1.0, Math.PI / 2, 6, ['B628']);
  a.diode(3.4, -6.4, Math.PI / 2, true);
  a.smd(-3.4, -8.6, 0, 3.2, 1.6, 1.2, a.m.capacitor);
  a.smd(-3.4, 4.2, 0, 3.2, 1.6, 1.2, a.m.capacitor);
  a.res(3.6, 3.0, Math.PI / 2);
  a.res(5.6, 3.0, Math.PI / 2);
  printedBoard(a.group, {
    size: [w, l, a.top], corner: 0.5, ...BLUE, silk: SILK, ring: 1.25, hole: 0.75, hub: [0, -1], reach: 3, label: 1.0,
    pins: pads(w, l, [['VIN-', -1, -1], ['VIN+', 1, -1], ['VOUT-', -1, 1], ['VOUT+', 1, 1]]),
    silkscreen: (g) => text(g, 'MT3608', 0, -14.2, 1.1, SILK, 'center', 800),
  }, a.lands, a.m);
  return { leds: [] };
}

function mp1584(a: Assembly): ModuleParts {
  const w = 17, l = 22;
  a.inductor(-2.6, 2.0, 0, 5.8, 5.2, 3.0, '4R7');
  a.soic(3.2, -3.4, Math.PI / 2, 8, 1.27, 4.9, 3.9, 1.55, ['MP1584', 'EN']);
  a.diode(-3.0, -4.2, 0, true);
  a.trimmer(3.4, 4.3, 0, false);
  a.smd(-5.2, 7.4, Math.PI / 2, 3.2, 1.6, 1.2, a.m.capacitor);
  a.smd(-5.2, -8.0, Math.PI / 2, 3.2, 1.6, 1.2, a.m.capacitor);
  a.res(0.4, -8.0, Math.PI / 2);
  a.cap(2.0, -8.0, Math.PI / 2);
  printedBoard(a.group, {
    size: [w, l, a.top], corner: 0.5, ...GREEN, silk: SILK, ring: 1.1, hole: 0.65, hub: [2, -2], reach: 2.5, label: 0.9,
    pins: pads(w, l, [['IN-', -1, -1], ['IN+', -1, 1], ['OUT-', 1, -1], ['OUT+', 1, 1]]),
  }, a.lands, a.m);
  return { leds: [] };
}

function tp4056(a: Assembly): ModuleParts {
  const w = 17.5, l = 28;
  a.usb('c', 0, -l / 2, -1);
  a.soic(-1.6, -0.6, 0, 8, 1.27, 4.9, 3.9, 1.55, ['TP4056', '2405']);
  a.sot(4.6, 5.6, 0, 6, ['DW01A']);
  a.soic(-2.2, 6.4, 0, 8, 0.65, 3.0, 4.4, 1.1, ['8205A']);
  const red = a.led(5.6, -3.4, Math.PI / 2, '#ff3b30');
  const blue = a.led(5.6, -0.6, Math.PI / 2, '#3d86ff');
  a.res(3.6, -3.4, Math.PI / 2);
  a.res(3.6, -0.6, Math.PI / 2);
  a.res(-5.8, -0.6, Math.PI / 2);
  a.cap(-5.8, 2.6, Math.PI / 2);
  a.cap(1.6, 3.4);
  a.cap(-4.6, -4.4);
  printedBoard(a.group, {
    size: [w, l, a.top], corner: 0.5, ...BLUE, silk: SILK, ring: 1.0, hole: 0.55, hub: [0, 2], reach: 3, label: 0.8,
    pins: [...pads(w, l, [['IN+', 1, -0.45], ['IN-', -1, -0.45], ['OUT+', 1, 1], ['OUT-', -1, 1]]), { x: 2.2, y: l / 2 - 1.6, label: 'B+' }, { x: -2.2, y: l / 2 - 1.6, label: 'B-' }],
    silkscreen: (g) => {
      text(g, 'CHRG', 5.6, -5.1, 0.55, SILK);
      text(g, 'STDBY', 5.6, 1.1, 0.55, SILK);
      text(g, 'R3 1.2K', -1.6, -3.9, 0.55, SILK);
    },
  }, a.lands, a.m);
  return { leds: [red, blue] };
}

/** PCA9685 16-channel servo driver (Adafruit layout): 4 × 4 servo headers, screw terminal, address jumpers. */
function pca9685(a: Assembly): ModuleParts {
  const w = 62.23, l = 25.4, black = std('#151619', { roughness: 0.6 }), pin = std('#e0b55a', { metalness: 0.55, roughness: 0.32 });
  const columns: number[] = [];
  for (let gi = 0; gi < 4; gi++) for (let c = 0; c < 4; c++) columns.push(-24.13 + (gi * 5 + c) * 2.54 + 1.27);
  for (let gi = 0; gi < 4; gi++) {
    const x0 = columns[gi * 4] + 3 * 1.27;
    put(a.group, box(10.16, 7.62, 2.5), black, x0, -l / 2 + 5.4, a.top + 1.25);
  }
  for (const x of columns) for (let r = 0; r < 3; r++) put(a.group, box(0.64, 0.64, 6), pin, x, -l / 2 + 2.86 + r * 2.54, a.top + 3.0 + 0.6);
  for (const sx of [-1, 1]) {
    put(a.group, box(2.54, 15.24, 2.5), black, sx * 28.0, 1.0, a.top + 1.25);
    for (let i = 0; i < 6; i++) put(a.group, box(0.64, 0.64, 8.5), pin, sx * 28.0, 1.0 + (i - 2.5) * 2.54, a.top + 4.25);
  }
  const term = a.at(0, 7.2);
  put(term, box(10.2, 7.5, 9.5), std('#2f7bd0', { roughness: 0.5 }), 0, 0, 4.75);
  for (const sx of [-2.54, 2.54]) {
    put(term, rod(1.6, 0.3), std('#c9ced4', { metalness: 0.5 }), sx, 1.0, 9.65);
    put(term, box(2.4, 0.4, 0.1), std('#3b3f44'), sx, 1.0, 9.82);
  }
  a.soic(-13.5, 5.5, 0, 28, 0.65, 9.7, 4.4, 1.1, ['PCA9685PW', '2308']);
  const power = a.led(13.5, 9.5, 0, '#ff3b30');
  a.res(13.5, 7.6);
  a.cap(-13.5, 10.4);
  a.cap(-5.6, 3.2, Math.PI / 2);
  for (let i = 0; i < 6; i++) a.lands.push({ x: 18.5 + i * 1.9, y: 3.6, w: 0.9, l: 1.6, turn: 0 });
  printedBoard(a.group, {
    size: [w, l, a.top], corner: 1.0, ...BLUE, silk: SILK, ring: 2.2, hole: 1.25, hub: [-13.5, 5.5], reach: 4, label: 0.01,
    pins: [-1, 1].flatMap((sx) => [-1, 1].map((sy) => ({ x: (sx * 55.88) / 2, y: (sy * 19.05) / 2, label: '' }))),
    silkscreen: (g) => {
      columns.forEach((x, i) => text(g, String(i), x, -l / 2 + 10.4, 0.9, SILK));
      text(g, '16-CH 12-BIT PWM / SERVO DRIVER', 4.5, 11.3, 1.0, SILK, 'center', 700);
      text(g, 'A0  A1  A2  A3  A4  A5', 23.3, 5.4, 0.7, SILK);
      for (const [sx, labels] of [[-1, ['GND', 'OE', 'SCL', 'SDA', 'VCC', 'V+']], [1, ['GND', 'OE', 'SCL', 'SDA', 'VCC', 'V+']]] as const)
        labels.forEach((t, i) => text(g, t, sx * 25.3, 1.0 + (2.5 - i) * 2.54, 0.75, SILK, sx < 0 ? 'left' : 'right'));
      text(g, 'V+  GND', 0, 2.4, 0.8, SILK);
    },
  }, a.lands, a.m);
  return { leds: [{ ...power, power: true }] };
}

const MODULES: Record<string, { size: [number, number]; build: (a: Assembly) => ModuleParts }> = {
  mt3608: { size: [17, 36], build: mt3608 },
  mp1584en: { size: [17, 22], build: mp1584 },
  tp4056: { size: [17.5, 28], build: tp4056 },
  pca9685: { size: [62.23, 25.4], build: pca9685 },
};

/** Adds a power module to ``group`` and gives back its LEDs, in the group's frame. */
export function buildModule(group: THREE.Group, model: string | undefined, size: Vec3): ModuleParts {
  const [w, l] = size;
  const spec = model ? MODULES[model] : undefined;
  const body = new THREE.Group();
  group.add(body);
  const a = new Assembly(body, 1.2);
  if (!spec) {
    a.qfn(0, 0, 0, Math.min(5, w * 0.3), 0.9, ['IC']);
    printedBoard(body, { size: [w, l, a.top], corner: 0.5, ...BLUE, silk: SILK, ring: 1.0, hole: 0.55, hub: [0, 0], reach: 2, pins: [] }, a.lands, a.m);
    return { leds: [] };
  }
  const parts = spec.build(a);
  const sx = w / spec.size[0], sy = l / spec.size[1];
  if (Math.abs(sx - 1) > 0.01 || Math.abs(sy - 1) > 0.01) {
    body.scale.set(sx, sy, 1);
    for (const p of parts.leds) p.at.set(p.at.x * sx, p.at.y * sy, p.at.z);
  }
  return parts;
}

const num = (v: ParamValue | undefined, d: number) => (typeof v === 'number' && Number.isFinite(v) ? v : d);

/** Lithium-polymer pouch: foil body with its label, sealed top, tape over the protection board, red and black leads. */
function pouch(group: THREE.Group, w: number, l: number, t: number, mah: number) {
  const seal = Math.min(6, l * 0.12), bodyL = l - seal;
  const foil = std('#cfd3d8', { metalness: 0.35, roughness: 0.38 });
  const cell = new THREE.Mesh(new RoundedBoxGeometry(w, bodyL, t, 3, Math.min(t * 0.45, 1.5)), foil);
  cell.position.set(0, -seal / 2, t / 2);
  group.add(cell);
  const code = `${String(Math.round(t * 10)).padStart(2, '0')}${String(Math.round(w)).padStart(2, '0')}${String(Math.round(l)).padStart(2, '0')}`;
  const lw = w * 0.86, ll = bodyL * 0.78;
  const label = paintedBox(lw, ll, 0.05, foil, (c) => {
    c.fillStyle = '#1d5fae';
    c.fillRect(-lw / 2, -ll / 2, lw, ll);
    c.fillStyle = '#f1c232';
    c.fillRect(-lw / 2, ll / 2 - ll * 0.24, lw, ll * 0.24);
    const k = Math.min(lw / 9, ll / 7);
    text(c, 'Li-Polymer', 0, ll / 2 - ll * 0.12, k * 0.9, '#1d2a44', 'center', 800);
    text(c, '3.7V', 0, ll * 0.08, k * 1.25, '#ffffff', 'center', 800);
    text(c, `${Math.round(mah)}mAh`, 0, -ll * 0.12, k * 1.0, '#ffffff', 'center', 700);
    text(c, code, 0, -ll * 0.32, k * 0.75, '#d6e4f5', 'center', 600);
  }, { roughness: 0.6 });
  label.position.set(0, -seal / 2, t + 0.025);
  group.add(label);
  put(group, box(w * 0.98, seal, Math.max(0.3, t * 0.12)), foil, 0, l / 2 - seal / 2, t / 2);
  put(group, box(w * 0.78, seal * 0.7, Math.min(t, 2.4)), std('#d9a42b', { roughness: 0.4, transparent: true, opacity: 0.92 }), 0, l / 2 - seal * 0.5, Math.min(t, 2.4) / 2 + t * 0.2);
  const lead = (x: number, color: string, side: number) => {
    const y0 = l / 2, z0 = t * 0.45;
    const curve = new THREE.CatmullRomCurve3([new THREE.Vector3(x, y0, z0), new THREE.Vector3(x + side * 1.5, y0 + 6, z0 * 0.7), new THREE.Vector3(x + side * 1.2, y0 + 14, 0.7)]);
    put(group, new THREE.TubeGeometry(curve, 24, 0.55, 10, false), std(color, { roughness: 0.45 }));
  };
  lead(-1.4, '#d63a32', -1);
  lead(1.4, '#1b1c1f', 1);
  const jst = put(group, box(5.8, 4.5, 3.4), std('#f1eee4', { roughness: 0.55 }), 0, l / 2 + 16, 1.7);
  jst.rotation.z = 0;
}

/** 18650 cylinder lying along y: printed wrap, steel can, positive button. */
function cylinder(group: THREE.Group, d: number, l: number, mah: number) {
  const r = d / 2, steel = std('#d5dade', { metalness: 0.5, roughness: 0.3 });
  const wrapL = l - 1.2, around = Math.PI * d;
  const map = paperTexture(around, wrapL, Math.min(24, 1600 / around), (c) => {
    c.fillStyle = '#2f6db3';
    c.fillRect(-around / 2, -wrapL / 2, around, wrapL);
    c.fillStyle = '#e8eef5';
    c.fillRect(-around / 2, -wrapL / 2 + wrapL * 0.12, around, 0.8);
    c.fillRect(-around / 2, wrapL / 2 - wrapL * 0.12, around, 0.8);
    for (const u of [0, around / 2]) {
      text(c, `18650  3.6V  ${Math.round(mah)}mAh`, u - around / 4, 0, 3.4, '#ffffff', 'center', 800, Math.PI / 2);
      text(c, 'Li-ion  ⊕ →', u - around / 4 + 4.2, 0, 2.2, '#cfe0f4', 'center', 600, Math.PI / 2);
    }
  });
  const wrap = new THREE.Mesh(new THREE.CylinderGeometry(r, r, wrapL, 48, 1, true), new THREE.MeshStandardMaterial({ map, roughness: 0.4 }));
  wrap.position.set(0, 0, r);
  group.add(wrap);
  const can = new THREE.CylinderGeometry(r * 0.985, r * 0.985, l - 0.2, 48);
  put(group, can, steel, 0, 0, r);
  put(group, new THREE.CylinderGeometry(r * 0.75, r * 0.75, 0.25, 40), std('#f4f4f0', { roughness: 0.6 }), 0, l / 2 - 0.05, r);
  put(group, new THREE.CylinderGeometry(r * 0.38, r * 0.42, 0.9, 32), steel, 0, l / 2 + 0.35, r);
}

/** Adds a battery to ``group``; ``size`` is (width, length, height) as the scene uses it. */
export function buildBattery(group: THREE.Group, model: string | undefined, size: Vec3, params: Record<string, ParamValue> = {}) {
  const [w, l, h] = size;
  if (model === 'cell_18650') cylinder(group, Math.min(w, h), l, num(params.capacity, 2500));
  else pouch(group, w, l, h, num(params.capacity, 1000));
}
