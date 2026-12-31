/** Realistic look of the ESP32 boards in the 3D scene: printed circuit with silkscreen, tracks and pads,
 *  USB connector, chips, crystal, regulator, buttons, antenna, small parts and the two LEDs.
 *  Only visual (millimetres, resting on z = 0): never part of solids, prints or exports, and not a
 *  verified mechanical model of any specific vendor's board. */
import * as THREE from 'three';
import type { Vec3 } from '$lib/models/project';
import { box, paintedBox, paperTexture, put, rod, roundRect, std, text } from './meshKit';

export interface BoardLed { material: THREE.MeshStandardMaterial; at: THREE.Vector3; color: string; size: number }
export interface BoardParts { power: BoardLed | null; user: BoardLed | null }

type Rect = { x: number; y: number; w: number; l: number; turn: number };
export type Pin = { x: number; y: number; label: string };

export function palette() {
  return {
    // the viewport has no environment map: moderate metalness keeps metals bright under its lights
    gold: std('#e0b55a', { metalness: 0.55, roughness: 0.32 }),
    steel: std('#e4e8eb', { metalness: 0.5, roughness: 0.3 }),
    tin: std('#d2d6da', { metalness: 0.45, roughness: 0.38 }),
    epoxy: std('#1d1e21', { roughness: 0.48 }),
    plastic: std('#131417', { roughness: 0.62 }),
    dark: std('#0b0c0e', { roughness: 0.8 }),
    capacitor: std('#c4a174', { roughness: 0.7 }),
    resistor: std('#16171a', { roughness: 0.6 }),
    white: std('#efeee8', { roughness: 0.5 }),
    ceramic: std('#ddd6c4', { roughness: 0.75 }),
    antenna: std('#262b36', { roughness: 0.45 }),
  };
}
export type Palette = ReturnType<typeof palette>;

export const mark = (body: string, lines: string[], ink = '#8e9196', dot = true) => (g: CanvasRenderingContext2D) => {
  const c = g.canvas, k = Math.abs(g.getTransform().a), w = c.width / k, l = c.height / k;
  g.fillStyle = body;
  g.fillRect(-w / 2, -l / 2, w, l);
  const size = Math.min(l / (lines.length + 1.8), (w * 1.25) / Math.max(4, ...lines.map((s) => s.length)));
  lines.forEach((s, i) => text(g, s, 0, ((lines.length - 1) / 2 - i) * size * 1.25, size, ink, 'center', 500));
  if (dot) {
    g.fillStyle = '#3a3c40';
    g.beginPath();
    g.arc(-w / 2 + Math.min(w, l) * 0.11, l / 2 - Math.min(w, l) * 0.11, Math.min(w, l) * 0.05, 0, Math.PI * 2);
    g.fill();
  }
};

/** Components soldered on a board: each sits in its own small group on the top copper. */
export class Assembly {
  readonly lands: Rect[] = [];
  readonly m: Palette = palette();
  constructor(readonly group: THREE.Group, readonly top: number) {}

  /** a group standing on the board at (x, y), turned by ``turn`` radians */
  at(x: number, y: number, turn = 0) {
    const g = new THREE.Group();
    g.position.set(x, y, this.top);
    g.rotation.z = turn;
    this.group.add(g);
    return g;
  }

  /** copper left bare under a lead, given in the part's own frame */
  land(g: THREE.Group, lx: number, ly: number, w: number, l: number) {
    const c = Math.cos(g.rotation.z), s = Math.sin(g.rotation.z);
    this.lands.push({ x: g.position.x + lx * c - ly * s, y: g.position.y + lx * s + ly * c, w, l, turn: g.rotation.z });
  }

  /** two-terminal chip part: resistor, capacitor (length along local x) */
  smd(x: number, y: number, turn: number, len: number, wid: number, h: number, body: THREE.Material) {
    const g = this.at(x, y, turn), end = len * 0.2;
    put(g, box(len - 2 * end, wid * 0.96, h), body, 0, 0, h / 2);
    for (const s of [-1, 1]) {
      put(g, box(end, wid, h * 1.02), this.m.tin, s * (len / 2 - end / 2), 0, h / 2);
      this.land(g, s * (len / 2 - end / 2), 0, end * 1.9, wid * 1.2);
    }
    return g;
  }
  cap(x: number, y: number, turn = 0) { return this.smd(x, y, turn, 1.0, 0.5, 0.5, this.m.capacitor); }
  res(x: number, y: number, turn = 0) { return this.smd(x, y, turn, 1.0, 0.5, 0.35, this.m.resistor); }

  /** 0603 LED: white body and a clear lens that glows */
  led(x: number, y: number, turn: number, color: string): BoardLed {
    const g = this.smd(x, y, turn, 1.6, 0.8, 0.22, this.m.white);
    const off = new THREE.Color(color).lerp(new THREE.Color('#ffffff'), 0.62);
    const lens = std('#' + off.getHexString(), { transparent: true, opacity: 0.88, roughness: 0.15, emissive: '#000000' });
    put(g, box(0.95, 0.72, 0.32), lens, 0, 0, 0.22 + 0.16);
    return { material: lens, at: new THREE.Vector3(x, y, this.top + 0.55), color, size: 1.6 };
  }

  /** square flat no-lead chip */
  qfn(x: number, y: number, turn: number, side: number, h: number, lines: string[]) {
    const g = this.at(x, y, turn);
    const o = paintedBox(side, side, h, this.m.epoxy, mark('#1d1e21', lines), { roughness: 0.55 });
    o.position.z = h / 2;
    g.add(o);
    this.land(g, 0, 0, side + 0.36, side + 0.36);
    return g;
  }

  /** SOT-23 (3, 5 or 6 leads), long side along local x */
  sot(x: number, y: number, turn: number, leads: 3 | 5 | 6, lines: string[]) {
    const g = this.at(x, y, turn), w = 2.9, l = 1.6, h = 1.05;
    const o = paintedBox(w, l, h - 0.1, this.m.epoxy, mark('#1d1e21', lines, '#9a9da1', false));
    o.position.z = 0.1 + (h - 0.1) / 2;
    g.add(o);
    const rows: [number, number][] = leads === 6 ? [[-0.95, -1], [0, -1], [0.95, -1], [-0.95, 1], [0, 1], [0.95, 1]] : leads === 5 ? [[-0.95, -1], [0, -1], [0.95, -1], [-0.95, 1], [0.95, 1]] : [[-0.95, -1], [0.95, -1], [0, 1]];
    for (const [lx, s] of rows) {
      put(g, box(0.42, 0.75, 0.14), this.m.tin, lx, s * (l / 2 + 0.2), 0.12);
      this.land(g, lx, s * (l / 2 + 0.35), 0.6, 0.9);
    }
    return g;
  }

  /** SOT-223 regulator: three leads on one side, the wide tab on the other */
  sot223(x: number, y: number, turn: number, lines: string[]) {
    const g = this.at(x, y, turn), w = 6.5, l = 3.5, h = 1.6;
    const o = paintedBox(w, l, h - 0.1, this.m.epoxy, mark('#1d1e21', lines, '#9a9da1', false));
    o.position.z = 0.1 + (h - 0.1) / 2;
    g.add(o);
    put(g, box(3.0, 1.6, 0.25), this.m.tin, 0, l / 2 + 0.6, 0.13);
    this.land(g, 0, l / 2 + 0.9, 3.4, 2.0);
    for (const lx of [-2.3, 0, 2.3]) {
      put(g, box(0.7, 1.4, 0.18), this.m.tin, lx, -l / 2 - 0.5, 0.12);
      this.land(g, lx, -l / 2 - 0.8, 1.0, 1.6);
    }
    return g;
  }

  /** crystal in a ceramic can with a metal lid */
  crystal(x: number, y: number, turn: number, w: number, l: number) {
    const g = this.at(x, y, turn);
    put(g, box(w, l, 0.3), this.m.ceramic, 0, 0, 0.15);
    put(g, box(w - 0.3, l - 0.3, 0.42), this.m.steel, 0, 0, 0.3 + 0.21);
    for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) this.land(g, sx * (w / 2 - 0.4), sy * (l / 2 - 0.35), 1.0, 0.9);
    return g;
  }

  /** small tactile switch: black base, steel cover, actuator; long side along local x */
  tactile(x: number, y: number, turn: number, w: number, l: number, h: number, round: boolean) {
    const g = this.at(x, y, turn);
    put(g, box(w, l, h * 0.5), this.m.plastic, 0, 0, h * 0.25);
    put(g, box(w * 0.98, l * 0.98, 0.12), this.m.steel, 0, 0, h * 0.5 + 0.06);
    const s = Math.min(w, l);
    if (round) put(g, rod(s * 0.3, h * 0.44), std('#2a2c30', { roughness: 0.5 }), 0, 0, h * 0.5 + h * 0.22);
    else put(g, box(s * 0.62, s * 0.45, h * 0.42), std('#e9e6dc', { roughness: 0.55 }), 0, 0, h * 0.5 + h * 0.21);
    for (const [sx, sy] of [[-1, -1], [1, -1], [-1, 1], [1, 1]]) {
      put(g, box(0.7, 0.55, 0.14), this.m.steel, sx * (w / 2 + 0.25), sy * l * 0.3, 0.07);
      this.land(g, sx * (w / 2 + 0.3), sy * l * 0.3, 1.0, 0.8);
    }
    return g;
  }

  /** ceramic chip antenna with metal ends */
  chipAntenna(x: number, y: number, turn: number, w: number, l: number, h: number) {
    const g = this.smd(x, y, turn, w, l, h, this.m.antenna);
    return g;
  }

  /** SOD-123 diode with the cathode band (or SMA with ``big``) */
  diode(x: number, y: number, turn: number, big = false) {
    const g = this.at(x, y, turn), [w, l, h] = big ? [4.3, 2.6, 2.1] : [2.7, 1.6, 1.0];
    put(g, box(w, l, h - 0.1), this.m.epoxy, 0, 0, 0.1 + (h - 0.1) / 2);
    put(g, box(big ? 0.6 : 0.38, l * 0.98, 0.02), std('#b8bcc0', { roughness: 0.6 }), -w / 2 + (big ? 0.8 : 0.55), 0, h + 0.01);
    for (const s of [-1, 1]) {
      put(g, box(0.7, 0.75, 0.14), this.m.tin, s * (w / 2 + 0.25), 0, 0.12);
      this.land(g, s * (w / 2 + 0.35), 0, 1.0, 1.0);
    }
    return g;
  }

  /** gull-wing package (SOIC, SOP, TSSOP): ``n`` leads on the two long sides, body ``w`` along local x */
  soic(x: number, y: number, turn: number, n: number, pitch: number, w: number, l: number, h: number, lines: string[]) {
    const g = this.at(x, y, turn), k = n / 2;
    const o = paintedBox(w, l, h - 0.15, this.m.epoxy, mark('#1d1e21', lines));
    o.position.z = 0.15 + (h - 0.15) / 2;
    g.add(o);
    for (let i = 0; i < k; i++)
      for (const s of [-1, 1]) {
        const lx = (i - (k - 1) / 2) * pitch;
        put(g, box(pitch * 0.45, 1.0, 0.16), this.m.tin, lx, s * (l / 2 + 0.45), 0.14);
        this.land(g, lx, s * (l / 2 + 0.6), pitch * 0.6, 1.4);
      }
    return g;
  }

  /** open power inductor (CD54 kind): two ferrite plates and the copper winding between them */
  inductor(x: number, y: number, turn: number, w: number, l: number, h: number, value: string) {
    const g = this.at(x, y, turn), plate = h * 0.2, ferrite = std('#232427', { roughness: 0.75 });
    put(g, box(w, l, plate), ferrite, 0, 0, plate / 2);
    put(g, rod(Math.min(w, l) * 0.42, h - 2 * plate, Math.min(w, l) * 0.42, 32), std('#b8682f', { metalness: 0.55, roughness: 0.35 }), 0, 0, h / 2);
    const top = paintedBox(w, l, plate, ferrite, mark('#232427', [value], '#a7a9ad', false));
    top.position.z = h - plate / 2;
    g.add(top);
    for (const s of [-1, 1]) this.land(g, s * (w / 2 - 0.6), 0, 1.6, l * 0.6);
    return g;
  }

  /** trimmer: multi-turn 3296 standing (``tall``) or single-turn 3362 */
  trimmer(x: number, y: number, turn: number, tall: boolean) {
    const g = this.at(x, y, turn), blue = std('#2a62c9', { roughness: 0.5 });
    if (tall) {
      const [w, l, h] = [9.5, 4.8, 10];
      put(g, box(w, l, h), blue, 0, 0, h / 2);
      put(g, rod(1.15, 0.8), this.m.gold, -w / 2 + 1.6, 0, h + 0.4);
      put(g, box(1.9, 0.3, 0.12), std('#6d5a2e'), -w / 2 + 1.6, 0, h + 0.82);
      for (const lx of [-2.54, 0, 2.54]) this.land(g, lx, 0, 1.4, 1.4);
    } else {
      const [w, l, h] = [6.6, 7.0, 4.5];
      put(g, box(w, l, h * 0.7), blue, 0, 0, h * 0.35);
      put(g, rod(2.4, h * 0.3), std('#efe9da', { roughness: 0.5 }), 0, 0, h * 0.85);
      put(g, box(3.6, 0.6, 0.1), std('#8d877a'), 0, 0, h + 0.02);
      for (const lx of [-2.5, 0, 2.5]) this.land(g, lx, -l / 2 + 0.6, 1.2, 1.2);
    }
    return g;
  }

  /** microSD socket (push-push), steel cover */
  microSd(x: number, y: number, turn: number) {
    const g = this.at(x, y, turn), [w, l, h] = [14.0, 15.0, 1.85];
    put(g, box(w, l, 0.3), this.m.plastic, 0, 0, 0.15);
    const lid = paintedBox(w, l - 0.6, h - 0.3, this.m.steel, (c) => {
      c.fillStyle = '#cfd4d9';
      c.fillRect(-w / 2, -l / 2, w, l);
      c.strokeStyle = '#a5acb3';
      c.lineWidth = 0.2;
      c.strokeRect(-w / 2 + 1, -l / 2 + 1.2, w - 2, l - 3);
      text(c, 'PUSH', 0, -l / 2 + 2.2, 1.1, '#8e959c', 'center', 700);
    }, { metalness: 0.5, roughness: 0.32 });
    lid.position.set(0, 0.3, 0.3 + (h - 0.3) / 2);
    g.add(lid);
    for (const s of [-1, 1]) this.land(g, s * (w / 2 + 0.3), 0, 1.0, 3.0);
    return g;
  }

  /** USB receptacle at a board edge: ``side`` -1 for the bottom edge (-y), +1 for the top edge */
  usb(kind: 'c' | 'micro', x: number, edge: number, side: -1 | 1) {
    const g = this.at(x, edge, side > 0 ? Math.PI : 0);
    const [W, H, D, over] = kind === 'c' ? [8.94, 3.16, 7.35, 1.0] : [7.5, 2.5, 5.6, 0.8];
    const outer = new THREE.Shape(), inner = new THREE.Path();
    if (kind === 'c') {
      stadium(outer, W, H, 1.45, 0);
      stadium(inner, W - 0.5, H - 0.5, 1.2, 0.25);
    } else {
      poly(outer, [[-3.0, 0], [3.0, 0], [3.75, 0.75], [3.75, 2.5], [-3.75, 2.5], [-3.75, 0.75]]);
      poly(inner, [[-2.75, 0.26], [2.75, 0.26], [3.47, 0.88], [3.47, 2.24], [-3.47, 2.24], [-3.47, 0.88]]);
    }
    outer.holes.push(inner);
    const shell = new THREE.ExtrudeGeometry(outer, { depth: D, bevelEnabled: false, curveSegments: 12 });
    shell.rotateX(Math.PI / 2);            // profile stands up, length runs into the board
    shell.translate(0, D - over, 0);
    put(g, shell, this.m.steel);
    const back = D - over - 1.4;
    put(g, box(W - 0.6, 0.3, H - 0.6), this.m.dark, 0, back + 0.15, H / 2);
    if (kind === 'c') {
      put(g, box(6.6, D * 0.55, 0.62), this.m.plastic, 0, back - D * 0.275, H / 2);
      put(g, box(5.6, D * 0.38, 0.66), this.m.gold, 0, back - D * 0.32, H / 2);
    } else {
      put(g, box(5.0, D * 0.5, 0.45), this.m.plastic, 0, back - D * 0.25, H - 0.72);
      put(g, box(4.0, D * 0.34, 0.48), this.m.gold, 0, back - D * 0.3, H - 0.72);
    }
    for (const s of [-1, 1]) {
      put(g, box(0.5, 1.3, H * 0.5), this.m.steel, s * (W / 2 + 0.25), 0.95, H * 0.25);
      this.land(g, s * (W / 2 + 0.3), 0.95, 1.1, 1.5);
      put(g, box(0.5, 1.0, 0.5), this.m.steel, s * (W / 2 + 0.25), D - over - 0.9, 0.25);
      this.land(g, s * (W / 2 + 0.3), D - over - 0.9, 1.1, 1.4);
    }
    for (let i = 0; i < (kind === 'c' ? 12 : 5); i++) {
      const n = kind === 'c' ? 12 : 5, lx = (i - (n - 1) / 2) * (kind === 'c' ? 0.5 : 0.65);
      put(g, box(0.25, 0.7, 0.1), this.m.tin, lx, D - over + 0.3, 0.05);
      this.land(g, lx, D - over + 0.35, 0.3, 1.0);
    }
    return g;
  }

  /** ESP32-WROOM-32 module: small board with castellated pads, steel shield and printed antenna */
  wroom(x: number, y: number) {
    const g = this.at(x, y), w = 18, l = 25.5, t = 0.8;
    const mask = '#17202c';
    slab(g, w, l, t, 0.4, mask, (c) => {
      c.fillStyle = mask;
      c.fillRect(-w / 2, -l / 2, w, l);
      c.strokeStyle = '#c99a45';                // meander antenna at the free end
      c.lineWidth = 0.5;
      c.beginPath();
      const y0 = l / 2 - 6.2, x0 = -w / 2 + 2.2;
      c.moveTo(x0, y0);
      for (let i = 0, x1 = x0; i < 6; i++, x1 += 2.4) {
        c.lineTo(x1, l / 2 - 1.1);
        c.lineTo(x1 + 1.2, l / 2 - 1.1);
        c.lineTo(x1 + 1.2, y0 + 0.8);
        c.lineTo(x1 + 2.4, y0 + 0.8);
      }
      c.stroke();
      c.fillStyle = '#c99a45';
      const pad = (px: number, py: number, pw: number, pl: number) => c.fillRect(px - pw / 2, py - pl / 2, pw, pl);
      for (let i = 0; i < 14; i++) for (const s of [-1, 1]) pad(s * (w / 2 - 0.45), -l / 2 + 1.5 + 1.27 * i + 0.5, 0.9, 0.9);
      for (let i = 0; i < 10; i++) pad(-5.715 + 1.27 * i, -l / 2 + 0.45, 0.9, 0.9);
      c.fillStyle = '#05060a';
      for (let i = 0; i < 14; i++) for (const s of [-1, 1]) { c.beginPath(); c.arc(s * w / 2, -l / 2 + 2.0 + 1.27 * i, 0.3, 0, Math.PI * 2); c.fill(); }
      text(c, 'ANT', w / 2 - 2.0, l / 2 - 3.6, 0.9, '#d9dde0');
    });
    const shield = paintedBox(15.8, 17.6, 2.2, this.m.steel, (c) => {
      c.fillStyle = '#c9ced3';
      c.fillRect(-7.9, -8.8, 15.8, 17.6);
      c.strokeStyle = '#a9b0b6';
      c.lineWidth = 0.18;
      c.strokeRect(-7.2, -8.1, 14.4, 16.2);
      const ink = '#6c747b';
      text(c, 'ESP32-WROOM-32', 0, 4.2, 1.55, ink, 'center', 700);
      text(c, 'Wi-Fi · Bluetooth', 0, 1.8, 1.0, ink, 'center', 500);
      text(c, '2.4 GHz', 0, 0.2, 1.0, ink, 'center', 500);
      c.strokeStyle = ink;
      c.lineWidth = 0.14;
      c.strokeRect(-4.5, -6.6, 9, 4.6);
      for (let i = 0; i < 9; i++) { c.fillStyle = ink; c.fillRect(-4.0 + i * 0.95, -5.6, 0.12 + (i % 3) * 0.12, 2.6); }
    }, { metalness: 0.5, roughness: 0.32 });
    shield.position.set(0, -l / 2 + 1.0 + 8.8, t + 1.1);
    g.add(shield);
    for (let i = 0; i < 14; i++) for (const s of [-1, 1]) this.land(g, s * (w / 2 + 0.15), -l / 2 + 2.0 + 1.27 * i, 1.0, 0.9);
    for (let i = 0; i < 10; i++) this.land(g, -5.715 + 1.27 * i, -l / 2 - 0.15, 0.9, 1.0);
    return g;
  }
}

function stadium(p: THREE.Path, w: number, h: number, r: number, y0: number) {
  const x = w / 2, c = Math.min(r, x, h / 2);
  p.moveTo(-x + c, y0);
  p.lineTo(x - c, y0);
  p.absarc(x - c, y0 + c, c, -Math.PI / 2, 0, false);
  p.lineTo(x, y0 + h - c);
  p.absarc(x - c, y0 + h - c, c, 0, Math.PI / 2, false);
  p.lineTo(-x + c, y0 + h);
  p.absarc(-x + c, y0 + h - c, c, Math.PI / 2, Math.PI, false);
  p.lineTo(-x, y0 + c);
  p.absarc(-x + c, y0 + c, c, Math.PI, Math.PI * 1.5, false);
}
function poly(p: THREE.Path, pts: [number, number][]) {
  p.moveTo(...pts[0]);
  for (const q of pts.slice(1)) p.lineTo(...q);
  p.lineTo(...pts[0]);
}

/** A board with rounded corners: solder mask on both faces, fibreglass edge, drawing on the top. */
export function slab(parent: THREE.Object3D, w: number, l: number, t: number, r: number, mask: string, paint: (g: CanvasRenderingContext2D) => void) {
  const shape = roundRect(w, l, r);
  const body = new THREE.ExtrudeGeometry(shape, { depth: t, bevelEnabled: false, curveSegments: 6 });
  put(parent, body, [std(mask, { roughness: 0.4 }), std('#4b4636', { roughness: 0.85 })]);
  const map = paperTexture(w, l, Math.min(48, 1400 / Math.max(w, l)), paint);
  map.repeat.set(1 / w, 1 / l);              // ShapeGeometry gives millimetre UVs
  map.offset.set(0.5, 0.5);
  put(parent, new THREE.ShapeGeometry(shape, 6), new THREE.MeshStandardMaterial({ map, roughness: 0.38, metalness: 0.05 }), 0, 0, t + 0.004);
}

export interface Sheet {
  size: [number, number, number];
  corner: number;
  mask: string;
  pour: string;
  track: string;
  silk: string;
  /** height of the pin labels, mm */
  label?: number;
  pins: Pin[];
  ring: number;
  hole: number;
  hub: [number, number];
  reach: number;
  keepout?: [number, number, number, number];
  silkscreen?: (g: CanvasRenderingContext2D, s: Sheet) => void;
}

/** Deterministic scatter for vias, so the board looks the same at each redraw. */
function scatter(seed: number) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

export function printedBoard(group: THREE.Group, s: Sheet, lands: Rect[], m: Palette) {
  const [w, l, t] = s.size;
  slab(group, w, l, t, s.corner, s.mask, (g) => {
    g.fillStyle = s.mask;
    g.fillRect(-w / 2, -l / 2, w, l);
    g.fillStyle = s.pour;                      // ground pour under the mask, with clearances
    g.fill(new Path2D(rectPath(w - 1.0, l - 1.0)));
    g.fillStyle = s.mask;
    for (const p of s.pins) circle(g, p.x, p.y, s.ring + 0.35);
    if (s.keepout) { const [x, y, kw, kl] = s.keepout; g.fillRect(x - kw / 2, y - kl / 2, kw, kl); }
    g.strokeStyle = s.track;                   // tracks from the header pins to the chip
    g.lineWidth = 0.25;
    const [hx, hy] = s.hub;
    for (const p of s.pins) {
      const sx = Math.sign(p.x) || 1, ty = hy + (p.y - hy) * 0.42, tx = hx + sx * s.reach;
      const q1 = p.x - sx * 1.4;
      let q2 = tx + sx * Math.abs(ty - p.y);
      if (sx * (q1 - q2) < 0) q2 = q1;
      g.beginPath();
      g.moveTo(p.x, p.y);
      g.lineTo(q2, p.y);
      g.lineTo(tx, ty);
      g.lineTo(tx - sx * 0.7, ty);
      g.stroke();
    }
    const rnd = scatter(Math.round(w * 131 + l * 17));
    for (let i = 0; i < 26; i++) {             // vias
      const a = rnd() * Math.PI * 2, d = s.reach * (0.9 + rnd() * 1.1);
      const x = hx + Math.cos(a) * d, y = hy + Math.sin(a) * d * 1.3;
      if (Math.abs(x) > w / 2 - 2.2 || Math.abs(y) > l / 2 - 1.4) continue;
      if (s.keepout && Math.abs(x - s.keepout[0]) < s.keepout[2] / 2 && Math.abs(y - s.keepout[1]) < s.keepout[3] / 2) continue;
      g.fillStyle = '#a9adb1';
      circle(g, x, y, 0.3);
      g.fillStyle = '#07080a';
      circle(g, x, y, 0.14);
    }
    g.fillStyle = '#c6cbd0';                   // bare copper under the parts
    for (const r of lands) {
      g.save();
      g.translate(r.x, r.y);
      g.rotate(r.turn);
      g.fillRect(-r.w / 2, -r.l / 2, r.w, r.l);
      g.restore();
    }
    for (const p of s.pins) {
      g.fillStyle = '#d6ad57';
      circle(g, p.x, p.y, s.ring);
      g.fillStyle = '#050607';
      circle(g, p.x, p.y, s.hole);
    }
    const size = s.label ?? Math.min(1.05, w / 18);
    for (const p of s.pins) text(g, p.label, p.x < 0 ? p.x + s.ring + 0.45 : p.x - s.ring - 0.45, p.y, size, s.silk, p.x < 0 ? 'left' : 'right', 700);
    s.silkscreen?.(g, s);
  });
  for (const p of s.pins) {                    // the plated rings catch the light
    const ring = new THREE.RingGeometry(s.hole, s.ring, 28);
    put(group, ring, m.gold, p.x, p.y, t + 0.02);
  }
}

function circle(g: CanvasRenderingContext2D, x: number, y: number, r: number) {
  g.beginPath();
  g.arc(x, y, r, 0, Math.PI * 2);
  g.fill();
}
function rectPath(w: number, l: number) {
  return `M ${-w / 2} ${-l / 2} H ${w / 2} V ${l / 2} H ${-w / 2} Z`;
}
export function column(x: number, top: number, labels: string[]): Pin[] {
  return labels.map((label, i) => ({ x, y: top - 2.54 * i, label }));
}

export const SILK = '#eeeeea';

/** ESP32-C3 SuperMini, USB-C at the top edge (+y), seen from the component side. */
function superMini(a: Assembly): BoardParts {
  const w = 18, l = 22.52;
  a.usb('c', 0, l / 2, 1);
  a.tactile(-2.4, 3.3, 0, 3.0, 2.4, 1.5, false);
  a.tactile(2.4, 3.3, 0, 3.0, 2.4, 1.5, false);
  a.qfn(0, -2.2, Math.PI / 4, 5, 0.85, ['ESP32-C3', 'FH4', '2341']);
  a.crystal(-3.9, -0.4, Math.PI / 2, 2.5, 2.0);
  a.sot(4.2, 0.4, Math.PI / 2, 5, ['LLVB']);
  a.chipAntenna(0, -9.6, 0, 4.0, 1.5, 0.9);
  const power = a.led(3.6, -7.4, Math.PI / 2, '#ff3b30');
  const user = a.led(-3.6, -7.4, Math.PI / 2, '#3d86ff');
  a.res(3.6, -5.6, Math.PI / 2);
  a.res(-3.6, -5.6, Math.PI / 2);
  a.cap(4.2, -2.1);
  a.cap(5.2, 2.6);
  a.cap(-3.9, 1.3);
  a.cap(-4.8, -2.4, Math.PI / 2);
  a.cap(2.6, -9.4);
  a.cap(-2.6, -9.4);
  printedBoard(a.group, {
    size: [w, l, a.top], corner: 0.6, mask: '#131518', pour: '#191c20', track: '#252a31', silk: SILK,
    ring: 0.8, hole: 0.45, hub: [0, -2.2], reach: 3.0, keepout: [0, -9.4, 6.6, 3.4],
    pins: [...column(-7.62, 8.89, ['5', '6', '7', '8', '9', '10', '20', '21']), ...column(7.62, 8.89, ['5V', 'G', '3.3', '4', '3', '2', '1', '0'])],
    silkscreen: (g) => {
      text(g, 'BOOT', -2.4, 1.55, 0.62, SILK);
      text(g, 'RST', 2.4, 1.55, 0.62, SILK);
      text(g, 'C3 SuperMini', 0, -7.4, 0.62, SILK);
      g.strokeStyle = SILK;
      g.lineWidth = 0.12;
      g.strokeRect(-2.6, -10.75, 5.2, 2.3);
    },
  }, a.lands, a.m);
  return { power, user };
}

/** ESP32 DevKit V1 with 30 pins: WROOM module at the top (+y), micro-USB at the bottom. */
function devKit(a: Assembly): BoardParts {
  const w = 28.33, l = 51.45;
  a.wroom(0, l / 2 - 12.75);
  a.usb('micro', 0, -l / 2, -1);
  a.tactile(-6.4, -22.6, 0, 4.6, 3.4, 1.9, true);
  a.tactile(6.4, -22.6, 0, 4.6, 3.4, 1.9, true);
  a.qfn(-3.5, -14.0, 0, 5, 0.9, ['CP2102', 'DCL00X', '2312']);
  a.sot223(6.5, -12.5, Math.PI / 2, ['AMS1117', '3.3']);
  a.diode(-3.2, -18.6, 0);
  a.sot(3.0, -6.5, 0, 3, ['J3Y']);
  a.sot(6.4, -6.5, 0, 3, ['J3Y']);
  const power = a.led(-5.5, -9.0, 0, '#ff3b30');
  const user = a.led(-5.5, -6.8, 0, '#3d86ff');
  a.res(-3.3, -9.0);
  a.res(-3.3, -6.8);
  a.res(3.0, -4.3);
  a.res(6.4, -4.3);
  a.cap(0.8, -17.6);
  a.cap(2.4, -15.8, Math.PI / 2);
  a.cap(-0.6, -9.8);
  a.cap(1.2, -4.6, Math.PI / 2);
  a.cap(-2.4, -4.6, Math.PI / 2);
  a.cap(9.0, -17.5, Math.PI / 2);
  a.cap(4.0, -19.0);
  printedBoard(a.group, {
    size: [w, l, a.top], corner: 1.0, mask: '#0f1a2d', pour: '#14213a', track: '#1c2c4b', silk: SILK,
    ring: 0.85, hole: 0.5, hub: [0, -1.0], reach: 7.2, label: 0.9,
    pins: [
      ...column(-12.7, 13.97, ['EN', 'VP', 'VN', 'D34', 'D35', 'D32', 'D33', 'D25', 'D26', 'D27', 'D14', 'D12', 'D13', 'GND', 'VIN']),
      ...column(12.7, 13.97, ['D23', 'D22', 'TX0', 'RX0', 'D21', 'D19', 'D18', 'D5', 'TX2', 'RX2', 'D4', 'D2', 'D15', 'GND', '3V3']),
    ],
    silkscreen: (g) => {
      text(g, 'ESP32 DEVKIT V1', 0, -1.7, 1.35, SILK, 'center', 800);
      text(g, 'EN', -6.4, -20.2, 0.9, SILK);
      text(g, 'BOOT', 6.4, -20.2, 0.9, SILK);
      text(g, 'PWR', -7.6, -9.0, 0.7, SILK);
      text(g, 'IO2', -7.6, -6.8, 0.7, SILK);
      g.strokeStyle = SILK;
      g.lineWidth = 0.15;
      g.strokeRect(-6.4, -16.9, 5.8, 5.8);
    },
  }, a.lands, a.m);
  return { power, user };
}

/** ESP32 DevKit with 38 pins (DevKitC / NodeMCU-32S layout): WROOM at the top, USB-C and CH340C below. */
function devKit38(a: Assembly): BoardParts {
  const w = 27.9, l = 54.4;
  a.wroom(0, l / 2 - 12.75);
  a.usb('c', 0, -l / 2, -1);
  a.tactile(-6.6, -24.2, 0, 4.6, 3.4, 1.9, true);
  a.tactile(6.6, -24.2, 0, 4.6, 3.4, 1.9, true);
  a.soic(-4.0, -11.5, Math.PI / 2, 16, 1.27, 9.9, 3.9, 1.5, ['CH340C', '2318']);
  a.sot223(5.8, -12.5, Math.PI / 2, ['AMS1117', '3.3']);
  a.diode(-3.0, -19.0, 0);
  a.sot(2.5, -5.5, 0, 3, ['J3Y']);
  a.sot(5.6, -5.5, 0, 3, ['J3Y']);
  const power = a.led(-5.5, -3.0, 0, '#ff3b30');
  const user = a.led(-5.5, -1.0, 0, '#3d86ff');
  a.res(-3.3, -3.0);
  a.res(-3.3, -1.0);
  a.res(2.5, -3.4);
  a.res(5.6, -3.4);
  a.cap(1.2, -16.8);
  a.cap(1.6, -8.6, Math.PI / 2);
  a.cap(-0.8, -5.2, Math.PI / 2);
  a.cap(8.4, -17.6, Math.PI / 2);
  a.cap(3.5, -19.5);
  printedBoard(a.group, {
    size: [w, l, a.top], corner: 1.0, mask: '#141619', pour: '#1a1d21', track: '#262b32', silk: SILK,
    ring: 0.85, hole: 0.5, hub: [0, -1.0], reach: 7.2, label: 0.85,
    pins: [
      ...column(-12.7, 22.8, ['3V3', 'EN', 'VP', 'VN', 'D34', 'D35', 'D32', 'D33', 'D25', 'D26', 'D27', 'D14', 'D12', 'GND', 'D13', 'SD2', 'SD3', 'CMD', '5V']),
      ...column(12.7, 22.8, ['GND', 'D23', 'D22', 'TX', 'RX', 'D21', 'GND', 'D19', 'D18', 'D5', 'D17', 'D16', 'D4', 'D0', 'D2', 'D15', 'SD1', 'SD0', 'CLK']),
    ],
    silkscreen: (g) => {
      text(g, 'ESP32 DEVKIT 38P', 0, 0.45, 1.15, SILK, 'center', 800);
      text(g, 'EN', -6.6, -21.6, 0.85, SILK);
      text(g, 'BOOT', 6.6, -21.6, 0.85, SILK);
      text(g, 'PWR', -7.5, -3.0, 0.65, SILK);
      text(g, 'IO2', -7.5, -1.0, 0.65, SILK);
    },
  }, a.lands, a.m);
  return { power, user };
}

/** ESP32-CAM (AI-Thinker layout): shield, OV2640 camera on its flat cable, microSD, flash LED, printed antenna. */
function espCam(a: Assembly): BoardParts {
  const w = 27, l = 40.5, t = a.top;
  const shield = paintedBox(16.5, 17, 2.2, a.m.steel, (c) => {
    c.fillStyle = '#ccd1d6';
    c.fillRect(-8.25, -8.5, 16.5, 17);
    c.strokeStyle = '#a9b0b6';
    c.lineWidth = 0.16;
    c.strokeRect(-7.6, -7.9, 15.2, 15.8);
    text(c, 'ESP32-S', 0, -5.6, 1.7, '#6c747b', 'center', 800);
    text(c, 'Wi-Fi · BT SoC', 0, -7.0, 0.8, '#6c747b', 'center', 500);
  }, { metalness: 0.5, roughness: 0.32 });
  shield.position.set(0, 6, t + 1.1);
  a.group.add(shield);
  a.lands.push({ x: 0, y: 6, w: 17.1, l: 17.6, turn: 0 });
  const cam = a.at(0, 7.0);                       // camera stuck on the shield, lens up
  cam.position.z = t + 2.2;
  put(cam, box(8.5, 8.5, 1.3), std('#2b2d31', { roughness: 0.6 }), 0, 0, 0.65);
  put(cam, rod(3.6, 3.4, 3.3, 40), std('#151619', { roughness: 0.55 }), 0, 0, 1.3 + 1.7);
  put(cam, rod(2.9, 0.4, 2.9, 40), std('#0d1a2e', { roughness: 0.08, metalness: 0.4 }), 0, 0, 1.3 + 3.4 + 0.1);
  put(cam, rod(1.3, 0.42, 1.3, 32), std('#2a4d7a', { roughness: 0.05, metalness: 0.6 }), 0, 0, 1.3 + 3.4 + 0.12);
  const fpc = a.at(0, -4.2);                      // flat cable connector and the ribbon up to the camera
  put(fpc, box(13, 2.5, 1.2), a.m.plastic, 0, 0, 0.6);
  put(fpc, box(12, 1.2, 0.3), std('#6b4a2a', { roughness: 0.6 }), 0, 0.5, 1.35);
  a.land(fpc, 0, 0, 13.6, 2.8);
  const rise = 2.2 + 0.1 - 1.2, run = 2.85 + 4.2 - 1.25, ribbon = put(a.group, box(6.4, Math.hypot(rise, run), 0.12), std('#c9832e', { roughness: 0.45 }), 0, -4.2 + 1.25 + run / 2, t + 1.2 + rise / 2);
  ribbon.rotation.x = Math.atan2(rise, run);
  a.microSd(0, -13.0, 0);
  const flash = a.at(-10.2, 2.4);                 // white flash LED (GPIO4)
  put(flash, box(2.8, 3.5, 0.6), a.m.white, 0, 0, 0.3);
  put(flash, rod(1.15, 0.12), std('#f2d24e', { roughness: 0.3 }), 0, 0, 0.66);
  a.land(flash, 0, 1.4, 2.6, 0.8);
  a.land(flash, 0, -1.4, 2.6, 0.8);
  const user = a.led(10.4, 2.4, Math.PI / 2, '#ff3b30');
  const ipex = a.at(9.8, 16.8);
  put(ipex, box(2.6, 2.6, 0.4), a.m.ceramic, 0, 0, 0.2);
  put(ipex, rod(0.95, 0.85), a.m.gold, 0, 0, 0.8);
  a.cap(-10.4, 5.6, Math.PI / 2);
  a.cap(10.4, 5.6, Math.PI / 2);
  a.res(-9.2, -1.6);
  a.cap(9.2, -1.6);
  printedBoard(a.group, {
    size: [w, l, t], corner: 0.8, mask: '#141619', pour: '#1a1d21', track: '#262b32', silk: SILK,
    ring: 0.8, hole: 0.45, hub: [0, -3.0], reach: 6.0, label: 0.75, keepout: [-1.5, 17.5, 20, 5.2],
    pins: [...column(-11.43, -0.72, ['IO4', 'IO2', 'IO14', 'IO15', 'IO13', 'IO12', 'GND', '5V']), ...column(11.43, -0.72, ['GND', 'U0T', 'U0R', 'VCC', 'GND', 'IO0', 'IO16', '3V3'])],
    silkscreen: (g) => {
      g.strokeStyle = '#c99a45';                 // printed antenna
      g.lineWidth = 0.5;
      g.beginPath();
      g.moveTo(-10.5, 15.4);
      for (let i = 0, x = -10.5; i < 6; i++, x += 2.6) { g.lineTo(x, 19.4); g.lineTo(x + 1.3, 19.4); g.lineTo(x + 1.3, 16.2); g.lineTo(x + 2.6, 16.2); }
      g.stroke();
      text(g, 'ESP32-CAM', 11.3, 9.5, 1.0, SILK, 'center', 800, Math.PI / 2);
      text(g, 'FLASH', -10.2, 4.8, 0.6, SILK);
    },
  }, a.lands, a.m);
  return { power: null, user };
}

/** Any other board: the same kind of parts, laid out from its size. */
function genericBoard(a: Assembly, w: number, l: number): BoardParts {
  a.usb('c', 0, -l / 2, -1);
  const side = Math.min(5, w * 0.3);
  a.qfn(0, l * 0.1, 0, side, 0.85, ['ESP32']);
  a.crystal(side * 0.9, l * 0.1 - side * 0.6, 0, 2.5, 2.0);
  const power = a.led(-w * 0.25, -l * 0.05, Math.PI / 2, '#ff3b30');
  const user = a.led(w * 0.25, -l * 0.05, Math.PI / 2, '#3d86ff');
  const n = Math.max(0, Math.floor((l - 4) / 2.54)), x = w / 2 - 1.3, top = ((n - 1) * 2.54) / 2;
  const labels = Array.from({ length: n }, (_, i) => String(i + 1));
  printedBoard(a.group, {
    size: [w, l, a.top], corner: 0.8, mask: '#131518', pour: '#191c20', track: '#252a31', silk: SILK,
    ring: 0.75, hole: 0.42, hub: [0, l * 0.1], reach: side * 0.7,
    pins: w > 8 ? [...column(-x, top, labels), ...column(x, top, labels.map((_, i) => String(2 * n - i)))] : [],
  }, a.lands, a.m);
  return { power, user };
}

/** nominal outline and board thickness, mm */
const LAYOUTS: Record<string, { size: [number, number]; thick: number; build: (a: Assembly) => BoardParts }> = {
  esp32c3_supermini: { size: [18, 22.52], thick: 1.0, build: superMini },
  esp32_devkit_v1: { size: [28.33, 51.45], thick: 1.6, build: devKit },
  esp32_devkit_38: { size: [27.9, 54.4], thick: 1.6, build: devKit38 },
  esp32_cam: { size: [27, 40.5], thick: 1.0, build: espCam },
};

/** Adds the board to ``group`` (resting on z = 0) and gives back its two LEDs, in the group's frame. */
export function buildBoard(group: THREE.Group, model: string | undefined, size: Vec3): BoardParts {
  const [w, l] = size;
  const layout = model ? LAYOUTS[model] : undefined;
  const body = new THREE.Group();
  group.add(body);
  const a = new Assembly(body, layout?.thick ?? 1.2);
  const parts = layout ? layout.build(a) : genericBoard(a, w, l);
  if (layout) {                                // the declared footprint wins over the drawing
    const sx = w / layout.size[0], sy = l / layout.size[1];
    if (Math.abs(sx - 1) > 0.01 || Math.abs(sy - 1) > 0.01) {
      body.scale.set(sx, sy, 1);
      for (const p of [parts.power, parts.user]) if (p) p.at.set(p.at.x * sx, p.at.y * sy, p.at.z);
    }
  }
  return parts;
}
