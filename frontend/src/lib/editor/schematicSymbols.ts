// Electrical symbols for the schematic sheet. Pure geometry: no Svelte, no DOM.
// Units: sheet units, one grid step = 10. Every pin tip sits on the grid so wires meet exactly.
import type { Component, Pin } from '$lib/models/project';

export const GRID = 10;
export type Dir = 'l' | 'r' | 'u' | 'd';
export type SymKind =
  | 'board' | 'box' | 'resistor' | 'ldr' | 'led' | 'diode' | 'battery' | 'source' | 'button'
  | 'pot' | 'buzzer' | 'motor' | 'lamp' | 'heater' | 'mosfet';

/** tip = where wires attach; base = where the lead meets the body; dir points away from the body */
export interface SymPin { number: string; name: string; x: number; y: number; bx: number; by: number; dir: Dir; tag: string; full?: string }
export interface SymText { x: number; y: number; s: string; size: number; anchor: 'start' | 'middle' | 'end'; tone: 'ink' | 'muted' | 'pin' }
/** stroked paths; `solid` ones are filled with the ink colour (arrow heads, diode triangle) */
export interface SymPath { d: string; solid?: boolean; thick?: boolean }
export interface Sym {
  kind: SymKind;
  paths: SymPath[];
  /** body rectangle drawn with the paper fill, under the paths */
  box: [number, number, number, number] | null;
  pins: SymPin[];
  texts: SymText[];
  /** where the reference label goes */
  ref: [number, number, 'start' | 'middle'];
  /** centre of the glow for lights, null if the part does not light up */
  glow: [number, number] | null;
  /** extent in local coordinates, pins included: [minX, minY, maxX, maxY] */
  bounds: [number, number, number, number];
  /** the body alone, which wires should go around */
  core: [number, number, number, number];
}

const TWO: Partial<Record<SymKind, true>> = { resistor: true, ldr: true, led: true, diode: true, battery: true, source: true, button: true, buzzer: true, motor: true, lamp: true, heater: true };

/** Which symbol a part gets, from the simulator's visual kind and model, or from its name. */
export function symbolKind(component: Component, visual: string | null, model: string | null): SymKind {
  const n = component.pins.length;
  const name = `${model ?? ''} ${component.name}`.toLowerCase();
  if (visual === 'board') return 'board';
  if (model === 'mosfet' && n === 3) return 'mosfet';
  if (visual === 'knob' && n === 3) return 'pot';
  let k: SymKind | null = null;
  if (visual === 'led') k = 'led';
  else if (visual === 'battery') k = 'battery';
  else if (visual === 'button') k = 'button';
  else if (visual === 'buzzer') k = 'buzzer';
  else if (visual === 'lamp' || visual === 'strip') k = 'lamp';
  else if (visual === 'heater') k = 'heater';
  else if (visual === 'fan' || visual === 'pump' || visual === 'propeller') k = 'motor';
  else if (model === 'ldr') k = 'ldr';
  else if (model === 'resistor' || /resist/.test(name)) k = 'resistor';
  else if (model === 'diode' || /diod/.test(name)) k = 'diode';
  else if (model === 'power_supply' || /aliment|supply/.test(name)) k = 'source';
  else if (!visual && /\bled\b/.test(name)) k = 'led';
  return k && TWO[k] && n === 2 ? k : 'box';
}

const g = (v: number) => Math.round(v / GRID) * GRID;
/** what a pin is called on the sheet: its name, or its short code when the name is a description */
export const pinLabel = (p: Pin) => (p.name.length <= 8 || !/^[A-Za-z]/.test(p.number) || p.number.length > 8 ? p.name : p.number);
const short = (s: string, n: number) => (s.length > n ? s.slice(0, n - 1) + '…' : s);

function bounds(pins: SymPin[], extra: [number, number, number, number]): Sym['bounds'] {
  let [a, b, c, d] = extra;
  for (const p of pins) { a = Math.min(a, p.x); b = Math.min(b, p.y); c = Math.max(c, p.x); d = Math.max(d, p.y); }
  return [a, b, c, d];
}

/** Vertical two-terminal part: first pin on top (anode, +, 1), second at the bottom. */
function twoPin(kind: SymKind, pins: Pin[], half: number, paths: SymPath[], texts: SymText[] = [], glow: [number, number] | null = null, box: Sym['box'] = null): Sym {
  const [a, b] = pins;
  const tag = (p: Pin) => (p.name === '+' || p.name === '-' || p.name === 'A' || p.name === 'K' ? p.name.replace('-', '−') : '');
  const sp: SymPin[] = [
    { number: a.number, name: a.name, x: 0, y: -30, bx: 0, by: -half, dir: 'u', tag: tag(a) },
    { number: b.number, name: b.name, x: 0, y: 30, bx: 0, by: half, dir: 'd', tag: tag(b) },
  ];
  return { kind, paths, box, pins: sp, texts, ref: [16, -4, 'start'], glow, bounds: bounds(sp, [-16, -30, 16, 30]), core: [-12, -half + 2, 12, half - 2] };
}

const arrow = (x: number, y: number, dx: number, dy: number): SymPath[] => {
  // short arrow from (x,y) along (dx,dy), head at the end
  const len = Math.hypot(dx, dy), ux = dx / len, uy = dy / len, ex = x + dx, ey = y + dy;
  return [{ d: `M${x} ${y} L${ex - ux * 2} ${ey - uy * 2}` }, { d: `M${ex} ${ey} L${ex - ux * 4 - uy * 2} ${ey - uy * 4 + ux * 2} L${ex - ux * 4 + uy * 2} ${ey - uy * 4 - ux * 2} Z`, solid: true }];
};

/** Rectangle with pins on the left and right, like an IC or a module. */
function box(kind: SymKind, component: Component, left: Pin[], right: Pin[], title: string, glyph = ''): Sym {
  const rows = Math.max(left.length, right.length, 1);
  const wide = (ps: Pin[]) => Math.max(0, ...ps.map((p) => Math.min(pinLabel(p).length, 10)));
  const w = Math.max(40, Math.ceil(((wide(left) + wide(right)) * 4.6 + 18) / 20) * 20, Math.ceil((Math.min(title.length, 24) * 4.4 + 12) / 20) * 20);
  const top = 20, h = top + rows * GRID;
  const pin = (p: Pin, i: number, side: 'l' | 'r'): SymPin => {
    const y = top + i * GRID;
    const name = pinLabel(p);
    return side === 'l' ? { number: p.number, name, full: p.name, x: -GRID, y, bx: 0, by: y, dir: 'l', tag: '' } : { number: p.number, name, full: p.name, x: w + GRID, y, bx: w, by: y, dir: 'r', tag: '' };
  };
  const sp = [...left.map((p, i) => pin(p, i, 'l')), ...right.map((p, i) => pin(p, i, 'r'))];
  const texts: SymText[] = [{ x: w / 2, y: 12, s: short(title, 24), size: 6.5, anchor: 'middle', tone: 'muted' }];
  for (const p of sp) texts.push({ x: p.dir === 'l' ? 3 : w - 3, y: p.y + 2.3, s: short(p.name, 10), size: 6.5, anchor: p.dir === 'l' ? 'start' : 'end', tone: 'pin' });
  if (glyph) texts.push({ x: w / 2, y: top + (rows * GRID) / 2 + 4, s: glyph, size: 12, anchor: 'middle', tone: 'muted' });
  const paths: SymPath[] = [];
  if (kind === 'board') {
    // USB connector tab on the top edge, so the sheet reads like the board on the desk
    const u = Math.min(24, w / 3);
    paths.push({ d: `M${w / 2 - u / 2} 0 v-5 h${u} v5` });
    texts.push({ x: w / 2, y: -7, s: component.ports[0]?.name ?? 'USB', size: 5, anchor: 'middle', tone: 'muted' });
  }
  return { kind, paths, box: [0, 0, w, h], pins: sp, texts, ref: [w / 2, kind === 'board' ? -14 : -4, 'middle'], glow: null, bounds: bounds(sp, [0, kind === 'board' ? -20 : -12, w, h]), core: [0, 0, w, h] };
}

const OUT = /^(OUT|B[+-]|DOUT|AOUT|ECHO|COM|NO|NC|CH\d)/i;
const sideOf = (p: Pin): 'l' | 'r' => (OUT.test(pinLabel(p)) || p.kind === 'output' || p.kind === 'power_out' ? 'r' : ['power_in', 'ground', 'input'].includes(p.kind) ? 'l' : 'r');

export function buildSymbol(component: Component, kind: SymKind, title = component.name, ref = ''): Sym {
  const s = symbolBody(component, kind, title);
  if (!ref) return s;
  const w = Math.min(ref.length, 28) * 4.3, [x, y, a] = s.ref, b = s.bounds;
  const [lo, hi] = a === 'start' ? [x, x + w] : [x - w / 2, x + w / 2];
  return { ...s, bounds: [Math.min(b[0], lo), Math.min(b[1], y - 6), Math.max(b[2], hi), b[3]] };
}

function symbolBody(component: Component, kind: SymKind, title: string): Sym {
  const pins = component.pins;
  switch (kind) {
    case 'board': {
      // two columns as on the real board: contacts left of centre on the left, top to bottom
      const twoCols = pins.some((p) => p.x < 0) && pins.some((p) => p.x > 0);
      const order = (ps: Pin[]) => (twoCols ? [...ps].sort((a, b) => b.y - a.y) : ps);
      const left = twoCols ? order(pins.filter((p) => p.x < 0)) : pins.slice(0, Math.ceil(pins.length / 2));
      const right = twoCols ? order(pins.filter((p) => p.x >= 0)) : pins.slice(Math.ceil(pins.length / 2));
      return box('board', component, left, right, title);
    }
    case 'resistor': return twoPin(kind, pins, 15, [{ d: 'M-5 -15 h10 v30 h-10 Z' }], [], null);
    case 'heater': return twoPin(kind, pins, 15, [{ d: 'M-5 -15 h10 v30 h-10 Z' }, { d: 'M-5 -9 L5 -5 M-5 -3 L5 1 M-5 3 L5 7' }]);
    case 'ldr': return twoPin(kind, pins, 15, [{ d: 'M-5 -15 h10 v30 h-10 Z' }, ...arrow(-18, -14, 9, 7), ...arrow(-18, -5, 9, 7)]);
    case 'led':
    case 'diode': {
      const p: SymPath[] = [{ d: 'M-8 -6 H8 L0 6 Z', solid: kind === 'diode' }, { d: 'M-8 6 H8', thick: true }, { d: 'M0 -15 V-6 M0 6 V15' }];
      if (kind === 'led') p.push(...arrow(7, -3, 7, -6), ...arrow(10, 2, 7, -6));
      return twoPin(kind, pins, 15, p, [], kind === 'led' ? [0, 0] : null);
    }
    case 'battery': return twoPin(kind, pins, 15, [{ d: 'M-11 -3 H11' }, { d: 'M-6 3 H6', thick: true }, { d: 'M0 -15 V-3 M0 3 V15' }], [{ x: -15, y: -6, s: '+', size: 8, anchor: 'middle', tone: 'ink' }]);
    case 'source': return twoPin(kind, pins, 15, [{ d: 'M-12 0 a12 12 0 1 0 24 0 a12 12 0 1 0 -24 0' }, { d: 'M0 -15 V-12 M0 12 V15' }], [{ x: 0, y: -3, s: '+', size: 8, anchor: 'middle', tone: 'ink' }, { x: 0, y: 8, s: '−', size: 8, anchor: 'middle', tone: 'ink' }]);
    case 'button': return twoPin(kind, pins, 15, [{ d: 'M0 -15 V-8 M0 8 V15' }, { d: 'M0 -8 L-7 7' }, { d: 'M-10 -1 H-4 M-10 -5 V3' }]);
    case 'buzzer': return twoPin(kind, pins, 15, [{ d: 'M-9 -9 h18 v18 h-18 Z' }, { d: 'M0 -15 V-9 M0 9 V15' }, { d: 'M-5 -4 a6 6 0 0 1 0 8 M-1 -6 a9 9 0 0 1 0 12' }]);
    case 'motor': return twoPin(kind, pins, 15, [{ d: 'M-11 0 a11 11 0 1 0 22 0 a11 11 0 1 0 -22 0' }, { d: 'M0 -15 V-11 M0 11 V15' }], [{ x: 0, y: 4, s: 'M', size: 10, anchor: 'middle', tone: 'ink' }]);
    case 'lamp': return twoPin(kind, pins, 15, [{ d: 'M-10 0 a10 10 0 1 0 20 0 a10 10 0 1 0 -20 0' }, { d: 'M-7 -7 L7 7 M7 -7 L-7 7' }, { d: 'M0 -15 V-10 M0 10 V15' }], [], [0, 0]);
    case 'pot': {
      const [a, w, b] = pins;
      const sp: SymPin[] = [
        { number: a.number, name: a.name, x: 0, y: -30, bx: 0, by: -15, dir: 'u', tag: '' },
        { number: w.number, name: w.name, x: 20, y: 0, bx: 6, by: 0, dir: 'r', tag: '' },
        { number: b.number, name: b.name, x: 0, y: 30, bx: 0, by: 15, dir: 'd', tag: '' },
      ];
      return { kind, paths: [{ d: 'M-5 -15 h10 v30 h-10 Z' }, ...arrow(14, 0, -8, 0)], box: null, pins: sp, texts: [], ref: [-10, -4, 'start'], glow: null, bounds: bounds(sp, [-16, -30, 20, 30]), core: [-6, -13, 8, 13] };
    }
    case 'mosfet': {
      const by = (n: string) => pins.find((p) => p.number === n) ?? pins.find((p) => p.name.toUpperCase().startsWith(n));
      const [gt, s, d] = [by('G'), by('S'), by('D')];
      if (!gt || !s || !d || new Set([gt, s, d]).size < 3) return symbolBody(component, 'box', title);
      const sp: SymPin[] = [
        { number: d.number, name: d.name, x: 10, y: -30, bx: 10, by: -10, dir: 'u', tag: 'D' },
        { number: gt.number, name: gt.name, x: -20, y: 0, bx: -6, by: 0, dir: 'l', tag: 'G' },
        { number: s.number, name: s.name, x: 10, y: 30, bx: 10, by: 10, dir: 'd', tag: 'S' },
      ];
      const paths: SymPath[] = [{ d: 'M-6 0 V0 M-6 -9 V9' }, { d: 'M-2 -10 V-5 M-2 -2.5 V2.5 M-2 5 V10', thick: true }, { d: 'M-2 -8 H10 V-10 M-2 8 H10 V10 M-2 0 H10 V8' }, { d: 'M-1 0 L4 -2.5 L4 2.5 Z', solid: true }];
      return { kind, paths, box: null, pins: sp, texts: [], ref: [16, -4, 'start'], glow: null, bounds: bounds(sp, [-20, -30, 16, 30]), core: [-6, -8, 10, 8] };
    }
    default: {
      const left = pins.filter((p) => sideOf(p) === 'l'), right = pins.filter((p) => sideOf(p) === 'r');
      return box('box', component, left.length ? left : right.slice(0, 1), left.length ? right : right.slice(1), title);
    }
  }
}

/** Rotate a local point by 0/90/180/270 degrees (clockwise on screen, y down). */
export function turn(x: number, y: number, r: number): [number, number] {
  switch (((r % 360) + 360) % 360) {
    case 90: return [-y, x];
    case 180: return [-x, -y];
    case 270: return [y, -x];
    default: return [x, y];
  }
}
const DIRS: Dir[] = ['r', 'd', 'l', 'u'];
export const turnDir = (d: Dir, r: number): Dir => DIRS[(DIRS.indexOf(d) + Math.round(r / 90)) % 4];

export interface Place { x: number; y: number; rotation: 0 | 90 | 180 | 270 }
export interface SheetPin { instance: string; number: string; x: number; y: number; dir: Dir }

export function pinsAt(sym: Sym, at: Place, instance: string): SheetPin[] {
  return sym.pins.map((p) => { const [x, y] = turn(p.x, p.y, at.rotation); return { instance, number: p.number, x: at.x + x, y: at.y + y, dir: turnDir(p.dir, at.rotation) }; });
}
export function boundsAt(sym: Sym, at: Place, part: 'bounds' | 'core' = 'bounds'): [number, number, number, number] {
  const [a, b, c, d] = sym[part];
  const pts = [turn(a, b, at.rotation), turn(c, d, at.rotation)];
  return [Math.min(pts[0][0], pts[1][0]) + at.x, Math.min(pts[0][1], pts[1][1]) + at.y, Math.max(pts[0][0], pts[1][0]) + at.x, Math.max(pts[0][1], pts[1][1]) + at.y];
}
export const snap = g;
