/** Small helpers shared by the 3D models of the circuit parts (only visual, millimetres, Z up). */
import * as THREE from 'three';

export const std = (color: string, more: THREE.MeshStandardMaterialParameters = {}) =>
  new THREE.MeshStandardMaterial({ color, roughness: 0.55, metalness: 0.05, ...more });

export function put(parent: THREE.Object3D, g: THREE.BufferGeometry, m: THREE.Material | THREE.Material[], x = 0, y = 0, z = 0) {
  const o = new THREE.Mesh(g, m);
  o.position.set(x, y, z);
  parent.add(o);
  return o;
}

export const box = (w: number, l: number, h: number) => new THREE.BoxGeometry(w, l, h);

/** cylinder standing on Z */
export function rod(r: number, h: number, r2 = r, segments = 28) {
  const g = new THREE.CylinderGeometry(r2, r, h, segments);
  g.rotateX(Math.PI / 2);
  return g;
}

/** Rectangle centred on the origin with rounded corners, in the XY plane. */
export function roundRect(w: number, l: number, r: number) {
  const s = new THREE.Shape();
  const x = w / 2, y = l / 2, c = Math.max(0.001, Math.min(r, x, y));
  s.moveTo(-x + c, -y);
  s.lineTo(x - c, -y);
  s.quadraticCurveTo(x, -y, x, -y + c);
  s.lineTo(x, y - c);
  s.quadraticCurveTo(x, y, x - c, y);
  s.lineTo(-x + c, y);
  s.quadraticCurveTo(-x, y, -x, y - c);
  s.lineTo(-x, -y + c);
  s.quadraticCurveTo(-x, -y, -x + c, -y);
  return s;
}

/** Drawing in millimetres: (0, 0) is the centre of a w × l area, +y points up as in the scene. */
export type Paint = (g: CanvasRenderingContext2D) => void;

export function paperTexture(w: number, l: number, perMm: number, paint: Paint) {
  const c = document.createElement('canvas');
  c.width = Math.max(16, Math.round(w * perMm));
  c.height = Math.max(16, Math.round(l * perMm));
  const g = c.getContext('2d')!;
  g.setTransform(c.width / w, 0, 0, -c.height / l, c.width / 2, c.height / 2);
  g.lineCap = g.lineJoin = 'round';
  paint(g);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

/** Upright text at (x, y) mm, ``size`` mm tall, on a drawing made by paperTexture. */
export function text(g: CanvasRenderingContext2D, s: string, x: number, y: number, size: number, color: string, align: CanvasTextAlign = 'center', weight = 600, turn = 0) {
  const k = Math.abs(g.getTransform().a) || 1;
  g.save();
  g.translate(x, y);
  g.rotate(turn);
  g.scale(1 / k, -1 / k);
  g.fillStyle = color;
  g.font = `${weight} ${size * k}px "Helvetica Neue", Arial, sans-serif`;
  g.textAlign = align;
  g.textBaseline = 'middle';
  g.fillText(s, 0, 0);
  g.restore();
}

/** Box whose top face carries a drawing (markings on a chip, engraving on a shield…). */
export function paintedBox(w: number, l: number, h: number, side: THREE.Material, top: Paint, more: THREE.MeshStandardMaterialParameters = {}) {
  const per = Math.min(96, 600 / Math.max(w, l));
  const face = new THREE.MeshStandardMaterial({ map: paperTexture(w, l, per, top), roughness: 0.5, metalness: 0.05, ...more });
  return new THREE.Mesh(box(w, l, h), [side, side, side, side, face, side]);
}
